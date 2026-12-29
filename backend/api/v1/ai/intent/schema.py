"""Structured output schemas and validation for Phase 5 Intent Classification."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class QueryIntent(str, Enum):
    """Supported user query intents in Collabrix AI."""

    TASK_QUERY = "TASK_QUERY"
    PROJECT_STATUS = "PROJECT_STATUS"
    WORKSPACE_OVERVIEW = "WORKSPACE_OVERVIEW"
    ACTIVITY_SUMMARY = "ACTIVITY_SUMMARY"
    TEAM_WORKLOAD = "TEAM_WORKLOAD"
    GENERAL_QUESTION = "GENERAL_QUESTION"
    AMBIGUOUS = "AMBIGUOUS"
    UNSUPPORTED = "UNSUPPORTED"


INTENT_SOURCE_MAP: dict[QueryIntent, tuple[str, ...]] = {
    QueryIntent.TASK_QUERY: ("user", "workspace", "tasks", "comments"),
    QueryIntent.PROJECT_STATUS: ("user", "workspace", "projects", "tasks"),
    QueryIntent.WORKSPACE_OVERVIEW: ("user", "workspace", "members", "projects", "tasks"),
    QueryIntent.ACTIVITY_SUMMARY: ("user", "workspace", "activities", "conversations"),
    QueryIntent.TEAM_WORKLOAD: ("user", "workspace", "members", "tasks"),
    QueryIntent.GENERAL_QUESTION: ("user", "workspace", "projects", "tasks"),
    QueryIntent.AMBIGUOUS: (),
    QueryIntent.UNSUPPORTED: (),
}


@dataclass(frozen=True)
class ExtractedEntities:
    """Structured entities extracted from a user query."""

    project_names: list[str] = field(default_factory=list)
    task_ids: list[str] = field(default_factory=list)
    users: list[str] = field(default_factory=list)
    date_ranges: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class IntentClassificationResult:
    """Validated structured result returned by IntentClassifier."""

    intent: QueryIntent
    confidence: float
    entities: ExtractedEntities
    required_sources: list[str]
    needs_clarification: bool
    clarification_prompt: str | None
    raw_query: str


def _as_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    cleaned: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in cleaned:
            cleaned.append(text)
    return cleaned


def validate_classification_payload(
    payload: dict[str, Any],
    raw_query: str,
    *,
    extra_task_ids: list[str] | None = None,
    extra_users: list[str] | None = None,
) -> IntentClassificationResult:
    """Validate and normalize raw AI JSON output into IntentClassificationResult."""
    if not isinstance(payload, dict):
        raise ValueError("Classification payload must be a JSON object.")

    raw_intent = str(payload.get("intent", "")).strip().upper()
    try:
        intent = QueryIntent(raw_intent)
    except ValueError as exc:
        raise ValueError(f"Invalid intent value: '{raw_intent}'.") from exc

    raw_confidence = payload.get("confidence", 0.5)
    try:
        confidence = float(raw_confidence)
    except (TypeError, ValueError) as exc:
        raise ValueError("Confidence must be a numeric value.") from exc
    confidence = max(0.0, min(1.0, confidence))

    raw_entities = payload.get("entities") or {}
    if not isinstance(raw_entities, dict):
        raise ValueError("Entities must be an object.")

    task_ids = _as_str_list(raw_entities.get("task_ids"))
    for tid in extra_task_ids or []:
        if tid not in task_ids:
            task_ids.append(tid)

    users = _as_str_list(raw_entities.get("users"))
    for uname in extra_users or []:
        if uname not in users:
            users.append(uname)

    entities = ExtractedEntities(
        project_names=_as_str_list(raw_entities.get("project_names")),
        task_ids=task_ids,
        users=users,
        date_ranges=_as_str_list(raw_entities.get("date_ranges")),
    )

    needs_clarification = bool(
        payload.get("needs_clarification", intent == QueryIntent.AMBIGUOUS)
    )
    clarification_prompt = payload.get("clarification_prompt")
    if clarification_prompt is not None:
        clarification_prompt = str(clarification_prompt).strip() or None

    if intent == QueryIntent.AMBIGUOUS and not clarification_prompt:
        clarification_prompt = (
            "Could you clarify which project, task, or workspace update you mean?"
        )

    return IntentClassificationResult(
        intent=intent,
        confidence=confidence,
        entities=entities,
        required_sources=list(INTENT_SOURCE_MAP[intent]),
        needs_clarification=needs_clarification,
        clarification_prompt=clarification_prompt,
        raw_query=raw_query,
    )
