"""Data-access service for User context (excludes credentials and tokens)."""

from typing import Any
from uuid import UUID

from apps.accounts.models import UserModel


class UserDataSource:
    """Reads minimal, non-sensitive user fields for AI context."""

    @staticmethod
    def get_user_context(user_id: UUID) -> dict[str, Any] | None:
        user = (
            UserModel.objects
            .filter(id=user_id, is_active=True)
            .only("id", "username", "first_name", "last_name")
            .first()
        )
        if user is None:
            return None

        full_name = " ".join(
            part for part in (user.first_name, user.last_name) if part
        ).strip()
        return {
            "id": str(user.id),
            "username": user.username,
            "name": full_name or user.username,
        }
