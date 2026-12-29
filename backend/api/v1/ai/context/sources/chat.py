"""Data-access service for Chat Messages context (excludes deleted messages)."""

from typing import Any
from uuid import UUID

from apps.communications.models import ConversationParticipant, Message
from apps.workspaces.models import WorkspaceMember


class ChatMessageDataSource:
    """Reads non-deleted chat messages from conversations the user participates in."""

    @staticmethod
    def list_messages(
        user_id: UUID,
        workspace_id: UUID,
        *,
        conversation_id: UUID | None = None,
        limit: int = 40,
    ) -> list[dict[str, Any]]:
        is_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user_id=user_id,
        ).exists()
        if not is_member:
            return []

        participant_convo_ids = ConversationParticipant.objects.filter(
            user_id=user_id,
            conversation__workspace_id=workspace_id,
        ).values_list("conversation_id", flat=True)

        qs = (
            Message.objects
            .select_related("sender", "conversation")
            .filter(
                conversation_id__in=participant_convo_ids,
                is_deleted=False,
            )
            .only(
                "id",
                "content",
                "created_at",
                "is_pinned",
                "sender__username",
                "conversation__id",
                "conversation__name",
                "conversation__conversation_type",
            )
        )
        if conversation_id is not None:
            qs = qs.filter(conversation_id=conversation_id)

        newest_first = list(qs.order_by("-created_at")[: max(1, limit)])
        newest_first.reverse()
        return [
            {
                "id": str(m.id),
                "conversation_id": str(m.conversation.id),
                "conversation_name": m.conversation.name or m.conversation.conversation_type,
                "conversation_type": m.conversation.conversation_type,
                "sender_username": m.sender.username if m.sender else None,
                "content": m.content,
                "is_pinned": m.is_pinned,
                "created_at": m.created_at.isoformat(),
            }
            for m in newest_first
        ]
