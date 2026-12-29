from django.urls import path

from .views import (
    ConversationListAPIView,
    ConversationMessageSearchAPIView,
    ConversationMessagesAPIView,
    ConversationPinsAPIView,
    ConversationReadAPIView,
    MessageDetailAPIView,
    MessagePinAPIView,
    MessageReactionAPIView,
)


urlpatterns = [
    path("conversations/", ConversationListAPIView.as_view()),
    path(
        "conversations/<uuid:conversation_id>/messages/",
        ConversationMessagesAPIView.as_view(),
    ),
    path(
        "conversations/<uuid:conversation_id>/messages/search/",
        ConversationMessageSearchAPIView.as_view(),
    ),
    path(
        "conversations/<uuid:conversation_id>/pins/",
        ConversationPinsAPIView.as_view(),
    ),
    path(
        "conversations/<uuid:conversation_id>/read/",
        ConversationReadAPIView.as_view(),
    ),
    path("messages/<uuid:message_id>/", MessageDetailAPIView.as_view()),
    path("messages/<uuid:message_id>/pin/", MessagePinAPIView.as_view()),
    path("messages/<uuid:message_id>/reactions/", MessageReactionAPIView.as_view()),
]
