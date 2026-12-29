"""URL routes for Collabrix AI."""

from django.urls import path

from api.v1.ai.views import (
    AIChatAPIView,
    AIConversationDetailAPIView,
    AIConversationListCreateAPIView,
)

app_name = "ai"

urlpatterns = [
    path("chat/", AIChatAPIView.as_view(), name="ai-chat"),
    path(
        "conversations/",
        AIConversationListCreateAPIView.as_view(),
        name="ai-conversations",
    ),
    path(
        "conversations/<uuid:conversation_id>/",
        AIConversationDetailAPIView.as_view(),
        name="ai-conversation-detail",
    ),
]
