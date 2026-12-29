from django.db.models import Q

from apps.accounts.models import UserModel
from apps.projects.models import Project
from apps.tasks.models import Task
from apps.workspaces.models import Workspace, WorkspaceMember


VALID_TYPES = {"all", "workspaces", "projects", "tasks", "users"}


class GlobalSearchService:
    """
    Permission-aware global search across Workspaces, Projects, Tasks, and Users.
    Enforces strict workspace membership isolation on every query.
    """

    @staticmethod
    def search(user, query, entity_type="all", workspace_id=None, limit=8):
        q = (query or "").strip()
        normalized_type = (entity_type or "all").strip().lower()
        if normalized_type not in VALID_TYPES:
            normalized_type = "all"

        try:
            safe_limit = max(1, min(int(limit), 25))
        except (TypeError, ValueError):
            safe_limit = 8

        empty_payload = {
            "query": q,
            "type": normalized_type,
            "counts": {
                "workspaces": 0,
                "projects": 0,
                "tasks": 0,
                "users": 0,
                "total": 0,
            },
            "has_more": {
                "workspaces": False,
                "projects": False,
                "tasks": False,
                "users": False,
            },
            "results": {
                "workspaces": [],
                "projects": [],
                "tasks": [],
                "users": [],
            },
        }

        if not q:
            return empty_payload

        allowed_ws_ids = list(
            WorkspaceMember.objects.filter(user=user).values_list("workspace_id", flat=True)
        )
        if workspace_id:
            ws_str = str(workspace_id)
            allowed_ws_ids = [wid for wid in allowed_ws_ids if str(wid) == ws_str]

        if not allowed_ws_ids:
            return empty_payload

        results = {"workspaces": [], "projects": [], "tasks": [], "users": []}
        has_more = {"workspaces": False, "projects": False, "tasks": False, "users": False}
        fetch_limit = safe_limit + 1

        if normalized_type in ("all", "workspaces"):
            ws_rows = list(
                Workspace.objects.filter(id__in=allowed_ws_ids)
                .filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(slug__icontains=q))
                .order_by("name")
                .only("id", "name", "slug", "description")[:fetch_limit]
            )
            has_more["workspaces"] = len(ws_rows) > safe_limit
            results["workspaces"] = [
                {
                    "id": str(ws.id),
                    "name": ws.name,
                    "slug": ws.slug,
                    "description": (ws.description or "")[:140],
                }
                for ws in ws_rows[:safe_limit]
            ]

        if normalized_type in ("all", "projects"):
            proj_rows = list(
                Project.objects.filter(workspace_id__in=allowed_ws_ids, is_deleted=False)
                .filter(Q(name__icontains=q) | Q(description__icontains=q))
                .select_related("workspace")
                .order_by("-updated_at")
                .only(
                    "id",
                    "name",
                    "status",
                    "description",
                    "workspace__id",
                    "workspace__name",
                )[:fetch_limit]
            )
            has_more["projects"] = len(proj_rows) > safe_limit
            results["projects"] = [
                {
                    "id": str(p.id),
                    "name": p.name,
                    "status": p.status,
                    "description": (p.description or "")[:140],
                    "workspace_id": str(p.workspace_id),
                    "workspace_name": p.workspace.name if p.workspace else "",
                }
                for p in proj_rows[:safe_limit]
            ]

        if normalized_type in ("all", "tasks"):
            task_rows = list(
                Task.objects.filter(workspace_id__in=allowed_ws_ids)
                .filter(Q(title__icontains=q) | Q(description__icontains=q))
                .select_related("workspace", "project", "assignee")
                .order_by("-updated_at")
                .only(
                    "id",
                    "title",
                    "status",
                    "priority",
                    "due_date",
                    "workspace__id",
                    "workspace__name",
                    "project__id",
                    "project__name",
                    "assignee__id",
                    "assignee__username",
                    "assignee__first_name",
                    "assignee__last_name",
                )[:fetch_limit]
            )
            has_more["tasks"] = len(task_rows) > safe_limit
            results["tasks"] = [
                {
                    "id": str(t.id),
                    "title": t.title,
                    "status": t.status,
                    "priority": t.priority,
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                    "workspace_id": str(t.workspace_id),
                    "workspace_name": t.workspace.name if t.workspace else "",
                    "project_id": str(t.project_id) if t.project_id else None,
                    "project_name": t.project.name if t.project else None,
                    "assignee_name": (
                        f"{t.assignee.first_name} {t.assignee.last_name}".strip()
                        or t.assignee.username
                        if t.assignee
                        else None
                    ),
                }
                for t in task_rows[:safe_limit]
            ]

        if normalized_type in ("all", "users"):
            user_rows = list(
                UserModel.objects.filter(workspace_memberships__workspace_id__in=allowed_ws_ids)
                .filter(
                    Q(username__icontains=q)
                    | Q(first_name__icontains=q)
                    | Q(last_name__icontains=q)
                    | Q(email__icontains=q)
                )
                .distinct()
                .order_by("username")
                .only("id", "username", "first_name", "last_name", "email")[:fetch_limit]
            )
            has_more["users"] = len(user_rows) > safe_limit
            # Map each matched user to one shared workspace for navigation
            user_ws_map = {}
            if user_rows:
                matched_ids = [u.id for u in user_rows[:safe_limit]]
                for uid, wid in WorkspaceMember.objects.filter(
                    user_id__in=matched_ids, workspace_id__in=allowed_ws_ids
                ).values_list("user_id", "workspace_id"):
                    if uid not in user_ws_map:
                        user_ws_map[uid] = str(wid)

            results["users"] = [
                {
                    "id": str(u.id),
                    "username": u.username,
                    "full_name": f"{u.first_name} {u.last_name}".strip() or u.username,
                    "email": u.email,
                    "workspace_id": user_ws_map.get(u.id),
                }
                for u in user_rows[:safe_limit]
            ]

        counts = {
            "workspaces": len(results["workspaces"]),
            "projects": len(results["projects"]),
            "tasks": len(results["tasks"]),
            "users": len(results["users"]),
        }
        counts["total"] = sum(counts.values())

        return {
            "query": q,
            "type": normalized_type,
            "counts": counts,
            "has_more": has_more,
            "results": results,
        }
