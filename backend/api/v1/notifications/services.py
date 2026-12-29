from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound

from api.v1.communications.realtime import broadcast_notification_event
from apps.accounts.models import UserSettingsModel
from apps.notifications.models import Notification, NotificationType, NotificationTargetType


PREF_FIELD_BY_TYPE = {
    NotificationType.TASK_ASSIGNED: "inapp_tasks",
    NotificationType.TASK_COMMENT: "inapp_tasks",
    NotificationType.TASK_DUE: "inapp_tasks",
    NotificationType.TASK_OVERDUE: "inapp_tasks",
    NotificationType.PROJECT_ADDED: "inapp_projects",
    NotificationType.PROJECT_INVITATION: "inapp_projects",
    NotificationType.WORKSPACE_INVITATION: "inapp_workspaces",
    NotificationType.OWNERSHIP_TRANSFER: "inapp_workspaces",
    NotificationType.MENTION: "inapp_mentions",
}

GROUP_WINDOW = timedelta(minutes=10)


class NotificationService:

    @staticmethod
    def get_notifications(user, page=1, page_size=30, unread_only=False, query=""):
        try:
            safe_page = max(1, int(page))
        except (TypeError, ValueError):
            safe_page = 1

        try:
            safe_page_size = max(1, min(int(page_size), 100))
        except (TypeError, ValueError):
            safe_page_size = 30

        qs = (
            Notification.objects
            .filter(recipient=user)
            .select_related("actor")
        )

        if unread_only:
            qs = qs.filter(is_read=False)

        q = (query or "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(message__icontains=q))

        total = qs.count()
        offset = (safe_page - 1) * safe_page_size
        notifications = list(qs[offset:offset + safe_page_size])

        unread_count = Notification.objects.filter(
            recipient=user,
            is_read=False
        ).count()

        total_pages = max(1, (total + safe_page_size - 1) // safe_page_size)

        return {
            "unread_count": unread_count,
            "notifications": notifications,
            "pagination": {
                "page": safe_page,
                "page_size": safe_page_size,
                "total": total,
                "total_pages": total_pages,
                "has_next": safe_page < total_pages,
                "has_previous": safe_page > 1,
            },
        }

    @staticmethod
    def mark_as_read(user, notification_id):
        try:
            notification = Notification.objects.get(
                id=notification_id,
                recipient=user,
            )
        except Notification.DoesNotExist:
            raise NotFound("Notification not found.")

        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at"])
            broadcast_notification_event(
                user.id,
                "notification.updated",
                {"notification_id": str(notification.id), "is_read": True},
            )

        return notification

    @staticmethod
    def mark_all_as_read(user):
        Notification.objects.filter(
            recipient=user,
            is_read=False,
        ).update(
            is_read=True,
            read_at=timezone.now(),
        )
        broadcast_notification_event(
            user.id,
            "notification.updated",
            {"all_read": True, "unread_count": 0},
        )

        return {
            "unread_count": 0,
        }

    @staticmethod
    def delete_notification(user, notification_id):
        try:
            notification = Notification.objects.get(
                id=notification_id,
                recipient=user,
            )
        except Notification.DoesNotExist:
            raise NotFound("Notification not found.")

        deleted_id = str(notification.id)
        notification.delete()
        unread_count = Notification.objects.filter(
            recipient=user,
            is_read=False,
        ).count()
        broadcast_notification_event(
            user.id,
            "notification.updated",
            {"deleted_id": deleted_id, "unread_count": unread_count},
        )

        return {
            "unread_count": unread_count,
        }

    @staticmethod
    def clear_all(user):
        Notification.objects.filter(
            recipient=user,
        ).delete()
        broadcast_notification_event(
            user.id,
            "notification.cleared",
            {"unread_count": 0},
        )

        return {
            "unread_count": 0,
        }

    @staticmethod
    def _is_inapp_enabled(user_id, notification_type):
        pref_field = PREF_FIELD_BY_TYPE.get(notification_type)
        if not pref_field:
            return True
        val = (
            UserSettingsModel.objects
            .filter(user_id=user_id)
            .values_list(pref_field, flat=True)
            .first()
        )
        return True if val is None else bool(val)

    @staticmethod
    def _disabled_recipient_ids(user_ids, notification_type):
        pref_field = PREF_FIELD_BY_TYPE.get(notification_type)
        if not pref_field or not user_ids:
            return set()
        return set(
            UserSettingsModel.objects
            .filter(user_id__in=user_ids, **{pref_field: False})
            .values_list("user_id", flat=True)
        )

    @staticmethod
    def _create_or_group_notification(
        *,
        actor,
        recipient,
        workspace,
        title,
        message,
        notification_type,
        target_type=None,
        target_id=None,
    ):
        if actor == recipient:
            return None
        if not NotificationService._is_inapp_enabled(recipient.id, notification_type):
            return None

        if target_type and target_id:
            cutoff = timezone.now() - GROUP_WINDOW
            existing = (
                Notification.objects
                .filter(
                    recipient=recipient,
                    notification_type=notification_type,
                    target_type=target_type,
                    target_id=target_id,
                    is_read=False,
                    created_at__gte=cutoff,
                )
                .order_by("-created_at")
                .first()
            )
            if existing is not None:
                existing.actor = actor
                existing.title = title
                existing.message = message
                existing.save(update_fields=["actor", "title", "message"])
                broadcast_notification_event(
                    recipient.id,
                    "notification.updated",
                    {"notification_id": str(existing.id), "grouped": True},
                )
                return existing

        notif = Notification.objects.create(
            actor=actor,
            recipient=recipient,
            workspace=workspace,
            title=title,
            message=message,
            notification_type=notification_type,
            target_type=target_type,
            target_id=target_id,
        )
        broadcast_notification_event(
            recipient.id,
            "notification.created",
            {"notification_id": str(notif.id)},
        )
        return notif



    @staticmethod
    def project_created(actor, workspace, project):

        recipients = list(
            workspace.members
            .exclude(user=actor)
            .select_related("user")
        )
        disabled_ids = NotificationService._disabled_recipient_ids(
            [m.user_id for m in recipients],
            NotificationType.PROJECT_ADDED,
        )

        notifications = []
        enabled_user_ids = []

        for member in recipients:
            if member.user_id in disabled_ids:
                continue
            enabled_user_ids.append(member.user_id)
            notifications.append(
                Notification(
                    actor=actor,
                    recipient=member.user,
                    workspace=workspace,
                    title="New Project Created",
                    message=f"{actor.username} created '{project.name}'.",
                    notification_type=NotificationType.PROJECT_ADDED,
                    target_type=NotificationTargetType.PROJECT,
                    target_id=project.id,
                )
            )

        if notifications:
            Notification.objects.bulk_create(notifications)
            for uid in enabled_user_ids:
                broadcast_notification_event(uid, "notification.created", {})


    @staticmethod
    def project_member_added(actor, recipient, project):
        return NotificationService._create_or_group_notification(
            actor=actor,
            recipient=recipient,
            workspace=project.workspace,
            title="Added to Project",
            message=f"{actor.username} added you to '{project.name}'.",
            notification_type=NotificationType.PROJECT_INVITATION,
            target_type=NotificationTargetType.PROJECT,
            target_id=project.id,
        )


    @staticmethod
    def task_assigned(actor, recipient, workspace, task):
        return NotificationService._create_or_group_notification(
            actor=actor,
            recipient=recipient,
            workspace=workspace,
            title="Task Assigned",
            message=f"{actor.username} assigned you '{task.title}'.",
            notification_type=NotificationType.TASK_ASSIGNED,
            target_type=NotificationTargetType.TASK,
            target_id=task.id,
        )

    @staticmethod
    def workspace_invitation_sent(actor, recipient, workspace, invitation):
        return NotificationService._create_or_group_notification(
            actor=actor,
            recipient=recipient,
            workspace=workspace,
            title="Workspace Invitation",
            message=f"{actor.username} invited you to join '{workspace.name}'.",
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_type=NotificationTargetType.INVITATION,
            target_id=invitation.id,
        )

    @staticmethod
    def workspace_invitation_accepted(actor, recipient, workspace, invitation):
        return NotificationService._create_or_group_notification(
            actor=actor,
            recipient=recipient,
            workspace=workspace,
            title="Invitation Accepted",
            message=f"{actor.username} accepted your invitation to join '{workspace.name}'.",
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_type=None,
            target_id=None,
        )

    @staticmethod
    def workspace_member_removed(actor, recipient, workspace):
        return NotificationService._create_or_group_notification(
            actor=actor,
            recipient=recipient,
            workspace=workspace,
            title="Removed from Workspace",
            message=f"{actor.username} removed you from '{workspace.name}'.",
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_type=None,
            target_id=None,
        )

    @staticmethod
    def workspace_member_role_changed(actor, recipient, workspace, role):
        return NotificationService._create_or_group_notification(
            actor=actor,
            recipient=recipient,
            workspace=workspace,
            title="Workspace Role Updated",
            message=f"{actor.username} updated your role to {role.lower()} in '{workspace.name}'.",
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_type=None,
            target_id=None,
        )

    @staticmethod
    def message_mentioned(actor, recipients, workspace, conversation, message):
        candidate_recipients = [r for r in recipients if r.id != actor.id]
        disabled_ids = NotificationService._disabled_recipient_ids(
            [r.id for r in candidate_recipients],
            NotificationType.MENTION,
        )
        enabled_recipients = [r for r in candidate_recipients if r.id not in disabled_ids]
        notifications = [
            Notification(
                actor=actor,
                recipient=recipient,
                workspace=workspace,
                title="You were mentioned",
                message=f"{actor.username} mentioned you in '{conversation.name}'.",
                notification_type=NotificationType.MENTION,
                target_type=NotificationTargetType.MESSAGE,
                target_id=message.id,
            )
            for recipient in enabled_recipients
        ]
        if notifications:
            Notification.objects.bulk_create(notifications)
            for recipient in enabled_recipients:
                broadcast_notification_event(recipient.id, "notification.created", {})