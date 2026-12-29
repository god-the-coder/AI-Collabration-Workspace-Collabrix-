from rest_framework.exceptions import PermissionDenied, NotFound

from apps.audit.models import EventLog
from apps.workspaces.models import WorkspaceMember
from apps.projects.models import Project, ProjectMember


class ActivityService:

    @staticmethod
    def get_workspace_activity(user, workspace_id):

        is_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user=user,
        ).exists()

        if not is_member:
            raise PermissionDenied(
                "You don't have access to this workspace."
            )

        return (
            EventLog.objects
            .filter(workspace_id=workspace_id)
            .select_related("actor", "actor__avatar")
            .order_by("-created_at")
        )

    @staticmethod
    def get_project_activity(user, project_id):

        project = (
            Project.objects
            .filter(id=project_id)
            .first()
        )

        if project is None:
            raise NotFound("Project not found.")

        is_member = ProjectMember.objects.filter(
            project=project,
            user=user,
        ).exists()

        if not is_member:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        return (
            EventLog.objects
            .filter(project=project)
            .select_related("actor", "actor__avatar")
            .order_by("-created_at")
        )

    @staticmethod
    def get_my_activity(user):

        workspace_ids = WorkspaceMember.objects.filter(
            user=user,
        ).values_list("workspace_id", flat=True)

        return (
            EventLog.objects
            .filter(workspace_id__in=workspace_ids)
            .select_related("actor", "actor__avatar")
            .order_by("-created_at")
        )
