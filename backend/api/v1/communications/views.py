from rest_framework import generics, status
from rest_framework.pagination import CursorPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    ConversationListSerializer,
    CreateMessageSerializer,
    MessageSerializer,
    ReactionToggleSerializer,
    UpdateMessageSerializer,
)
from .services import CommunicationService


class MessageHistoryPagination(CursorPagination):
    page_size = 50
    ordering = "-created_at"


class ConversationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        conversations = CommunicationService.list_conversations(request.user)
        return Response(ConversationListSerializer(conversations, many=True).data)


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
