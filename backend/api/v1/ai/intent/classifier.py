"""Intent Classification service powered by the provider-independent AIService."""

import json
import logging
import re
from typing import Any

from api.v1.ai.exceptions import AIError
from api.v1.ai.services.ai_service import AIService
from .schema import (
    INTENT_SOURCE_MAP,
    ExtractedEntities,
    IntentClassificationResult,
    QueryIntent,
    validate_classification_payload,
)

logger = logging.getLogger(__name__)

_UUID_PATTERN = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_MENTION_PATTERN = re.compile(r"@([A-Za-z0-9_.-]+)")

_CLASSIFIER_SYSTEM_PROMPT = """You are an intent classifier for Collabrix, a team collaboration workspace.
Classify the user's query into EXACTLY ONE intent and extract entities.
Respond ONLY with valid JSON matching this schema (no markdown, no extra text):
{
  "intent": "TASK_QUERY | PROJECT_STATUS | WORKSPACE_OVERVIEW | ACTIVITY_SUMMARY | TEAM_WORKLOAD | GENERAL_QUESTION | AMBIGUOUS | UNSUPPORTED",
  "confidence": 0.0,
  "entities": {
    "project_names": [],
    "task_ids": [],
    "users": [],
    "date_ranges": []
  },
  "needs_clarification": false,
  "clarification_prompt": null
}
Rules:
- TASK_QUERY: questions about tasks, deadlines, blockers, assignees, or task comments.
- PROJECT_STATUS: questions about a project's progress, milestones, or health.
- WORKSPACE_OVERVIEW: broad workspace status, summary, or health.
- ACTIVITY_SUMMARY: recent workspace/project activity, audit logs, or chat summaries.
- TEAM_WORKLOAD: member assignments, capacity, or who is working on what.
- GENERAL_QUESTION: general workspace questions not tied to a single narrow bucket.
- AMBIGUOUS: unclear, underspecified, or gibberish queries; set needs_clarification=true.
- UNSUPPORTED: requests unrelated to Collabrix or impossible actions (e.g. weather, external browsing); set needs_clarification=false.
"""


class IntentClassifier:
    """Classifies user queries into structured intents and extracted entities."""

    def __init__(self, ai_service: AIService | None = None):
        self.ai_service = ai_service or AIService()

    def classify(self, query: str) -> IntentClassificationResult:
        raw_query = (query or "").strip()
        extra_task_ids = _UUID_PATTERN.findall(raw_query)
        extra_users = _MENTION_PATTERN.findall(raw_query)

        if len(raw_query) < 2:
            return IntentClassificationResult(
                intent=QueryIntent.AMBIGUOUS,
                confidence=1.0,
                entities=ExtractedEntities(
                    task_ids=extra_task_ids,
                    users=extra_users,
                ),
                required_sources=list(INTENT_SOURCE_MAP[QueryIntent.AMBIGUOUS]),
                needs_clarification=True,
                clarification_prompt="Please enter a question or request about your workspace.",
                raw_query=raw_query,
            )

        try:
            response = self.ai_service.generate_response(
                prompt=raw_query,
                system_prompt=_CLASSIFIER_SYSTEM_PROMPT,
                temperature=0.0,
                max_tokens=300,
            )
            payload = self._parse_json_object(response.content)
            return validate_classification_payload(
                payload,
                raw_query,
                extra_task_ids=extra_task_ids,
                extra_users=extra_users,
            )
        except (AIError, ValueError) as exc:
            logger.warning("Intent classification fallback triggered: %s", exc)
            return IntentClassificationResult(
                intent=QueryIntent.AMBIGUOUS,
                confidence=0.0,
                entities=ExtractedEntities(
                    task_ids=extra_task_ids,
                    users=extra_users,
                ),
                required_sources=list(INTENT_SOURCE_MAP[QueryIntent.AMBIGUOUS]),
                needs_clarification=True,
                clarification_prompt=(
                    "I couldn't clearly understand that request. Could you rephrase it?"
                ),
                raw_query=raw_query,
            )

    @staticmethod
    def _parse_json_object(raw_text: str) -> dict[str, Any]:
        cleaned = (raw_text or "").strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            parsed = json.loads(cleaned)
        except ValueError as exc:
            raise ValueError("AI classifier returned invalid JSON.") from exc
        if not isinstance(parsed, dict):
            raise ValueError("AI classifier JSON must be an object.")
        return parsed
