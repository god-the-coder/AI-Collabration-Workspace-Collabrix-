from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .serializers import EventLogSerializer
from .services import ActivityService


class WorkspaceActivityAPIView(generics.ListAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = EventLogSerializer

    def get_queryset(self):
        return ActivityService.get_workspace_activity(
            user=self.request.user,
            workspace_id=self.kwargs["workspace_id"],
        )


class ProjectActivityAPIView(generics.ListAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = EventLogSerializer

    def get_queryset(self):
        return ActivityService.get_project_activity(
            user=self.request.user,
            project_id=self.kwargs["project_id"],
        )


class MyActivityAPIView(generics.ListAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = EventLogSerializer

    def get_queryset(self):
        return ActivityService.get_my_activity(
            user=self.request.user,
        )
