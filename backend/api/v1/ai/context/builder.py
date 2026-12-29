"""Context Builder: normalizes authorized records into structured prompt context."""

from abc import ABC, abstractmethod
from typing import Any


class BaseContextBuilder(ABC):
    """Formats filtered domain data into bounded, provider-agnostic context payloads."""

    @abstractmethod
    def build(self, authorized_data: dict[str, list[Any]]) -> dict[str, Any]:
        """Transform authorized records into a compact, structured context dictionary."""
