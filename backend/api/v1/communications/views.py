from rest_framework import generics, status
from rest_framework.pagination import CursorPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    AIConversationSerializer,
    AIMessageSerializer,
    ConversationListSerializer,
    ConversationSummarySerializer,
    CreateAIConversationSerializer,
    CreateAIMessageSerializer,
    CreateMessageSerializer,
    CreateDirectConversationSerializer,
    MessageSerializer,
    ReactionToggleSerializer,
    UpdateMessageSerializer,
)
from .ai_provider import AIProvider
from .services import AIService, CommunicationService


class MessageHistoryPagination(CursorPagination):
    page_size = 50
    ordering = "-created_at"


class ConversationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        conversations = CommunicationService.list_conversations(request.user)
        return Response(ConversationListSerializer(conversations, many=True).data)


class DirectConversationAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CreateDirectConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation, created = CommunicationService.get_or_create_direct_conversation(
            user=request.user,
            workspace_id=serializer.validated_data["workspace_id"],
            recipient_id=serializer.validated_data["recipient_id"],
        )
        return Response(
            ConversationListSerializer(conversation).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AIStatusAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"configured": AIProvider.is_configured()})


class AIConversationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        conversations = AIService.list_conversations(request.user)
        return Response(AIConversationSerializer(conversations, many=True).data)

    def post(self, request):
        serializer = CreateAIConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = AIService.create_conversation(
            user=request.user,
            workspace_id=serializer.validated_data["workspace_id"],
        )
        return Response(
            AIConversationSerializer(conversation).data,
            status=status.HTTP_201_CREATED,
        )


class AIConversationMessagesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        messages = AIService.get_messages(request.user, conversation_id)
        return Response(AIMessageSerializer(messages, many=True).data)

    def post(self, request, conversation_id):
        serializer = CreateAIMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_message, assistant_message = AIService.send_message(
            user=request.user,
            conversation_id=conversation_id,
            content=serializer.validated_data["content"],
        )
        return Response(
            {
                "user_message": AIMessageSerializer(user_message).data,
                "assistant_message": AIMessageSerializer(assistant_message).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ConversationSummaryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        summaries = AIService.list_summaries(request.user, conversation_id)
        return Response(ConversationSummarySerializer(summaries, many=True).data)

    def post(self, request, conversation_id):
        summary = AIService.summarize_conversation(
            user=request.user,
            conversation_id=conversation_id,
        )
        return Response(
            ConversationSummarySerializer(summary).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationMessagesAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MessageSerializer
    pagination_class = MessageHistoryPagination
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return CommunicationService.get_messages(
            user=self.request.user,
            conversation_id=self.kwargs["conversation_id"],
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            CommunicationService.attach_files_to_messages(page)
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        messages = CommunicationService.attach_files_to_messages(queryset)
        serializer = self.get_serializer(messages, many=True)
        return Response(serializer.data)

    def post(self, request, conversation_id):
        serializer = CreateMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_files = request.FILES.getlist("attachments")
        message = CommunicationService.create_message(
            user=request.user,
            conversation_id=conversation_id,
            content=serializer.validated_data.get("content", ""),
            uploaded_files=uploaded_files,
        )
        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
        )


class MessageDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, message_id):
        serializer = UpdateMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        message = CommunicationService.update_message(
            user=request.user,
            message_id=message_id,
            content=serializer.validated_data["content"],
        )
        return Response(MessageSerializer(message).data)

    def delete(self, request, message_id):
        message = CommunicationService.delete_message(
            user=request.user,
            message_id=message_id,
        )
        return Response(MessageSerializer(message).data)


class MessagePinAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, message_id):
        message = CommunicationService.toggle_pin_message(
            user=request.user,
            message_id=message_id,
        )
        return Response(MessageSerializer(message).data)


class ConversationMessageSearchAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        query = request.query_params.get("q", "")
        messages = CommunicationService.search_messages(
            user=request.user,
            conversation_id=conversation_id,
            query=query,
        )
        return Response(MessageSerializer(messages, many=True).data)


class ConversationPinsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        messages = CommunicationService.get_pinned_messages(
            user=request.user,
            conversation_id=conversation_id,
        )
        return Response(MessageSerializer(messages, many=True).data)


class MessageReactionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, message_id):
        serializer = ReactionToggleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        message = CommunicationService.toggle_reaction(
            user=request.user,
            message_id=message_id,
            reaction=serializer.validated_data["reaction"],
        )
        return Response(MessageSerializer(message).data)


class ConversationReadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        return Response(
            CommunicationService.mark_conversation_read(
                user=request.user,
                conversation_id=conversation_id,
            )
        )
