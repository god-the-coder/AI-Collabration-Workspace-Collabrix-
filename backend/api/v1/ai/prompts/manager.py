"""Prompt Management Service: template lookup, version control, and rendering."""

import json
from typing import Any

from api.v1.ai.intent.schema import QueryIntent
from .templates import BUILTIN_TEMPLATES, PromptTemplate


class PromptManager:
    """Manages versioned prompt templates decoupled from AI provider SDKs."""

    DEFAULT_VERSION = "v1"

    def __init__(self, templates: tuple[PromptTemplate, ...] = BUILTIN_TEMPLATES):
        self._registry: dict[tuple[str, str], PromptTemplate] = {}
        for tpl in templates:
            self.register(tpl)

    def register(self, template: PromptTemplate) -> None:
        self._registry[(template.intent, template.version)] = template

    def list_versions(self, intent: QueryIntent | str) -> list[str]:
        intent_key = intent.value if isinstance(intent, QueryIntent) else str(intent)
        return sorted(
            ver for (reg_intent, ver) in self._registry if reg_intent == intent_key
        )

    def get_template(
        self,
        intent: QueryIntent | str,
        version: str | None = None,
    ) -> PromptTemplate:
        intent_key = intent.value if isinstance(intent, QueryIntent) else str(intent)
        target_version = version or self.DEFAULT_VERSION

        if (intent_key, target_version) in self._registry:
            return self._registry[(intent_key, target_version)]

        fallback_key = (QueryIntent.GENERAL_QUESTION.value, target_version)
        if fallback_key in self._registry:
            return self._registry[fallback_key]

        raise ValueError(
            f"Prompt template not found for intent='{intent_key}', version='{target_version}'."
        )

    def render(
        self,
        intent: QueryIntent | str,
        query: str,
        context: dict[str, Any],
        *,
        version: str | None = None,
    ) -> dict[str, str]:
        template = self.get_template(intent, version=version)
        context_json = json.dumps(context or {}, indent=2, default=str)
        user_prompt = template.user_template.format(
            query=(query or "").strip(),
            context_json=context_json,
        )
        return {
            "intent": template.intent,
            "version": template.version,
            "system_prompt": template.system_instruction,
            "user_prompt": user_prompt,
        }
