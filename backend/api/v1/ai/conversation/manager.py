"""Conversation Manager: manages AI sessions and turns using existing communications models."""

from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.communications.models import (
    AIMessage,
    AIMessageRole,
    Conversation,
    ConversationParticipant,
    ConversationType,
)
from apps.workspaces.models import Workspace, WorkspaceMember


class BaseConversationManager(ABC):
    """Persists and retrieves AI conversation history without duplicating models."""

    @abstractmethod
    def get_or_create_session(
        self,
        user_id: UUID,
        workspace_id: UUID,
        conversation_id: UUID | None = None,
        title: str | None = None,
    ) -> Any:
        """Resolve an authorized AI conversation session."""

    @abstractmethod
    def get_history(self, conversation_id: UUID, user_id: UUID, limit: int | None = None) -> list[dict[str, str]]:
        """Return recent turns for the requester-owned AI conversation."""

    @abstractmethod
    def append_turn(
        self,
        conversation_id: UUID,
        user_id: UUID,
        user_prompt: str,
        assistant_reply: str,
    ) -> tuple[Any, Any]:
        """Persist the user and assistant messages atomically."""


class ConversationManager(BaseConversationManager):
    """PostgreSQL-backed AI conversation & bounded memory manager."""

    def __init__(self, max_history_messages: int = 12, max_history_tokens: int = 1200):
        self.max_history_messages = max(2, int(max_history_messages))
        self.max_history_tokens = max(100, int(max_history_tokens))
        self.max_history_chars = self.max_history_tokens * 4

    def get_or_create_session(
        self,
        user_id: UUID,
        workspace_id: UUID,
        conversation_id: UUID | None = None,
        title: str | None = None,
    ) -> Conversation:
        if not Workspace.objects.filter(id=workspace_id).exists():
            raise NotFound("Workspace not found.")
        if not WorkspaceMember.objects.filter(workspace_id=workspace_id, user_id=user_id).exists():
            raise PermissionDenied("You are not a member of this workspace.")

        if conversation_id is not None:
            conversation = (
                Conversation.objects
                .filter(id=conversation_id, conversation_type=ConversationType.AI)
                .first()
            )
            if conversation is None:
                raise NotFound("AI conversation not found.")
            if str(conversation.workspace_id) != str(workspace_id):
                raise PermissionDenied("Conversation does not belong to this workspace.")
            is_owner = ConversationParticipant.objects.filter(
                conversation=conversation, user_id=user_id
            ).exists()
            if not is_owner:
                raise PermissionDenied("You do not have access to this AI conversation.")
            return conversation

        cleaned_title = (title or "").strip()[:32] or "New AI Chat"
        with transaction.atomic():
            conversation = Conversation.objects.create(
                workspace_id=workspace_id,
                conversation_type=ConversationType.AI,
                name=cleaned_title,
            )
            ConversationParticipant.objects.create(
                conversation=conversation,
                user_id=user_id,
            )
        return conversation

    def list_conversations(
        self,
        user_id: UUID,
        workspace_id: UUID | None = None,
    ) -> list[Conversation]:
        member_ws_ids = WorkspaceMember.objects.filter(user_id=user_id).values_list(
            "workspace_id", flat=True
        )
        qs = (
            Conversation.objects
            .filter(
                conversation_type=ConversationType.AI,
                conversation_participants__user_id=user_id,
                workspace_id__in=member_ws_ids,
            )
            .distinct()
            .order_by("-updated_at")
        )
        if workspace_id is not None:
            qs = qs.filter(workspace_id=workspace_id)
        return list(qs)

    def get_conversation(self, conversation_id: UUID, user_id: UUID) -> Conversation:
        conversation = (
            Conversation.objects
            .filter(id=conversation_id, conversation_type=ConversationType.AI)
            .first()
        )
        if conversation is None:
            raise NotFound("AI conversation not found.")

        is_ws_member = WorkspaceMember.objects.filter(
            workspace_id=conversation.workspace_id, user_id=user_id
        ).exists()
        is_owner = ConversationParticipant.objects.filter(
            conversation=conversation, user_id=user_id
        ).exists()
        if not (is_ws_member and is_owner):
            raise PermissionDenied("You do not have access to this AI conversation.")
        return conversation

    def list_messages(self, conversation_id: UUID, user_id: UUID) -> list[AIMessage]:
        conversation = self.get_conversation(conversation_id, user_id)
        return list(
            AIMessage.objects.filter(conversation=conversation).order_by("created_at")
        )

    def delete_conversation(self, conversation_id: UUID, user_id: UUID) -> None:
        conversation = self.get_conversation(conversation_id, user_id)
        conversation.delete()

    def get_history(
        self,
        conversation_id: UUID,
        user_id: UUID,
        limit: int | None = None,
    ) -> list[dict[str, str]]:
        conversation = self.get_conversation(conversation_id, user_id)
        cap = max(1, limit) if limit is not None else self.max_history_messages

        recent = list(
            AIMessage.objects
            .filter(conversation=conversation)
            .order_by("-created_at")[:cap]
        )
        recent.reverse()

        history = [
            {
                "role": "user" if msg.role == AIMessageRole.USER else "assistant",
                "content": msg.content,
            }
            for msg in recent
            if msg.content
        ]
        return self._trim_to_budget(history)

    def append_turn(
        self,
        conversation_id: UUID,
        user_id: UUID,
        user_prompt: str,
        assistant_reply: str,
    ) -> tuple[AIMessage, AIMessage]:
        conversation = self.get_conversation(conversation_id, user_id)
        with transaction.atomic():
            user_msg = AIMessage.objects.create(
                conversation=conversation,
                role=AIMessageRole.USER,
                sender_id=user_id,
                content=user_prompt,
            )
            assistant_msg = AIMessage.objects.create(
                conversation=conversation,
                role=AIMessageRole.ASSISTANT,
                sender=None,
                content=assistant_reply,
            )
            update_fields = ["updated_at"]
            conversation.updated_at = timezone.now()
            if conversation.name in ("", "New AI Chat") and user_prompt.strip():
                conversation.name = user_prompt.strip()[:32]
                update_fields.append("name")
            conversation.save(update_fields=update_fields)
        return user_msg, assistant_msg

    def _trim_to_budget(self, history: list[dict[str, str]]) -> list[dict[str, str]]:
        trimmed = list(history)
        while trimmed and sum(len(item["content"]) for item in trimmed) > self.max_history_chars:
            trimmed.pop(0)
        return trimmed
