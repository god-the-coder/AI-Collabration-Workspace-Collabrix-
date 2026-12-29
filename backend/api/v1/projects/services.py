from apps.projects.models import ProjectMember, Project, ProjectStatus, ProjectRole, Milestone, MilestoneStatus
from django.utils import timezone
from django.db import transaction, IntegrityError
from django.db.models import Count, Prefetch, Q, Subquery, OuterRef
from apps.workspaces.models import Workspace, WorkspaceRole, WorkspaceMember
from apps.files.models import File, FileType
from rest_framework.exceptions import PermissionDenied, NotFound, ValidationError
from apps.tasks.models import TaskStatus, Task
from .serializers import TaskCardSerializer
from datetime import timedelta
from api.v1.notifications.services import NotificationService
from apps.audit.models import EventLog, EventType, EventResourceType
from api.v1.communications.lifecycle import ConversationLifecycleService
from api.v1.communications.realtime import broadcast_workspace_event
from common.cache import (
    get_or_set_isolated,
    invalidate_projects_summary,
    projects_summary_cache_key,
)

class ProjectsListService:

    @staticmethod
    def get_projects_data(user):
        return {
            "summary": ProjectsListService.get_projects_summary(user),
            "projects": ProjectsListService.get_projects_queryset(user)
        }

    @staticmethod
    def get_projects_summary(user):
        def _compute():
            now = timezone.now()
            counts = Project.objects.filter(
                members__user=user,
                is_archived=False,
                is_deleted=False,
            ).aggregate(
                total_projects=Count("id", distinct=True),
                active_projects=Count(
                    "id", filter=Q(status=ProjectStatus.ACTIVE), distinct=True
                ),
                completed_projects=Count(
                    "id", filter=Q(status=ProjectStatus.COMPLETED), distinct=True
                ),
                projects_at_risk=Count(
                    "id",
                    filter=Q(due_date__lt=now)
                    & ~Q(status__in=[ProjectStatus.COMPLETED, ProjectStatus.CANCELLED]),
                    distinct=True,
                ),
            )
            return {
                "total_projects": counts["total_projects"] or 0,
                "active_projects": counts["active_projects"] or 0,
                "completed_projects": counts["completed_projects"] or 0,
                "projects_at_risk": counts["projects_at_risk"] or 0,
            }

        return get_or_set_isolated(
            projects_summary_cache_key(user.id),
            _compute,
            ttl=30,
        )

    @staticmethod
    def get_projects_queryset(user):
        return Project.objects.filter(
            members__user=user,
            is_archived=False,
            is_deleted=False
        ).select_related(
            "workspace",
            "logo"
        ).prefetch_related(
            Prefetch(
                "members",
                queryset=ProjectMember.objects.select_related(
                    "user",
                    "user__avatar"
                )
            )
        ).annotate(
            members_count=Count(
                "members",
                distinct=True
            )
        ).order_by("-updated_at")



    @staticmethod
    def get_total_projects_count(user):
        return Project.objects.filter(
            members__user=user,
            is_archived=False,
            is_deleted=False
        ).distinct().count()

    @staticmethod
    def get_active_projects_count(user):
        return ProjectMember.objects.filter(
            user=user,
            project__status=ProjectStatus.ACTIVE,
            project__is_archived=False,
            project__is_deleted=False
        ).distinct().count()

    @staticmethod
    def get_completed_projects_count(user):
        return Project.objects.filter(
            members__user=user,
            status=ProjectStatus.COMPLETED,
            is_archived=False,
            is_deleted=False
        ).count()

    @staticmethod
    def get_projects_at_risk(user):
        return Project.objects.filter(
            members__user=user,
            is_archived=False,
            is_deleted=False,
            due_date__lt=timezone.now()
        ).exclude(
            status__in= [
                ProjectStatus.COMPLETED,
                ProjectStatus.CANCELLED
            ]
        ).count()


class NewProjectService:

    @staticmethod
    @transaction.atomic
    def create_project(user, validated_data):

        workspace=Workspace.objects.filter(
            id=validated_data["workspace_id"],
            members__user=user,
            members__role__in=[
                WorkspaceRole.OWNER,
                WorkspaceRole.ADMIN
            ]
        ).first()

        if workspace is None:
            raise PermissionDenied(
                "You don't have access to this workspace"
            )
        
        project=Project.objects.create(
            owner=user,
            name=validated_data["name"],
            description=validated_data.get("description", ""),
            due_date=validated_data.get("due_date"),
            workspace=workspace,
            start_date=validated_data["start_date"],
            status=validated_data["status"]
        )

        ProjectMember.objects.create(
          project=project,
          user=user,
          role=ProjectRole.ADMIN,
        )

        ConversationLifecycleService.ensure_project_conversation(
            project=project,
            owner=user,
        )

        NotificationService.project_created(
          actor=user,
          workspace=workspace,
          project=project,
        )

        EventLog.objects.create(
          workspace=workspace,
          project=project,
          actor=user,
          event_type=EventType.PROJECT_CREATED,
          title="Project created",
          description=f"{user.username} created project '{project.name}'.",
          resource_type=EventResourceType.PROJECT,
          resource_id=project.id,
          metadata={},
        )

        invalidate_projects_summary(user.id)
        broadcast_workspace_event(
            "project.created",
            workspace.id,
            project_id=project.id,
            data={"project_id": str(project.id), "name": project.name},
        )

        return project

class ProjectDetailService:

    @staticmethod
    def get_project(project_id, user):

        project = (
            Project.objects.filter(
                id=project_id,
                members__user=user
            )
            .select_related(
                "workspace",
                "logo"
            )
            .annotate(
                members_count=Count(
                    "members",
                    distinct=True
                ),
                total_tasks=Count(
                    "tasks",
                    distinct=True
                ),
                completed_tasks=Count(
                    "tasks",
                    filter=Q(
                        tasks__status=TaskStatus.COMPLETED
                    ),
                    distinct=True
                )
            )
            .first()
        )

        if project is None:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        return project

    @staticmethod
    def update_logo(user, project_id, logo_file):

        project = (
            Project.objects
            .filter(id=project_id)
            .select_related("logo")
            .first()
        )

        if project is None:
            raise NotFound("Project not found.")

        membership = ProjectMember.objects.filter(
            project=project,
            user=user
        ).first()

        if membership is None or membership.role != ProjectRole.ADMIN:
            raise PermissionDenied(
                "Only project admins can update the project logo."
            )

        extension = (
            logo_file.name.rsplit(".", 1)[-1]
            if "." in logo_file.name
            else ""
        )

        file = File.objects.create(
            workspace=project.workspace,
            uploaded_by=user,
            original_name=logo_file.name,
            file=logo_file,
            mime_type=logo_file.content_type,
            file_type=FileType.IMAGE,
            extension=extension,
            file_size=logo_file.size,
        )

        project.logo = file
        project.save(update_fields=["logo"])

        return project

    @staticmethod
    def set_archived(user, project_id, is_archived):

        project = (
            Project.objects
            .filter(id=project_id)
            .select_related("workspace")
            .first()
        )

        if project is None:
            raise NotFound("Project not found.")

        membership = ProjectMember.objects.filter(
            project=project,
            user=user
        ).first()

        if membership is None or membership.role != ProjectRole.ADMIN:
            raise PermissionDenied(
                "Only project admins can archive or unarchive this project."
            )

        if project.is_archived == is_archived:
            return project

        project.is_archived = is_archived
        project.archived_at = timezone.now() if is_archived else None
        project.save(update_fields=["is_archived", "archived_at"])
        invalidate_projects_summary(user.id)

        EventLog.objects.create(
            workspace=project.workspace,
            project=project,
            actor=user,
            event_type=(
                EventType.PROJECT_ARCHIVED
                if is_archived
                else EventType.PROJECT_UPDATED
            ),
            title="Project archived" if is_archived else "Project unarchived",
            description=(
                f"{user.username} archived project '{project.name}'."
                if is_archived
                else f"{user.username} unarchived project '{project.name}'."
            ),
            resource_type=EventResourceType.PROJECT,
            resource_id=project.id,
            metadata={},
        )

        return project


class ProjectOverviewService:

    @staticmethod
    def get_overview(user, project_id):

        project = (
            Project.objects.filter(
                id=project_id,
                members__user=user
            )
            .select_related(
                "workspace"
            )
            .annotate(

                members_count=Count(
                    "members",
                    distinct=True
                ),

                total_tasks=Count(
                    "tasks",
                    distinct=True
                ),

                todo_tasks=Count(
                    "tasks",
                    filter=Q(tasks__status=TaskStatus.TODO),
                    distinct=True
                ),

                in_progress_tasks=Count(
                    "tasks",
                    filter=Q(tasks__status=TaskStatus.IN_PROGRESS),
                    distinct=True
                ),

                review_tasks=Count(
                    "tasks",
                    filter=Q(tasks__status=TaskStatus.IN_REVIEW),
                    distinct=True
                ),

                completed_tasks=Count(
                    "tasks",
                    filter=Q(tasks__status=TaskStatus.COMPLETED),
                    distinct=True
                ),

                overdue_tasks=Count(
                    "tasks",
                    filter=(
                        Q(tasks__due_date__lt=timezone.localdate())
                        &
                        ~Q(tasks__status__in=[
                            TaskStatus.COMPLETED,
                            TaskStatus.CANCELLED
                        ])
                    ),
                    distinct=True
                )

            )
            .first()
        )

        if project is None:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        return project
    

class ProjectTasksService:

    @staticmethod
    def get_project_tasks(user, project_id):

        has_access = Project.objects.filter(
            id=project_id,
            members__user=user
        ).exists()

        if not has_access:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        tasks = (
            Task.objects.filter(
                project_id=project_id
            )
            .select_related(
                "assignee",
                "assignee__avatar"
            )
            .order_by(
                "created_at"
            )
        )

        summary = {
            "todo": 0,
            "in_progress": 0,
            "review": 0,
            "completed": 0,
        }

        grouped_tasks = {
            "todo": [],
            "in_progress": [],
            "review": [],
            "completed": [],
        }

        for task in tasks:

            task_data = TaskCardSerializer(task).data

            if task.status == TaskStatus.TODO:
                summary["todo"] += 1
                grouped_tasks["todo"].append(task_data)

            elif task.status == TaskStatus.IN_PROGRESS:
                summary["in_progress"] += 1
                grouped_tasks["in_progress"].append(task_data)

            elif task.status == TaskStatus.IN_REVIEW:
                summary["review"] += 1
                grouped_tasks["review"].append(task_data)

            elif task.status == TaskStatus.COMPLETED:
                summary["completed"] += 1
                grouped_tasks["completed"].append(task_data)

        return {
            "summary": summary,
            "tasks": grouped_tasks
        }
    


class ProjectMembersService:

    @staticmethod
    def get_members(user, project_id):

        project = Project.objects.filter(
            id=project_id,
            members__user=user
        ).first()

        if project is None:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        members = (
            ProjectMember.objects.filter(
                project=project
            )
            .select_related(
                "user",
                "user__avatar"
            )
            .annotate(

                workspace_role=Subquery(
                    WorkspaceMember.objects.filter(
                        workspace=project.workspace,
                        user=OuterRef("user")
                    ).values("role")[:1]
                ),

                assigned_tasks=Count(
                    "user__tasks_assigned",
                    distinct=True
                )

            )
            .order_by("user__username")
        )

        return {
            "members": members
        }


    @staticmethod
    def get_available_members(user, project_id):

        project = Project.objects.filter(
            id=project_id,
            members__user=user
        ).select_related(
            "workspace"
        ).first()

        if project is None:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        existing_member_ids = ProjectMember.objects.filter(
            project=project
        ).values_list(
            "user_id",
            flat=True
        )

        available_members = (
            WorkspaceMember.objects
            .filter(
                workspace=project.workspace
            )
            .exclude(
                user_id__in=existing_member_ids
            )
            .select_related(
                "user",
                "user__avatar"
            )
            .order_by("user__username")
        )

        return available_members


    @staticmethod
    @transaction.atomic
    def add_members(user, project_id, members_data):

        project = Project.objects.filter(
            id=project_id
        ).select_related(
            "workspace"
        ).first()

        if project is None:
            raise NotFound("Project not found.")

        requesting_membership = ProjectMember.objects.filter(
            project=project,
            user=user
        ).first()

        if requesting_membership is None:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        if requesting_membership.role != ProjectRole.ADMIN:
            raise PermissionDenied(
                "Only project admins can add members."
            )

        workspace_member_ids = set(
            WorkspaceMember.objects.filter(
                workspace=project.workspace,
                user_id__in=[
                    item["user_id"] for item in members_data
                ]
            ).values_list("user_id", flat=True)
        )

        existing_member_ids = set(
            ProjectMember.objects.filter(
                project=project
            ).values_list("user_id", flat=True)
        )

        added_members = []

        for item in members_data:

            target_user_id = item["user_id"]
            role = item.get("role", ProjectRole.MEMBER)

            if target_user_id not in workspace_member_ids:
                raise ValidationError(
                    "All selected members must belong to this "
                    "project's workspace."
                )

            if target_user_id in existing_member_ids:
                continue

            member = ProjectMember.objects.create(
                project=project,
                user_id=target_user_id,
                role=role,
            )

            ConversationLifecycleService.add_project_member(
                project=project,
                user=member.user,
            )

            existing_member_ids.add(target_user_id)
            added_members.append(member)

        for member in added_members:

            NotificationService.project_member_added(
                actor=user,
                recipient=member.user,
                project=project,
            )

        return ProjectMembersService.get_members(
            user, project_id
        )["members"]


    @staticmethod
    @transaction.atomic
    def remove_member(user, project_id, member_id):
        project = Project.objects.filter(id=project_id).first()
        if project is None:
            raise NotFound("Project not found.")

        requesting_membership = ProjectMember.objects.filter(
            project=project,
            user=user,
        ).first()
        if requesting_membership is None:
            raise PermissionDenied("You don't have access to this project.")
        if requesting_membership.role != ProjectRole.ADMIN:
            raise PermissionDenied(
                "Only project admins can remove members."
            )

        target_membership = ProjectMember.objects.select_related("user").filter(
            project=project,
            user_id=member_id,
        ).first()
        if target_membership is None:
            raise NotFound("Project member not found.")
        if target_membership.user_id == project.owner_id:
            raise ValidationError("The project owner cannot be removed.")

        target_membership.delete()
        ConversationLifecycleService.remove_project_member(
            project=project,
            user=target_membership.user,
        )


class MilestoneService:

    @staticmethod
    def _get_project_for_member(project_id, user):

        project = Project.objects.filter(
            id=project_id,
            members__user=user,
        ).select_related("workspace").first()

        if project is None:
            raise PermissionDenied(
                "You don't have access to this project."
            )

        return project

    @staticmethod
    def _require_admin(project, user):

        membership = ProjectMember.objects.filter(
            project=project,
            user=user,
        ).first()

        if membership is None or membership.role != ProjectRole.ADMIN:
            raise PermissionDenied(
                "Only project admins can manage milestones."
            )

        return membership

    @staticmethod
    def _with_task_counts(milestone):

        milestone.tasks_count = milestone.tasks.count()
        milestone.completed_tasks_count = milestone.tasks.filter(
            status=TaskStatus.COMPLETED
        ).count()

        return milestone

    @staticmethod
    def get_milestones(user, project_id):

        project = MilestoneService._get_project_for_member(project_id, user)

        return Milestone.objects.filter(
            project=project
        ).annotate(
            tasks_count=Count(
                "tasks",
                distinct=True,
            ),
            completed_tasks_count=Count(
                "tasks",
                filter=Q(tasks__status=TaskStatus.COMPLETED),
                distinct=True,
            ),
        ).order_by("due_date")

    @staticmethod
    @transaction.atomic
    def create_milestone(user, project_id, validated_data):

        project = MilestoneService._get_project_for_member(project_id, user)
        MilestoneService._require_admin(project, user)

        try:
            milestone = Milestone.objects.create(
                project=project,
                title=validated_data["title"],
                description=validated_data.get("description", ""),
                due_date=validated_data["due_date"],
                status=validated_data.get("status", MilestoneStatus.PENDING),
            )
        except IntegrityError:
            raise ValidationError(
                {"title": "A milestone with this title already exists in this project."}
            )

        EventLog.objects.create(
            workspace=project.workspace,
            project=project,
            actor=user,
            event_type=EventType.MILESTONE_CREATED,
            title="Milestone created",
            description=f"{user.username} created milestone '{milestone.title}'.",
            resource_type=EventResourceType.MILESTONE,
            resource_id=milestone.id,
            metadata={},
        )

        return MilestoneService._with_task_counts(milestone)

    @staticmethod
    @transaction.atomic
    def update_milestone(user, project_id, milestone_id, validated_data):

        project = MilestoneService._get_project_for_member(project_id, user)
        MilestoneService._require_admin(project, user)

        milestone = Milestone.objects.filter(
            id=milestone_id,
            project=project,
        ).first()

        if milestone is None:
            raise NotFound("Milestone not found.")

        was_completed = milestone.status == MilestoneStatus.COMPLETED

        for field in ("title", "description", "due_date", "status"):
            if field in validated_data:
                setattr(milestone, field, validated_data[field])

        try:
            milestone.save()
        except IntegrityError:
            raise ValidationError(
                {"title": "A milestone with this title already exists in this project."}
            )

        now_completed = milestone.status == MilestoneStatus.COMPLETED
        just_completed = now_completed and not was_completed

        EventLog.objects.create(
            workspace=project.workspace,
            project=project,
            actor=user,
            event_type=(
                EventType.MILESTONE_COMPLETED
                if just_completed
                else EventType.MILESTONE_UPDATED
            ),
            title="Milestone completed" if just_completed else "Milestone updated",
            description=(
                f"{user.username} completed milestone '{milestone.title}'."
                if just_completed
                else f"{user.username} updated milestone '{milestone.title}'."
            ),
            resource_type=EventResourceType.MILESTONE,
            resource_id=milestone.id,
            metadata={},
        )

        return MilestoneService._with_task_counts(milestone)

    @staticmethod
    @transaction.atomic
    def delete_milestone(user, project_id, milestone_id):

        project = MilestoneService._get_project_for_member(project_id, user)
        MilestoneService._require_admin(project, user)

        milestone = Milestone.objects.filter(
            id=milestone_id,
            project=project,
        ).first()

        if milestone is None:
            raise NotFound("Milestone not found.")

        if milestone.tasks.exists():
            raise ValidationError(
                "Unassign this milestone's tasks before deleting it."
            )

        EventLog.objects.create(
            workspace=project.workspace,
            project=project,
            actor=user,
            event_type=EventType.MILESTONE_DELETED,
            title="Milestone deleted",
            description=f"{user.username} deleted milestone '{milestone.title}'.",
            resource_type=EventResourceType.MILESTONE,
            resource_id=milestone.id,
            metadata={},
        )

        milestone.delete()

