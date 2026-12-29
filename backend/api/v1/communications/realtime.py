import json
import logging
import uuid

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.renderers import JSONRenderer

from apps.communications.models import ConversationParticipant, ConversationType
from apps.projects.models import ProjectMember
from apps.workspaces.models import WorkspaceMember

logger = logging.getLogger(__name__)


def user_group_name(user_id):
    return f"chat_user_{user_id}"


def _authorized_recipient_ids(conversation):
    participant_ids = set(
        ConversationParticipant.objects
        .filter(conversation=conversation)
        .values_list("user_id", flat=True)
    )
    if not participant_ids:
        return []

    workspace_member_ids = set(
        WorkspaceMember.objects
        .filter(workspace=conversation.workspace, user_id__in=participant_ids)
        .values_list("user_id", flat=True)
    )
    allowed_ids = participant_ids & workspace_member_ids

    if conversation.conversation_type == ConversationType.PROJECT:
        project_member_ids = set(
            ProjectMember.objects
            .filter(project=conversation.project, user_id__in=allowed_ids)
            .values_list("user_id", flat=True)
        )
        allowed_ids &= project_member_ids

    return allowed_ids


def broadcast_message_event(event_type, message):
    """
    Broadcast a normalized chat event (`message.created`, `message.updated`,
    or `message.deleted`) to every currently authorized participant's user group.

    Errors are logged rather than raised so REST mutations never fail solely
    because the real-time layer (e.g. Redis) is temporarily unreachable.
    """
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    from .serializers import MessageSerializer

    conversation = message.conversation
    recipient_ids = _authorized_recipient_ids(conversation)
    if not recipient_ids:
        return

    serialized_message = json.loads(
        JSONRenderer().render(MessageSerializer(message).data)
    )
    payload = {
        "type": event_type,
        "event_id": str(uuid.uuid4()),
        "timestamp": timezone.now().isoformat(),
        "conversation_id": str(conversation.id),
        "message": serialized_message,
    }

    for user_id in recipient_ids:
        try:
            async_to_sync(channel_layer.group_send)(
                user_group_name(user_id),
                {"type": "chat.event", "payload": payload},
            )
        except Exception:
            logger.warning(
                "Failed to broadcast %s for message %s to user %s",
                event_type,
                message.id,
                user_id,
                exc_info=True,
            )


def get_peer_user_ids(user_id):
    """Return currently authorized users sharing a conversation with `user_id`."""
    shared_conversations = (
        ConversationParticipant.objects
        .filter(
            user_id=user_id,
            conversation__workspace__members__user_id=user_id,
        )
        .filter(
            ~Q(conversation__conversation_type=ConversationType.PROJECT)
            | Q(conversation__project__members__user_id=user_id)
        )
        .values("conversation_id")
    )
    return set(
        ConversationParticipant.objects
        .filter(
            conversation_id__in=shared_conversations,
            conversation__workspace__members__user_id=F("user_id"),
        )
        .filter(
            ~Q(conversation__conversation_type=ConversationType.PROJECT)
            | Q(conversation__project__members__user_id=F("user_id"))
        )
        .exclude(user_id=user_id)
        .values_list("user_id", flat=True)
        .distinct()
    )


def broadcast_typing_event(conversation, actor, is_typing):
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    recipient_ids = [
        uid for uid in _authorized_recipient_ids(conversation) if uid != actor.id
    ]
    if not recipient_ids:
        return

    payload = {
        "type": "typing.updated",
        "conversation_id": str(conversation.id),
        "user": {"id": str(actor.id), "username": actor.username},
        "is_typing": bool(is_typing),
    }
    for user_id in recipient_ids:
        try:
            async_to_sync(channel_layer.group_send)(
                user_group_name(user_id),
                {"type": "chat.event", "payload": payload},
            )
        except Exception:
            logger.warning("Failed to broadcast typing event", exc_info=True)


def broadcast_presence_event(user_id, peer_ids, is_online):
    channel_layer = get_channel_layer()
    if channel_layer is None or not peer_ids:
        return

    payload = {
        "type": "presence.updated",
        "user_id": str(user_id),
        "is_online": bool(is_online),
    }
    for peer_id in peer_ids:
        try:
            async_to_sync(channel_layer.group_send)(
                user_group_name(peer_id),
                {"type": "chat.event", "payload": payload},
            )
        except Exception:
            logger.warning("Failed to broadcast presence event", exc_info=True)


def broadcast_workspace_event(event_type, workspace_id, data=None, project_id=None):
    """
    Broadcast a normalized workspace/project/task/comment event to all
    authorized workspace members over their user-scoped channel group.
    Never raises if Redis or the channel layer is unavailable.
    """
    channel_layer = get_channel_layer()
    if channel_layer is None or not workspace_id:
        return

    member_ids = list(
        WorkspaceMember.objects
        .filter(workspace_id=workspace_id)
        .values_list("user_id", flat=True)
    )
    if not member_ids:
        return

    payload = {
        "type": event_type,
        "event_id": str(uuid.uuid4()),
        "timestamp": timezone.now().isoformat(),
        "workspace_id": str(workspace_id),
        "project_id": str(project_id) if project_id else None,
        "data": data or {},
    }

    for user_id in member_ids:
        try:
            async_to_sync(channel_layer.group_send)(
                user_group_name(user_id),
                {"type": "workspace.event", "payload": payload},
            )
        except Exception:
            logger.warning(
                "Failed to broadcast %s for workspace %s to user %s",
                event_type,
                workspace_id,
                user_id,
                exc_info=True,
            )


def broadcast_notification_event(user_id, event_type, data=None):
    """
    Broadcast a real-time notification event (`notification.created`,
    `notification.updated`, or `notification.cleared`) to all active WebSocket
    sessions of `user_id`. Never raises if Redis is unavailable.
    """
    channel_layer = get_channel_layer()
    if channel_layer is None or not user_id:
        return

    payload = {
        "type": event_type,
        "event_id": str(uuid.uuid4()),
        "timestamp": timezone.now().isoformat(),
        "data": data or {},
    }

    try:
        async_to_sync(channel_layer.group_send)(
            user_group_name(user_id),
            {"type": "workspace.event", "payload": payload},
        )
    except Exception:
        logger.warning(
            "Failed to broadcast %s to user %s",
            event_type,
            user_id,
            exc_info=True,
        )
