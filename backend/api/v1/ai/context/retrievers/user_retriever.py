"""Modular retriever for requester User context."""

from typing import Any

from ..engine import ContextScope
from ..sources import UserDataSource


class UserRetriever:
    """Retrieves normalized user context for the requesting user."""

    @staticmethod
    def retrieve(scope: ContextScope, query: str = "") -> list[dict[str, Any]]:
        user = UserDataSource.get_user_context(scope.user_id)
        return [user] if user else []
