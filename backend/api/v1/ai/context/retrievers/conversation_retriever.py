"""Modular retriever for Chat Conversation message context."""

from typing import Any

from ..engine import ContextScope
from ..sources import ChatMessageDataSource


class ConversationRetriever:
    """Retrieves non-deleted chat messages from authorized conversations."""

    @staticmethod
    def retrieve(
        scope: ContextScope,
        query: str = "",
        *,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        return ChatMessageDataSource.list_messages(
            scope.user_id,
            scope.workspace_id,
            conversation_id=scope.conversation_id,
            limit=limit,
        )
