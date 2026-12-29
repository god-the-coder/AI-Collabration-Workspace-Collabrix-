"""Context Builder: normalizes, separates facts/insights, and bounds token size."""

import json
from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from typing import Any


class BaseContextBuilder(ABC):
    """Formats filtered domain data into bounded, provider-agnostic context payloads."""

    @abstractmethod
    def build(self, authorized_data: dict[str, list[Any]]) -> dict[str, Any]:
        """Transform authorized records into a compact, structured context dictionary."""


class ContextBuilder(BaseContextBuilder):
    """Normalizes authorized records, separates facts from insights, and enforces token limits."""

    def __init__(self, max_tokens: int = 2000, max_text_len: int = 280):
        self.max_tokens = max(100, int(max_tokens))
        self.max_chars = self.max_tokens * 4
        self.max_text_len = max(50, int(max_text_len))

    def build(self, authorized_data: dict[str, list[Any]]) -> dict[str, Any]:
        data = authorized_data or {}

        requester_list = self._clean_list(data.get("user", []), id_key="id")
        workspace_list = self._clean_list(data.get("workspace", []), id_key="id")
        members = self._clean_list(data.get("members", []), id_key="user_id")
        projects = self._clean_list(data.get("projects", []), id_key="id")
        tasks = self._clean_list(data.get("tasks", []), id_key="id")
        comments = self._clean_list(data.get("comments", []), id_key="id")
        activities = self._clean_list(data.get("activities", []), id_key="id")
        conversations = self._clean_list(data.get("conversations", []), id_key="id")

        facts: dict[str, Any] = {
            "requester": requester_list[0] if requester_list else None,
            "workspace": workspace_list[0] if workspace_list else None,
            "members": members,
            "projects": projects,
            "tasks": tasks,
            "comments": comments,
            "activities": activities,
            "conversations": conversations,
        }

        derived_insights = self._compute_insights(facts)
        truncated = self._enforce_budget(facts, derived_insights)

        missing_sections = [
            key
            for key in ("requester", "workspace", "projects", "tasks")
            if not facts.get(key)
        ]
        item_counts = {
            "members": len(facts["members"]),
            "projects": len(facts["projects"]),
            "tasks": len(facts["tasks"]),
            "comments": len(facts["comments"]),
            "activities": len(facts["activities"]),
            "conversations": len(facts["conversations"]),
        }

        payload = {
            "facts": facts,
            "derived_insights": derived_insights,
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "max_tokens": self.max_tokens,
                "estimated_tokens": self._estimate_tokens(
                    {"facts": facts, "derived_insights": derived_insights}
                ),
                "truncated": truncated,
                "item_counts": item_counts,
                "missing_sections": missing_sections,
            },
        }
        return payload

    def _clean_list(self, items: list[Any], *, id_key: str) -> list[dict[str, Any]]:
        seen: set[str] = set()
        cleaned: list[dict[str, Any]] = []
        for raw in items or []:
            if not isinstance(raw, dict):
                continue
            item_id = raw.get(id_key)
            if item_id is not None:
                key = str(item_id)
                if key in seen:
                    continue
                seen.add(key)

            compact: dict[str, Any] = {}
            for k, v in raw.items():
                if v is None or v == "":
                    continue
                if isinstance(v, str) and len(v) > self.max_text_len:
                    compact[k] = v[: self.max_text_len - 3].rstrip() + "..."
                else:
                    compact[k] = v
            if compact:
                cleaned.append(compact)
        return cleaned

    @staticmethod
    def _compute_insights(facts: dict[str, Any]) -> dict[str, Any]:
        tasks = facts.get("tasks", [])
        projects = facts.get("projects", [])
        today_iso = date.today().isoformat()

        status_breakdown: dict[str, int] = {}
        overdue_count = 0
        completed_count = 0

        for task in tasks:
            status = str(task.get("status") or "UNKNOWN")
            status_breakdown[status] = status_breakdown.get(status, 0) + 1
            if status == "COMPLETED":
                completed_count += 1
            due = task.get("due_date")
            if due and status not in ("COMPLETED", "CANCELLED") and str(due) < today_iso:
                overdue_count += 1

        active_projects = sum(
            1 for p in projects if str(p.get("status") or "") == "ACTIVE"
        )

        return {
            "total_projects": len(projects),
            "active_projects": active_projects,
            "total_tasks": len(tasks),
            "completed_tasks": completed_count,
            "overdue_tasks": overdue_count,
            "task_status_breakdown": status_breakdown,
            "recent_activity_count": len(facts.get("activities", [])),
            "conversation_message_count": len(facts.get("conversations", [])),
        }

    def _enforce_budget(
        self,
        facts: dict[str, Any],
        derived_insights: dict[str, Any],
    ) -> bool:
        truncated = False
        trim_order = (
            "conversations",
            "activities",
            "comments",
            "tasks",
            "projects",
            "members",
        )
        while self._serialized_len({"facts": facts, "derived_insights": derived_insights}) > self.max_chars:
            trimmed_any = False
            for section in trim_order:
                bucket = facts.get(section)
                if isinstance(bucket, list) and bucket:
                    bucket.pop()
                    truncated = True
                    trimmed_any = True
                    break
            if not trimmed_any:
                break
        return truncated

    @staticmethod
    def _serialized_len(obj: Any) -> int:
        return len(json.dumps(obj, separators=(",", ":"), default=str))

    def _estimate_tokens(self, obj: Any) -> int:
        return max(1, (self._serialized_len(obj) + 3) // 4)
