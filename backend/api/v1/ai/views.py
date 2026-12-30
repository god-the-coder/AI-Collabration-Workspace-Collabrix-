"""DRF views for the Collabrix AI Assistant API."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework.exceptions import NotFound, PermissionDenied
from api.v1.ai.assistant import AssistantRequest, BasicAIAssistant
from api.v1.ai.conversation.manager import ConversationManager
from api.v1.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AITimeoutError,
)
from api.v1.ai.intelligence import WorkspaceIntelligenceService
from api.v1.ai.monitoring import ai_metrics
from common.cache import cache_metrics
from api.v1.ai.rag import DocumentIngestionService, VectorRetriever
from common.tasks import enqueue_task, register_task


@register_task("ai.ingest_knowledge_document")
def _ingest_knowledge_document_task(user_id, workspace_id, title, content_text=None, file_id=None, project_id=None):
    doc = DocumentIngestionService().ingest(
        user_id=user_id,
        workspace_id=workspace_id,
        title=title,
        content_text=content_text,
        file_id=file_id,
        project_id=project_id,
    )
    return {"document_id": str(doc.id), "title": doc.title}, VectorRetriever
from api.v1.ai.serializers import (
    AIChatRequestSerializer,
    AIConversationCreateSerializer,
    AIConversationSerializer,
    AIMessageSerializer,
    KnowledgeDocumentIngestSerializer,
    KnowledgeDocumentSerializer,
    KnowledgeSearchSerializer,
    WorkspaceIntelligenceSerializer,
)
from apps.knowledge.models import KnowledgeDocument
from apps.workspaces.models import WorkspaceMember


class AIChatAPIView(APIView):
    """Stateless AI chat endpoint grounded in authorized workspace data."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AIChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        assistant = BasicAIAssistant()
        assistant_request = AssistantRequest(
            user_id=request.user.id,
            workspace_id=data["workspace_id"],
            prompt=data["prompt"],
            project_id=data.get("project_id"),
            task_id=data.get("task_id"),
            conversation_id=data.get("conversation_id"),
            prompt_version=data.get("prompt_version") or None,
        )

        try:
            result = assistant.handle_request(assistant_request)
        except AIConfigurationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AITimeoutError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_504_GATEWAY_TIMEOUT,
            )
        except AIProviderError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            {
                "conversation_id": str(result.conversation_id),
                "content": result.content,
                **result.metadata,
            },
            status=status.HTTP_200_OK,
        )


class AIConversationListCreateAPIView(APIView):
    """List or create user-owned AI conversations."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        workspace_id = request.query_params.get("workspace_id") or None
        manager = ConversationManager()
        conversations = manager.list_conversations(
            user_id=request.user.id,
            workspace_id=workspace_id,
        )
        return Response(
            AIConversationSerializer(conversations, many=True).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = AIConversationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        manager = ConversationManager()
        conversation = manager.get_or_create_session(
            user_id=request.user.id,
            workspace_id=serializer.validated_data["workspace_id"],
            title=serializer.validated_data.get("title"),
        )
        return Response(
            AIConversationSerializer(conversation).data,
            status=status.HTTP_201_CREATED,
        )


class AIConversationDetailAPIView(APIView):
    """Retrieve or delete a user-owned AI conversation."""

    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        manager = ConversationManager()
        conversation = manager.get_conversation(conversation_id, request.user.id)
        messages = manager.list_messages(conversation_id, request.user.id)
        return Response(
            {
                "conversation": AIConversationSerializer(conversation).data,
                "messages": AIMessageSerializer(messages, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, conversation_id):
        manager = ConversationManager()
        manager.delete_conversation(conversation_id, request.user.id)
        return Response({"detail": "Conversation deleted."}, status=status.HTTP_200_OK)


class KnowledgeDocumentListCreateAPIView(APIView):
    """List or ingest knowledge documents for RAG."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        workspace_id = request.query_params.get("workspace_id")
        if not workspace_id:
            return Response(
                {"detail": "workspace_id query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not WorkspaceMember.objects.filter(
            workspace_id=workspace_id, user_id=request.user.id
        ).exists():
            raise PermissionDenied("You are not a member of this workspace.")

        docs = KnowledgeDocument.objects.filter(workspace_id=workspace_id).order_by(
            "-created_at"
        )
        return Response(
            KnowledgeDocumentSerializer(docs, many=True).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = KnowledgeDocumentIngestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        async_mode = (
            str(request.query_params.get("async", "")).lower() == "true"
            or request.data.get("async") is True
        )
        if async_mode:
            job = enqueue_task(
                _ingest_knowledge_document_task,
                user_id=request.user.id,
                workspace_id=str(data["workspace_id"]),
                title=data["title"],
                content_text=data.get("content_text"),
                file_id=str(data["file_id"]) if data.get("file_id") else None,
                project_id=str(data["project_id"]) if data.get("project_id") else None,
                owner_id=request.user.id,
                idempotency_key=f"ingest:{request.user.id}:{data['workspace_id']}:{data['title']}",
                max_retries=2,
                timeout_seconds=60,
            )
            return Response(
                {"job_id": job["task_id"], "status": job["status"]},
                status=status.HTTP_202_ACCEPTED,
            )

        try:
            doc = DocumentIngestionService().ingest(
                user_id=request.user.id,
                workspace_id=data["workspace_id"],
                title=data["title"],
                content_text=data.get("content_text"),
                file_id=data.get("file_id"),
                project_id=data.get("project_id"),
            )
        except AIConfigurationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except AITimeoutError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_504_GATEWAY_TIMEOUT)
        except AIProviderError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(
            KnowledgeDocumentSerializer(doc).data,
            status=status.HTTP_201_CREATED,
        )


class KnowledgeDocumentDetailAPIView(APIView):
    """Delete an authorized knowledge document and its chunks."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, document_id):
        doc = KnowledgeDocument.objects.filter(id=document_id).first()
        if doc is None:
            raise NotFound("Knowledge document not found.")
        if not WorkspaceMember.objects.filter(
            workspace_id=doc.workspace_id, user_id=request.user.id
        ).exists():
            raise PermissionDenied("You do not have access to this document.")
        doc.delete()
        return Response({"detail": "Knowledge document deleted."}, status=status.HTTP_200_OK)


class KnowledgeSearchAPIView(APIView):
    """Vector similarity search over authorized workspace document chunks."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = KnowledgeSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            results = VectorRetriever().search(
                user_id=request.user.id,
                workspace_id=data["workspace_id"],
                query=data["query"],
                top_k=data.get("top_k", 5),
                project_id=data.get("project_id"),
            )
        except AIConfigurationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except AITimeoutError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_504_GATEWAY_TIMEOUT)
        except AIProviderError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response({"results": results}, status=status.HTTP_200_OK)


class WorkspaceIntelligenceSummaryAPIView(APIView):
    """Generates fact-grounded workspace/project summaries, risks, and recommendations."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = WorkspaceIntelligenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        summary = WorkspaceIntelligenceService().generate_summary(
            user_id=request.user.id,
            workspace_id=data["workspace_id"],
            project_id=data.get("project_id"),
            include_ai_narrative=data.get("include_ai_narrative", True),
        )
        return Response(summary, status=status.HTTP_200_OK)


class AIMetricsAPIView(APIView):
    """Returns AI latency, failure, token, cost, and cache hit-rate metrics."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                **ai_metrics.snapshot(),
                "cache": cache_metrics.snapshot(),
            },
            status=status.HTTP_200_OK,
        )

