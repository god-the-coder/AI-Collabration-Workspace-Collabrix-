"""Context Retriever: reads existing Collabrix ORM models without duplication."""

from abc import ABC, abstractmethod
from typing import Any

from .engine import ContextScope


class BaseContextRetriever(ABC):
    """Fetches candidate records from existing Django domain models."""

    @abstractmethod
    def retrieve(self, scope: ContextScope, query: str) -> dict[str, list[Any]]:
        """Query User, Workspace, Members, Projects, Tasks, Comments, Activities, and Chat."""
