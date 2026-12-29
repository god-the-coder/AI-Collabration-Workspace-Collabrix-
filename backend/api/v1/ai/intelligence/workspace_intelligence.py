"""Workspace Intelligence Service: summaries, workload, risks, and recommendations."""

from datetime import date
from typing import Any
from uuid import UUID

from rest_framework.exceptions import NotFound, PermissionDenied

from api.v1.ai.cache import get_cached_intelligence, set_cached_intelligence
from api.v1.ai.context.sources import (
    ActivityDataSource,
    ProjectDataSource,
    TaskDataSource,
    WorkspaceDataSource,
    WorkspaceMemberDataSource,
)
from api.v1.ai.exceptions import AIError
from api.v1.ai.services.ai_service import AIService
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceSetting


class WorkspaceIntelligenceService:
    """Produces fact-grounded workspace/project summaries, risk analysis, and recommendations."""

    def __init__(self, ai_service: AIService | None = None):
        self.ai_service = ai_service or AIService()

    def generate_summary(
        self,
        *,
        user_id: UUID,
        workspace_id: UUID,
        project_id: UUID | None = None,
        include_ai_narrative: bool = True,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        # Always enforce authorization before reading or writing cache.
        self._authorize(user_id, workspace_id)

        if use_cache:
            cached = get_cached_intelligence(user_id, workspace_id, project_id)
            if cached is not None:
                return cached

        workspace = WorkspaceDataSource.get_workspace_context(user_id, workspace_id)
        members = WorkspaceMemberDataSource.list_members(user_id, workspace_id, limit=50)
        projects = ProjectDataSource.list_projects(
            user_id, workspace_id, project_id=project_id, limit=25
        )
        if project_id is not None and not projects:
            raise NotFound("Project not found in this workspace.")

        tasks = TaskDataSource.list_tasks(
            user_id, workspace_id, project_id=project_id, limit=100
        )
        activities = ActivityDataSource.list_activities(
            user_id, workspace_id, project_id=project_id, limit=20
        )

        today_iso = date.today().isoformat()
        overdue_tasks = [
            t
            for t in tasks
            if t.get("due_date")
            and t.get("status") not in ("COMPLETED", "CANCELLED")
            and str(t["due_date"]) < today_iso
        ]
        at_risk_projects = [p for p in projects if p.get("status") == "AT_RISK"]
        critical_open_tasks = [
            t
            for t in tasks
            if t.get("priority") in ("CRITICAL", "HIGH")
            and t.get("status") not in ("COMPLETED", "CANCELLED")
        ]
        unassigned_open_tasks = [
            t
            for t in tasks
            if not t.get("assignee_username")
            and t.get("status") not in ("COMPLETED", "CANCELLED")
        ]

        workload: dict[str, int] = {m["username"]: 0 for m in members}
        for t in tasks:
            if t.get("status") in ("COMPLETED", "CANCELLED"):
                continue
            assignee = t.get("assignee_username")
            if assignee:
                workload[assignee] = workload.get(assignee, 0) + 1

        facts = {
            "workspace": workspace,
            "scope": "project" if project_id else "workspace",
            "projects_count": len(projects),
            "tasks_count": len(tasks),
            "members_count": len(members),
            "recent_activities_count": len(activities),
            "overdue_tasks": [
                {"id": t["id"], "title": t["title"], "due_date": t["due_date"]}
                for t in overdue_tasks[:10]
            ],
            "at_risk_projects": [
                {"id": p["id"], "name": p["name"], "status": p["status"]}
                for p in at_risk_projects
            ],
            "unassigned_open_tasks_count": len(unassigned_open_tasks),
            "team_open_workload": workload,
        }

        risks: list[str] = []
        if overdue_tasks:
            risks.append(f"{len(overdue_tasks)} open task(s) are past their due date.")
        if at_risk_projects:
            risks.append(
                f"{len(at_risk_projects)} project(s) are marked AT_RISK: "
                + ", ".join(p["name"] for p in at_risk_projects)
            )
        if critical_open_tasks:
            risks.append(
                f"{len(critical_open_tasks)} high/critical priority task(s) remain open."
            )
        if unassigned_open_tasks:
            risks.append(
                f"{len(unassigned_open_tasks)} open task(s) have no assignee."
            )

        recommendations = self._build_recommendations(
            overdue_tasks=overdue_tasks,
            at_risk_projects=at_risk_projects,
            unassigned_open_tasks=unassigned_open_tasks,
            workload=workload,
        )

        sources = [
            {
                "source_type": "project",
                "id": p["id"],
                "title": p["name"],
                "snippet": f"Status: {p['status']}",
            }
            for p in projects[:5]
        ] + [
            {
                "source_type": "task",
                "id": t["id"],
                "title": t["title"],
                "snippet": f"Status: {t['status']} | Due: {t.get('due_date') or 'none'}",
            }
            for t in overdue_tasks[:5]
        ]

        ai_insight_summary: str | None = None
        if include_ai_narrative:
            try:
                ai_insight_summary = self.ai_service.run(
                    prompt=(
                        f"Summarize the current status, key risks, and next steps based strictly on these verified facts:\n"
                        f"Projects: {len(projects)}, Tasks: {len(tasks)}, Overdue: {len(overdue_tasks)}, "
                        f"At-risk projects: {len(at_risk_projects)}, Unassigned open tasks: {len(unassigned_open_tasks)}. "
                        f"Risks: {risks or ['None']}."
                    )
                )
            except AIError:
                ai_insight_summary = None

        result = {
            "facts": facts,
            "derived_insights": {
                "risks": risks,
                "recommendations": recommendations,
                "ai_summary": ai_insight_summary,
            },
            "sources": sources,
        }
        if use_cache:
            set_cached_intelligence(user_id, workspace_id, result, project_id)
        return result

    @staticmethod
    def _authorize(user_id: UUID, workspace_id: UUID) -> None:
        if not Workspace.objects.filter(id=workspace_id).exists():
            raise NotFound("Workspace not found.")
        if not WorkspaceMember.objects.filter(
            workspace_id=workspace_id, user_id=user_id
        ).exists():
            raise PermissionDenied("You are not a member of this workspace.")
        ws_setting = (
            WorkspaceSetting.objects
            .filter(workspace_id=workspace_id)
            .only("ai_enabled")
            .first()
        )
        if ws_setting is not None and not ws_setting.ai_enabled:
            raise PermissionDenied("AI is disabled for this workspace.")

    @staticmethod
    def _build_recommendations(
        *,
        overdue_tasks: list[dict[str, Any]],
        at_risk_projects: list[dict[str, Any]],
        unassigned_open_tasks: list[dict[str, Any]],
        workload: dict[str, int],
    ) -> list[str]:
        recs: list[str] = []
        if overdue_tasks:
            recs.append(
                f"Prioritize or reschedule overdue task '{overdue_tasks[0]['title']}'."
            )
        if unassigned_open_tasks:
            recs.append(
                f"Assign owners to {len(unassigned_open_tasks)} unassigned open task(s)."
            )
        if at_risk_projects:
            recs.append(
                f"Review blockers for AT_RISK project '{at_risk_projects[0]['name']}'."
            )
        if workload:
            max_user = max(workload, key=workload.get)
            min_user = min(workload, key=workload.get)
            if workload[max_user] - workload[min_user] >= 3:
                recs.append(
                    f"Consider rebalancing tasks from {max_user} ({workload[max_user]} open) to {min_user} ({workload[min_user]} open)."
                )
        if not recs:
            recs.append("Workspace execution looks healthy with no immediate blockers detected.")
        return recs
