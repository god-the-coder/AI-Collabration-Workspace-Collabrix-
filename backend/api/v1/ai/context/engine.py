"""AI Context Engine: coordinates retrieval, permission filtering, and building."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class ContextScope:
    """Target scope for assembling AI context."""

    user_id: UUID
    workspace_id: UUID
    project_id: UUID | None = None
    task_id: UUID | None = None
    conversation_id: UUID | None = None


class BaseContextEngine(ABC):
    """Coordinates Retriever -> Permission Filter -> Context Builder."""

    @abstractmethod
    def build_context(self, scope: ContextScope, query: str) -> dict[str, Any]:
        """Return sanitized, prompt-ready context for the requested scope."""


class SecureContextRetrievalService:
    """Secure retrieval workflow applying PermissionFilter immediately after retrieval."""

    def __init__(self, retriever=None, permission_filter=None):
        from api.v1.ai.context.permission_filter import PermissionFilter
        from api.v1.ai.context.retriever import ContextRetriever

        self.retriever = retriever or ContextRetriever()
        self.permission_filter = permission_filter or PermissionFilter()

    def retrieve_authorized(
        self, scope: ContextScope, query: str
    ) -> dict[str, list[Any]]:
        candidates = self.retriever.retrieve(scope, query)
        return self.permission_filter.filter_candidates(
            user_id=scope.user_id,
            workspace_id=scope.workspace_id,
            candidates=candidates,
        )


class ContextEngine(BaseContextEngine):
    """Full context pipeline: Retrieve -> PermissionFilter -> ContextBuilder."""

    def __init__(self, retrieval_service=None, builder=None):
        from api.v1.ai.context.builder import ContextBuilder

        self.retrieval_service = retrieval_service or SecureContextRetrievalService()
        self.builder = builder or ContextBuilder()

    def build_context(self, scope: ContextScope, query: str) -> dict[str, Any]:
        authorized = self.retrieval_service.retrieve_authorized(scope, query)
        return self.builder.build(authorized)
