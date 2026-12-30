from django.db.models import Subquery, OuterRef, Q
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.accounts.models import UserModel
from apps.audit.models import EventLog
from apps.workspaces.models import WorkspaceMember, Workspace
from apps.projects.models import ProjectMember, Project, ProjectStatus
from apps.tasks.models import Task, TaskStatus
from api.v1.activity.services import ActivityService



class ProfilePageService:

    @staticmethod
    def get_profile_data(user):
        return {
            "is_self": True,
            "profile": ProfilePageService.get_profile(user),
            "summary": ProfilePageService.get_profile_summary(user),
            "about": ProfilePageService.get_profile(user),
            "workspaces": ProfilePageService.get_profile_workspaces_queryset(user),
            "active_projects": ProfilePageService.get_profile_active_projects_queryset(user),
            "recent_activity": ProfilePageService.get_recent_activity_queryset(user),
            "contact": ProfilePageService.get_profile(user)
        }

    @staticmethod
    def get_user_profile_data(viewer, target_user_id):
        """Return target user's profile scoped strictly to workspaces and projects shared with viewer."""
        target_user = (
            UserModel.objects.select_related("avatar")
            .filter(id=target_user_id)
            .first()
        )
        if target_user is None:
            raise NotFound("User not found.")

        if viewer.id == target_user.id:
            return ProfilePageService.get_profile_data(viewer)

        viewer_ws_ids = WorkspaceMember.objects.filter(
            user=viewer
        ).values_list("workspace_id", flat=True)

        shared_ws_ids = list(
            WorkspaceMember.objects.filter(
                user=target_user,
                workspace_id__in=viewer_ws_ids,
            ).values_list("workspace_id", flat=True)
        )

        if not shared_ws_ids:
            raise PermissionDenied(
                "You do not share any workspace with this user."
            )

        shared_project_ids = list(
            Project.objects.filter(
                workspace_id__in=shared_ws_ids,
                members__user=target_user,
            )
            .filter(members__user=viewer)
            .values_list("id", flat=True)
            .distinct()
        )

        shared_workspaces = (
            Workspace.objects.filter(id__in=shared_ws_ids)
            .select_related("logo")
            .annotate(
                role=Subquery(
                    WorkspaceMember.objects.filter(
                        workspace=OuterRef("pk"),
                        user=target_user,
                    ).values("role")[:1]
                ),
                user_joined_at=Subquery(
                    WorkspaceMember.objects.filter(
                        workspace=OuterRef("pk"),
                        user=target_user,
                    ).values("joined_at")[:1]
                ),
            )
            .order_by("-user_joined_at")
        )

        shared_active_projects = (
            Project.objects.filter(id__in=shared_project_ids)
            .select_related("workspace")
            .exclude(
                status__in=[
                    ProjectStatus.CANCELLED,
                    ProjectStatus.COMPLETED,
                ]
            )
            .order_by("-updated_at")
        )

        assigned_tasks = (
            Task.objects.filter(
                assignee=target_user,
                project_id__in=shared_project_ids,
            )
            .exclude(
                status__in=[
                    TaskStatus.COMPLETED,
                    TaskStatus.CANCELLED,
                ]
            )
            .count()
        )

        completed_tasks = Task.objects.filter(
            assignee=target_user,
            project_id__in=shared_project_ids,
            status=TaskStatus.COMPLETED,
        ).count()

        recent_activity = (
            EventLog.objects.filter(
                actor=target_user,
                workspace_id__in=shared_ws_ids,
            )
            .filter(Q(project__isnull=True) | Q(project_id__in=shared_project_ids))
            .select_related("actor", "actor__avatar")
            .order_by("-created_at")[:10]
        )

        return {
            "is_self": False,
            "profile": target_user,
            "summary": {
                "workspaces": len(shared_ws_ids),
                "projects": len(shared_project_ids),
                "assigned_tasks": assigned_tasks,
                "completed_tasks": completed_tasks,
            },
            "about": target_user,
            "workspaces": shared_workspaces,
            "active_projects": shared_active_projects,
            "recent_activity": recent_activity,
            "contact": target_user,
        }

    @staticmethod
    def get_profile(user):
        return UserModel.objects.select_related(
            "avatar"
        ).get(
            id=user.id
        )

    @staticmethod
    def get_profile_summary(user):
        return {
            "workspaces": ProfilePageService.get_workspaces_count(user),
            "projects": ProfilePageService.get_projects_count(user),
            "assigned_tasks": ProfilePageService.get_assigned_tasks_count(user),
            "completed_tasks": ProfilePageService.get_completed_tasks_count(user)
        }
    
    @staticmethod
    def get_workspaces_count(user):
        return WorkspaceMember.objects.filter(
            user=user
        ).count()

    @staticmethod
    def get_projects_count(user):
        return ProjectMember.objects.filter(
            user=user
        ).count()

    @staticmethod
    def get_assigned_tasks_count(user):
        return Task.objects.filter(
            assignee=user
        ).exclude(
            status__in=[
                TaskStatus.COMPLETED,
                TaskStatus.CANCELLED
            ]
        ).count()

    @staticmethod
    def get_completed_tasks_count(user):
        return Task.objects.filter(
            assignee=user,
            status=TaskStatus.COMPLETED
        ).exclude(
            status=TaskStatus.CANCELLED
        ).count()

    # @staticmethod
    # def get_profile_about(user):

    @staticmethod
    def get_profile_workspaces_queryset(user):
      return (
        Workspace.objects.filter(
            members__user=user
        )
        .select_related(
            "logo"
        )
        .annotate(
            role=Subquery(
                WorkspaceMember.objects.filter(
                    workspace=OuterRef("pk"),
                    user=user,
                ).values("role")[:1]
            ),
            user_joined_at=Subquery(
                WorkspaceMember.objects.filter(
                    workspace=OuterRef("pk"),
                    user=user,
                ).values("joined_at")[:1]
            ),
        )
        .order_by("-user_joined_at")
      )

    @staticmethod
    def get_profile_active_projects_queryset(user):
        return Project.objects.filter(
            members__user=user
        ).select_related(
            "workspace"
        ).exclude(
            status__in=[
                TaskStatus.CANCELLED,
                TaskStatus.COMPLETED
            ]
        ).order_by("-updated_at")
    

    # @staticmethod
    # def get_profile_contact(user):
        # pass

    @staticmethod
    def get_recent_activity_queryset(user):
        return ActivityService.get_my_activity(user)[:10]


        

