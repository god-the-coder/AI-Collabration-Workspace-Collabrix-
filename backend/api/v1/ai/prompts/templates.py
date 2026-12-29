"""Reusable, versioned prompt templates for Collabrix AI."""

from dataclasses import dataclass

from api.v1.ai.intent.schema import QueryIntent


@dataclass(frozen=True)
class PromptTemplate:
    """Versioned system + user prompt template."""

    intent: str
    version: str
    system_instruction: str
    user_template: str


_BASE_SYSTEM_RULES = (
    "You are Collabrix AI, a grounded workspace assistant.\n"
    "Use ONLY the provided 'facts' and 'derived_insights' from the authorized workspace context.\n"
    "Distinguish verified database facts from derived counts/insights, and state clearly when data is missing.\n"
    "Never invent tasks, users, dates, or project statuses."
)

BUILTIN_TEMPLATES: tuple[PromptTemplate, ...] = (
    PromptTemplate(
        intent=QueryIntent.TASK_QUERY.value,
        version="v1",
        system_instruction=(
            f"{_BASE_SYSTEM_RULES}\n"
            "Focus on task status, priority, due dates, assignees, and relevant task comments."
        ),
        user_template="User Question:\n{query}\n\nAuthorized Context (JSON):\n{context_json}",
    ),
    PromptTemplate(
        intent=QueryIntent.PROJECT_STATUS.value,
        version="v1",
        system_instruction=(
            f"{_BASE_SYSTEM_RULES}\n"
            "Summarize project health, status, deadlines, and task progress."
        ),
        user_template="Project Question:\n{query}\n\nAuthorized Context (JSON):\n{context_json}",
    ),
    PromptTemplate(
        intent=QueryIntent.WORKSPACE_OVERVIEW.value,
        version="v1",
        system_instruction=(
            f"{_BASE_SYSTEM_RULES}\n"
            "Provide a concise workspace-level overview across projects, tasks, and team members."
        ),
        user_template="Workspace Overview Request:\n{query}\n\nAuthorized Context (JSON):\n{context_json}",
    ),
    PromptTemplate(
        intent=QueryIntent.ACTIVITY_SUMMARY.value,
        version="v1",
        system_instruction=(
            f"{_BASE_SYSTEM_RULES}\n"
            "Summarize recent activity events and authorized chat discussions chronologically."
        ),
        user_template="Summary Request:\n{query}\n\nAuthorized Context (JSON):\n{context_json}",
    ),
    PromptTemplate(
        intent=QueryIntent.TEAM_WORKLOAD.value,
        version="v1",
        system_instruction=(
            f"{_BASE_SYSTEM_RULES}\n"
            "Highlight task distribution across workspace members and flag overdue work."
        ),
        user_template="Team Workload Request:\n{query}\n\nAuthorized Context (JSON):\n{context_json}",
    ),
    PromptTemplate(
        intent=QueryIntent.GENERAL_QUESTION.value,
        version="v1",
        system_instruction=_BASE_SYSTEM_RULES,
        user_template="Question:\n{query}\n\nAuthorized Context (JSON):\n{context_json}",
    ),
    PromptTemplate(
        intent=QueryIntent.GENERAL_QUESTION.value,
        version="v2",
        system_instruction=(
            f"{_BASE_SYSTEM_RULES}\n"
            "Format your response with clear bullet points and cite exact task/project names."
        ),
        user_template="Question:\n{query}\n\nContext Metadata & Facts (JSON):\n{context_json}",
    ),
)
