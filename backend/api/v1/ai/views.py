"""DRF views for the Collabrix AI Assistant API."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.v1.ai.assistant import AssistantRequest, BasicAIAssistant
from api.v1.ai.conversation.manager import ConversationManager
from api.v1.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AITimeoutError,
)
from api.v1.ai.serializers import (
    AIChatRequestSerializer,
    AIConversationCreateSerializer,
    AIConversationSerializer,
    AIMessageSerializer,
)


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

