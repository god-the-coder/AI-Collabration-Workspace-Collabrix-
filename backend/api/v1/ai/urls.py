"""URL routes for Collabrix AI."""

from django.urls import path

from api.v1.ai.views import (
    AIChatAPIView,
    AIConversationDetailAPIView,
    AIConversationListCreateAPIView,
    AIMetricsAPIView,
    KnowledgeDocumentDetailAPIView,
    KnowledgeDocumentListCreateAPIView,
    KnowledgeSearchAPIView,
    WorkspaceIntelligenceSummaryAPIView,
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
    path(
        "knowledge/documents/",
        KnowledgeDocumentListCreateAPIView.as_view(),
        name="ai-knowledge-documents",
    ),
    path(
        "knowledge/documents/<uuid:document_id>/",
        KnowledgeDocumentDetailAPIView.as_view(),
        name="ai-knowledge-document-detail",
    ),
    path(
        "knowledge/search/",
        KnowledgeSearchAPIView.as_view(),
        name="ai-knowledge-search",
    ),
    path(
        "intelligence/summary/",
        WorkspaceIntelligenceSummaryAPIView.as_view(),
        name="ai-intelligence-summary",
    ),
    path(
        "metrics/",
        AIMetricsAPIView.as_view(),
        name="ai-metrics",
    ),
]
