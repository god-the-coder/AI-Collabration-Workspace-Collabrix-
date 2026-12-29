from django.utils import timezone
from django.db import transaction
from django.db.models import Count, Q
from rest_framework.exceptions import PermissionDenied, ValidationError, NotFound

from apps.tasks.models import Task, TaskComment, TaskStatus, TaskPriorities
from apps.accounts.models import UserModel
from apps.workspaces.models import WorkspaceMember, WorkspaceRole, Workspace
from apps.projects.models import ProjectMember, Project, Milestone
from api.v1.notifications.services import NotificationService
from api.v1.communications.realtime import broadcast_workspace_event
from apps.audit.models import EventLog, EventType, EventResourceType

from datetime import timedelta


# class TaskActionService:
#     """
#     Service with task actions: complete_task and delete_task
#     """

#     @staticmethod
#     @transaction.atomic
#     def complete_task(user, task_id):
#         """
#         Mark task completed.

#         - Validate task exists.
#         - Validate workspace/project access (user must be a member of the workspace or project).
#         - Prevent completing already completed tasks.
#         - Update completed_at if model contains it.
#         - Return updated task.
#         - Create notification using NotificationService (if supported).
#         - Create recent activity using EventLog.
#         """
#         task = Task.objects.select_related("workspace", "project").filter(id=task_id).first()
#         if task is None:
#             raise NotFound("Task not found")

#         # Access check: membership in workspace OR membership in project (if project is set)
#         has_workspace_membership = WorkspaceMember.objects.filter(workspace=task.workspace, user=user).exists()
#         has_project_membership = False
#         if task.project:
#             has_project_membership = ProjectMember.objects.filter(project=task.project, user=user).exists()

#         if not (has_workspace_membership or has_project_membership):
#             raise PermissionDenied("You don't have access to this task's workspace or project")

#         if task.status == TaskStatus.COMPLETED:
#             raise ValidationError("Task is already completed")

#         task.status = TaskStatus.COMPLETED

#         # Update completed_at if the model has it
#         try:
#             task.completed_at = timezone.now()
#         except Exception:
#             # If model does not contain it or assignment fails, ignore
#             pass

#         task.save()

#         # Notification: attempt to use NotificationService if a method exists.
#         try:
#             NotificationService.task_completed(
#                 actor=user,
#                 workspace=task.workspace,
#                 task=task
#             )
#         except Exception:
#             # ignore if not implemented
#             pass

#         # Recent activity / audit log
#         try:
#             EventLog.objects.create(
#                 event_type="TASK_COMPLETED",
#                 title="Task completed",
#                 description=f"{user.username} completed task '{task.title}'",
#                 resource_type="TASK",
#                 resource_id=task.id,
#                 metadata={"workspace_id": str(task.workspace.id), "project_id": str(task.project.id) if task.project else None},
#                 actor=user
#             )
#         except Exception:
#             pass

#         return task

#     @staticmethod
#     @transaction.atomic
#     def delete_task(user, task_id):
#         """
#         Delete task.

#         - Validate task exists.
#         - Validate permissions: workspace owner/admin or task creator can delete.
#         - Delete task.
#         - Return success response or raise appropriate errors.
#         - Create notification using NotificationService (if supported).
#         - Create recent activity using EventLog.
#         """
#         task = Task.objects.select_related("workspace", "created_by").filter(id=task_id).first()
#         if task is None:
#             raise NotFound("Task not found")

#         workspace = task.workspace

#         # Permission: workspace OWNER or ADMIN OR task creator
#         is_workspace_admin = WorkspaceMember.objects.filter(
#             workspace=workspace,
#             user=user,
#             role__in=[WorkspaceRole.OWNER, WorkspaceRole.ADMIN]
#         ).exists()

#         if not (is_workspace_admin or task.created_by_id == user.id):
#             raise PermissionDenied("You don't have permission to delete this task")

#         # Keep some info for notifications / activity after deletion
#         task_title = task.title
#         task_workspace = task.workspace

#         # Delete task
#         task.delete()

#         # Notification via NotificationService if available
#         try:
#             NotificationService.task_deleted(
#                 actor=user,
#                 workspace=task_workspace,
#                 title=task_title
#             )
#         except Exception:
#             pass

#         # Recent activity / audit log
#         try:
#             EventLog.objects.create(
#                 event_type="TASK_DELETED",
#                 title="Task deleted",
#                 description=f"{user.username} deleted task '{task_title}'",
#                 resource_type="TASK",
#                 resource_id=task_id,
#                 metadata={"workspace_id": str(task_workspace.id)},
#                 actor=user
#             )
#         except Exception:
#             pass

#         return {"detail": "Task deleted successfully"}


# class TaskService:

#     @staticmethod
#     @transaction.atomic
#     def create_task(user, workspace_id, validated_data):

#         workspace = Workspace.objects.filter(
#             id=workspace_id
#         ).first()

#         if workspace is None:
#             raise NotFound("Workspace not found.")

#         workspace_member = WorkspaceMember.objects.filter(
#             workspace=workspace,
#             user=user
#         ).first()

#         if workspace_member is None:
#             raise PermissionDenied(
#                 "You don't have access to this workspace."
#             )

#         project = None
#         project_id = validated_data.get("project_id")

#         if project_id:
#             project = Project.objects.filter(
#                 id=project_id,
#                 workspace=workspace
#             ).first()

#             if project is None:
#                 raise ValidationError(
#                     {
#                         "project_id": "Project does not belong to this workspace."
#                     }
#                 )

#             is_project_member = ProjectMember.objects.filter(
#                 project=project,
#                 user=user
#             ).exists()

#             if not is_project_member:
#                 raise PermissionDenied(
#                     "You don't have access to this project."
#                 )

#         assignee = None
#         assignee_id = validated_data.get("assignee_id")

#         if assignee_id:
#             assignee = UserModel.objects.filter(
#                 id=assignee_id
#             ).first()

#             if assignee is None:
#                 raise ValidationError(
#                     {
#                         "assignee_id": "Assignee not found."
#                     }
#                 )

#             is_workspace_member = WorkspaceMember.objects.filter(
#                 workspace=workspace,
#                 user=assignee
#             ).exists()

#             if not is_workspace_member:
#                 raise ValidationError(
#                     {
#                         "assignee_id": "Assignee is not a member of this workspace."
#                     }
#                 )

#             if project:
#                 is_project_member = ProjectMember.objects.filter(
#                     project=project,
#                     user=assignee
#                 ).exists()

#                 if not is_project_member:
#                     raise ValidationError(
#                         {
#                             "assignee_id": "Assignee is not a member of this project."
#                         }
#                     )

#         parent_task = None
#         parent_task_id = validated_data.get("parent_task_id")

#         if parent_task_id:
#             parent_task = Task.objects.filter(
#                 id=parent_task_id,
#                 workspace=workspace
#             ).first()

#             if parent_task is None:
#                 raise ValidationError(
#                     {
#                         "parent_task_id": "Parent task not found in this workspace."
#                     }
#                 )

#             if parent_task.project_id != (
#                 project.id if project else None
#             ):
#                 raise ValidationError(
#                     {
#                         "parent_task_id": (
#                             "Parent task must belong to the same project."
#                         )
#                     }
#                 )

#         milestone = None
#         milestone_id = validated_data.get("milestone_id")

#         if milestone_id:
#             milestone = Milestone.objects.filter(
#                 id=milestone_id,
#                 project=project
#             ).first()

#             if milestone is None:
#                 raise ValidationError(
#                     {
#                         "milestone_id": (
#                             "Milestone not found for this project."
#                         )
#                     }
#                 )

#         task = Task.objects.create(
#             workspace=workspace,
#             project=project,
#             created_by=user,
#             assignee=assignee,
#             parent_task=parent_task,
#             milestone=milestone,
#             title=validated_data["title"],
#             description=validated_data.get("description"),
#             priority=validated_data.get(
#                 "priority",
#                 TaskPriorities.MEDIUM
#             ),
#             status=validated_data.get(
#                 "status",
#                 TaskStatus.TODO
#             ),
#             due_date=validated_data.get("due_date")
#         )

#         return task


class GlobalTaskService:


    @staticmethod
    def get_global_tasks(user):

        today = timezone.localdate()

        # Monday = 0, Sunday = 6
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=7)

        # ---------------------------------------------------------
        # Base queryset
        # ---------------------------------------------------------

        base_queryset = (
            Task.objects
            .filter(
                assignee=user,
                workspace__members__user=user,
            )
            .select_related(
                "workspace",
                "project",
                "assignee",
                "created_by",
            )
            .distinct()
        )

        # ---------------------------------------------------------
        # Overview statistics (single conditional aggregate query)
        # ---------------------------------------------------------
        open_filter = ~Q(status__in=[TaskStatus.COMPLETED, TaskStatus.CANCELLED])
        overview_counts = base_queryset.aggregate(
            assigned_to_me=Count("id", distinct=True),
            due_today=Count("id", filter=Q(due_date=today) & open_filter, distinct=True),
            overdue=Count("id", filter=Q(due_date__lt=today) & open_filter, distinct=True),
            completed_this_week=Count(
                "id",
                filter=Q(
                    status=TaskStatus.COMPLETED,
                    completed_at__date__gte=week_start,
                    completed_at__date__lt=week_end,
                ),
                distinct=True,
            ),
        )

        # ---------------------------------------------------------
        # Task lists (evaluate once and reuse len() for counts)
        # ---------------------------------------------------------

        due_today_tasks = list(
            base_queryset
            .filter(due_date=today)
            .exclude(
                status__in=[
                    TaskStatus.COMPLETED,
                    TaskStatus.CANCELLED,
                ]
            )
            .order_by("due_date", "-updated_at")
        )

        overdue_tasks = list(
            base_queryset
            .filter(due_date__lt=today)
            .exclude(
                status__in=[
                    TaskStatus.COMPLETED,
                    TaskStatus.CANCELLED,
                ]
            )
            .order_by("due_date", "-updated_at")
        )

        upcoming_tasks = list(
            base_queryset
            .filter(due_date__gt=today)
            .exclude(
                status__in=[
                    TaskStatus.COMPLETED,
                    TaskStatus.CANCELLED,
                ]
            )
            .order_by("due_date", "-updated_at")
        )

        return {
            "overview": {
                "assigned_to_me": overview_counts["assigned_to_me"] or 0,
                "due_today": overview_counts["due_today"] or 0,
                "overdue": overview_counts["overdue"] or 0,
                "completed_this_week": overview_counts["completed_this_week"] or 0,
            },

            "due_today": {
                "count": len(due_today_tasks),
                "tasks": due_today_tasks,
            },

            "overdue": {
                "count": len(overdue_tasks),
                "tasks": overdue_tasks,
            },

            "upcoming": {
                "count": len(upcoming_tasks),
                "tasks": upcoming_tasks,
            },
        }



class TaskService:

    @staticmethod
    @transaction.atomic
    def create_task(user, workspace, validated_data):
        project_id = validated_data.get("project_id")
        assignee_id = validated_data.get("assignee_id")
        milestone_id = validated_data.get("milestone_id")
        parent_task_id = validated_data.get("parent_task_id")

        # ---------------------------------------------------------
        # Workspace access
        # ---------------------------------------------------------

        is_workspace_member = WorkspaceMember.objects.filter(
            workspace=workspace,
            user=user,
        ).exists()

        if not is_workspace_member:
            raise PermissionDenied(
                "You don't have access to this workspace"
            )

        # ---------------------------------------------------------
        # Project validation
        # ---------------------------------------------------------

        project = None

        if project_id:
            from apps.projects.models import Project

            project = Project.objects.filter(
                id=project_id,
                workspace=workspace,
            ).first()

            if project is None:
                raise ValidationError(
                    {"project_id": "Project does not belong to this workspace"}
                )

        # ---------------------------------------------------------
        # Assignee validation
        # ---------------------------------------------------------

        assignee = None

        if assignee_id:
            from apps.accounts.models import UserModel

            assignee = UserModel.objects.filter(
                id=assignee_id,
                is_active=True,
            ).first()

            if assignee is None:
                raise ValidationError(
                    {"assignee_id": "Invalid assignee"}
                )

            is_assignee_workspace_member = WorkspaceMember.objects.filter(
                workspace=workspace,
                user=assignee,
            ).exists()

            if not is_assignee_workspace_member:
                raise ValidationError(
                    {
                        "assignee_id":
                        "Assignee must be a member of this workspace"
                    }
                )

            if project:
                is_assignee_project_member = ProjectMember.objects.filter(
                    project=project,
                    user=assignee,
                ).exists()

                if not is_assignee_project_member:
                    raise ValidationError(
                        {
                            "assignee_id":
                            "Assignee must be a member of this project"
                        }
                    )

        # ---------------------------------------------------------
        # Milestone validation
        # ---------------------------------------------------------

        milestone = None

        if milestone_id:
            from apps.projects.models import Milestone

            milestone = Milestone.objects.filter(
                id=milestone_id,
                project=project,
            ).first()

            if milestone is None:
                raise ValidationError(
                    {
                        "milestone_id":
                        "Milestone does not belong to this project"
                    }
                )

        # ---------------------------------------------------------
        # Parent task validation
        # ---------------------------------------------------------

        parent_task = None

        if parent_task_id:
            parent_task = Task.objects.filter(
                id=parent_task_id,
                workspace=workspace,
            ).first()

            if parent_task is None:
                raise ValidationError(
                    {
                        "parent_task_id":
                        "Parent task does not belong to this workspace"
                    }
                )

            parent_project_id = (
                project.id if project else None
            )

            if parent_task.project_id != parent_project_id:
                raise ValidationError(
                    {
                        "parent_task_id":
                        "Parent task must belong to the same project"
                    }
                )

        # ---------------------------------------------------------
        # Task status
        # ---------------------------------------------------------
        #
        # New tasks always start as TODO.
        # Completion must happen through complete_task().
        # ---------------------------------------------------------

        task = Task.objects.create(
            workspace=workspace,
            project=project,
            created_by=user,
            assignee=assignee,
            milestone=milestone,
            parent_task=parent_task,
            title=validated_data["title"],
            description=validated_data.get("description"),
            priority=validated_data.get("priority"),
            status=TaskStatus.TODO,
            due_date=validated_data.get("due_date"),
        )

        EventLog.objects.create(
            workspace=workspace,
            project=project,
            actor=user,
            event_type=EventType.TASK_CREATED,
            title="Task created",
            description=f"{user.username} created task '{task.title}'",
            resource_type=EventResourceType.TASK,
            resource_id=task.id,
            metadata={
                "project_id": str(project.id) if project else None,
            },
        )

        broadcast_workspace_event(
            "task.created",
            workspace.id,
            project_id=project.id if project else None,
            data={"task_id": str(task.id), "title": task.title, "status": task.status},
        )

        return task


class TaskDetailService:

    @staticmethod
    def get_task_detail(user, task_id):
        task = (
            Task.objects
            .select_related(
                "workspace",
                "project",
                "assignee",
                "milestone",
                "parent_task",
                "created_by",
            )
            .prefetch_related(
                "subtasks",
            )
            .filter(id=task_id)
            .first()
        )

        if task is None:
            raise NotFound("Task not found")

        # ---------------------------------------------------------
        # Workspace access
        # ---------------------------------------------------------

        has_workspace_membership = WorkspaceMember.objects.filter(
            workspace=task.workspace,
            user=user,
        ).exists()

        # ---------------------------------------------------------
        # Project access
        # ---------------------------------------------------------

        has_project_membership = False

        if task.project:
            has_project_membership = ProjectMember.objects.filter(
                project=task.project,
                user=user,
            ).exists()

        if not (
            has_workspace_membership
            or has_project_membership
        ):
            raise PermissionDenied(
                "You don't have access to this task's workspace or project"
            )

        return task


class TaskActionService:

    @staticmethod
    @transaction.atomic
    def complete_task(user, task_id):

        # Lock the row so two simultaneous completion requests
        # cannot both pass the status check.
        task = (
            Task.objects
            .select_for_update(of=("self",))
            .select_related(
                "workspace",
                "project",
            )
            .filter(id=task_id)
            .first()
        )

        if task is None:
            raise NotFound("Task not found")

        # ---------------------------------------------------------
        # Access check
        # ---------------------------------------------------------

        has_workspace_membership = WorkspaceMember.objects.filter(
            workspace=task.workspace,
            user=user,
        ).exists()

        has_project_membership = False

        if task.project:
            has_project_membership = ProjectMember.objects.filter(
                project=task.project,
                user=user,
            ).exists()

        if not (
            has_workspace_membership
            or has_project_membership
        ):
            raise PermissionDenied(
                "You don't have access to this task's workspace or project"
            )

        # ---------------------------------------------------------
        # Already completed
        # ---------------------------------------------------------

        if task.status == TaskStatus.COMPLETED:
            raise ValidationError(
                "Task is already completed"
            )

        # ---------------------------------------------------------
        # Complete task
        # ---------------------------------------------------------

        task.status = TaskStatus.COMPLETED
        task.completed_at = timezone.now()

        task.save(
            update_fields=[
                "status",
                "completed_at",
                "updated_at",
            ]
        )

        # ---------------------------------------------------------
        # Notification
        # ---------------------------------------------------------

        try:
            NotificationService.task_completed(
                actor=user,
                workspace=task.workspace,
                task=task,
            )
        except Exception:
            pass

        # ---------------------------------------------------------
        # Activity / Audit log
        # ---------------------------------------------------------

        EventLog.objects.create(
            workspace=task.workspace,
            project=task.project,
            actor=user,
            event_type=EventType.TASK_COMPLETED,
            title="Task completed",
            description=(
                f"{user.username} completed task "
                f"'{task.title}'"
            ),
            resource_type=EventResourceType.TASK,
            resource_id=task.id,
            metadata={
                "project_id": (
                    str(task.project.id)
                    if task.project
                    else None
                ),
            },
        )

        broadcast_workspace_event(
            "task.updated",
            task.workspace_id,
            project_id=task.project_id,
            data={
                "task_id": str(task.id),
                "status": task.status,
                "updated_at": task.updated_at.isoformat() if task.updated_at else None,
            },
        )

        return task

    @staticmethod
    @transaction.atomic
    def update_task(user, task_id, validated_data):
        """Update task fields, including for already-completed tasks."""
        task = (
            Task.objects
            .select_for_update(of=("self",))
            .select_related(
                "workspace",
                "project",
                "assignee",
                "milestone",
                "parent_task",
                "created_by",
            )
            .filter(id=task_id)
            .first()
        )

        if task is None:
            raise NotFound("Task not found")

        has_workspace_membership = WorkspaceMember.objects.filter(
            workspace=task.workspace,
            user=user,
        ).exists()
        has_project_membership = (
            ProjectMember.objects.filter(project=task.project, user=user).exists()
            if task.project
            else False
        )
        if not (has_workspace_membership or has_project_membership):
            raise PermissionDenied(
                "You don't have access to this task's workspace or project"
            )

        previous_status = task.status
        previous_assignee_id = task.assignee_id
        update_fields = []

        for field in ("title", "description", "priority", "due_date"):
            if field in validated_data and getattr(task, field) != validated_data[field]:
                setattr(task, field, validated_data[field])
                update_fields.append(field)

        if "assignee_id" in validated_data:
            assignee_id = validated_data["assignee_id"]
            if assignee_id is None:
                if task.assignee_id is not None:
                    task.assignee = None
                    update_fields.append("assignee")
            else:
                assignee = UserModel.objects.filter(id=assignee_id).first()
                if assignee is None:
                    raise ValidationError({"assignee_id": "Assignee user not found."})
                if not WorkspaceMember.objects.filter(workspace=task.workspace, user=assignee).exists():
                    raise ValidationError({"assignee_id": "Assignee must be a member of this workspace."})
                if task.project and not ProjectMember.objects.filter(project=task.project, user=assignee).exists():
                    raise ValidationError({"assignee_id": "Assignee must be a member of this project."})
                if task.assignee_id != assignee.id:
                    task.assignee = assignee
                    update_fields.append("assignee")

        if "milestone_id" in validated_data:
            milestone_id = validated_data["milestone_id"]
            if milestone_id is None:
                if task.milestone_id is not None:
                    task.milestone = None
                    update_fields.append("milestone")
            else:
                if not task.project:
                    raise ValidationError({"milestone_id": "Task must belong to a project to set a milestone."})
                milestone = Milestone.objects.filter(id=milestone_id, project=task.project).first()
                if milestone is None:
                    raise ValidationError({"milestone_id": "Milestone does not belong to this project."})
                if task.milestone_id != milestone.id:
                    task.milestone = milestone
                    update_fields.append("milestone")

        if "status" in validated_data:
            new_status = validated_data["status"]
            if new_status != task.status:
                task.status = new_status
                update_fields.append("status")
                if new_status == TaskStatus.COMPLETED:
                    task.completed_at = timezone.now()
                    update_fields.append("completed_at")
                elif previous_status == TaskStatus.COMPLETED and task.completed_at is not None:
                    task.completed_at = None
                    update_fields.append("completed_at")

        if update_fields:
            update_fields.append("updated_at")
            task.save(update_fields=update_fields)

            if "status" in update_fields:
                if task.status == TaskStatus.COMPLETED:
                    try:
                        NotificationService.task_completed(
                            actor=user,
                            workspace=task.workspace,
                            task=task,
                        )
                    except Exception:
                        pass
                    EventLog.objects.create(
                        workspace=task.workspace,
                        project=task.project,
                        actor=user,
                        event_type=EventType.TASK_COMPLETED,
                        title="Task completed",
                        description=f"{user.username} completed task '{task.title}'",
                        resource_type=EventResourceType.TASK,
                        resource_id=task.id,
                        metadata={"project_id": str(task.project.id) if task.project else None},
                    )
                else:
                    EventLog.objects.create(
                        workspace=task.workspace,
                        project=task.project,
                        actor=user,
                        event_type=EventType.TASK_STATUS_CHANGED,
                        title="Task status changed",
                        description=f"{user.username} changed status of '{task.title}' from {previous_status} to {task.status}",
                        resource_type=EventResourceType.TASK,
                        resource_id=task.id,
                        metadata={
                            "project_id": str(task.project.id) if task.project else None,
                            "from_status": previous_status,
                            "to_status": task.status,
                        },
                    )

            if "assignee" in update_fields and task.assignee_id != previous_assignee_id:
                EventLog.objects.create(
                    workspace=task.workspace,
                    project=task.project,
                    actor=user,
                    event_type=EventType.TASK_ASSIGNED,
                    title="Task assigned",
                    description=(
                        f"{user.username} assigned '{task.title}' to {task.assignee.username}"
                        if task.assignee
                        else f"{user.username} unassigned '{task.title}'"
                    ),
                    resource_type=EventResourceType.TASK,
                    resource_id=task.id,
                    metadata={"project_id": str(task.project.id) if task.project else None},
                )

        detailed_task = TaskDetailService.get_task_detail(user=user, task_id=task.id)
        broadcast_workspace_event(
            "task.updated",
            task.workspace_id,
            project_id=task.project_id,
            data={
                "task_id": str(task.id),
                "status": task.status,
                "updated_at": task.updated_at.isoformat() if task.updated_at else None,
            },
        )
        return detailed_task

    @staticmethod
    @transaction.atomic
    def delete_task(user, task_id):

        task = (
            Task.objects
            .select_for_update(of=("self",))
            .select_related(
                "workspace",
                "project",
                "created_by",
            )
            .filter(id=task_id)
            .first()
        )

        if task is None:
            raise NotFound("Task not found")

        workspace = task.workspace

        is_workspace_admin = WorkspaceMember.objects.filter(
            workspace=workspace,
            user=user,
            role__in=[
                WorkspaceRole.OWNER,
                WorkspaceRole.ADMIN,
            ],
        ).exists()


        if not (
            is_workspace_admin
            or task.created_by_id == user.id
        ):
            raise PermissionDenied(
                "You don't have permission to delete this task"
            )

        # Store required information before deletion.
        task_title = task.title
        task_workspace = task.workspace
        task_project = task.project
        task_id = task.id


        task.delete()

        try:
            NotificationService.task_deleted(
                actor=user,
                workspace=task_workspace,
                title=task_title,
            )
        except Exception:
            pass

        EventLog.objects.create(
            workspace=task_workspace,
            project=task_project,
            actor=user,
            event_type=EventType.TASK_DELETED,
            title="Task deleted",
            description=(
                f"{user.username} deleted task "
                f"'{task_title}'"
            ),
            resource_type=EventResourceType.TASK,
            resource_id=task_id,
            metadata={
                "project_id": (
                    str(task_project.id)
                    if task_project
                    else None
                ),
            },
        )

        broadcast_workspace_event(
            "task.deleted",
            task_workspace.id,
            project_id=task_project.id if task_project else None,
            data={"task_id": str(task_id)},
        )

        return {
            "detail": "Task deleted successfully"
        }


class TaskCommentService:

    @staticmethod
    def _ensure_task_access(user, task):
        has_workspace_membership = WorkspaceMember.objects.filter(
            workspace=task.workspace,
            user=user,
        ).exists()
        has_project_membership = (
            ProjectMember.objects.filter(project=task.project, user=user).exists()
            if task.project
            else False
        )
        if not (has_workspace_membership or has_project_membership):
            raise PermissionDenied(
                "You don't have access to this task's workspace or project"
            )

    @staticmethod
    def list_comments(user, task_id):
        task = Task.objects.select_related("workspace", "project").filter(id=task_id).first()
        if task is None:
            raise NotFound("Task not found")
        TaskCommentService._ensure_task_access(user, task)
        return (
            TaskComment.objects
            .filter(task=task)
            .select_related("author", "author__avatar")
            .order_by("created_at")
        )

    @staticmethod
    def create_comment(user, task_id, content):
        task = Task.objects.select_related("workspace", "project").filter(id=task_id).first()
        if task is None:
            raise NotFound("Task not found")
        TaskCommentService._ensure_task_access(user, task)
        comment = TaskComment.objects.create(
            task=task,
            author=user,
            content=content,
        )
        created = (
            TaskComment.objects
            .select_related("author", "author__avatar")
            .get(id=comment.id)
        )
        broadcast_workspace_event(
            "comment.created",
            task.workspace_id,
            project_id=task.project_id,
            data={"task_id": str(task.id), "comment_id": str(created.id)},
        )
        return created

    @staticmethod
    def update_comment(user, comment_id, content):
        comment = (
            TaskComment.objects
            .select_related("task", "task__workspace", "task__project", "author", "author__avatar")
            .filter(id=comment_id)
            .first()
        )
        if comment is None:
            raise NotFound("Comment not found")
        TaskCommentService._ensure_task_access(user, comment.task)
        if comment.author_id != user.id:
            raise PermissionDenied("You can only edit your own comments.")
        comment.content = content
        comment.edited_at = timezone.now()
        comment.save(update_fields=["content", "edited_at", "updated_at"])
        broadcast_workspace_event(
            "comment.updated",
            comment.task.workspace_id,
            project_id=comment.task.project_id,
            data={"task_id": str(comment.task_id), "comment_id": str(comment.id)},
        )
        return comment

    @staticmethod
    def delete_comment(user, comment_id):
        comment = (
            TaskComment.objects
            .select_related("task", "task__workspace", "task__project")
            .filter(id=comment_id)
            .first()
        )
        if comment is None:
            raise NotFound("Comment not found")
        TaskCommentService._ensure_task_access(user, comment.task)
        is_admin = WorkspaceMember.objects.filter(
            workspace=comment.task.workspace,
            user=user,
            role__in=[WorkspaceRole.OWNER, WorkspaceRole.ADMIN],
        ).exists()
        if comment.author_id != user.id and not is_admin:
            raise PermissionDenied("You do not have permission to delete this comment.")
        ws_id = comment.task.workspace_id
        proj_id = comment.task.project_id
        t_id = comment.task_id
        comment.delete()
        broadcast_workspace_event(
            "comment.deleted",
            ws_id,
            project_id=proj_id,
            data={"task_id": str(t_id), "comment_id": str(comment_id)},
        )
        return {"detail": "Comment deleted"}
