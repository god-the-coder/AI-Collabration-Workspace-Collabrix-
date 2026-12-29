"""URL routes for Collabrix AI."""

from django.urls import path

from api.v1.ai.views import AIChatAPIView

app_name = "ai"

urlpatterns = [
    path("chat/", AIChatAPIView.as_view(), name="ai-chat"),
]
