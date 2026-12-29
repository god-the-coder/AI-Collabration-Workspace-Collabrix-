import time

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.projects.models import Project
from apps.tasks.models import Task
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole

User = get_user_model()


class GlobalSearchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice", email="alice@example.com", password="pw", first_name="Alice", last_name="Dev"
        )
        self.other = User.objects.create_user(
            username="bob", email="bob@example.com", password="pw", first_name="Bob", last_name="Secret"
        )
        self.ws_allowed = Workspace.objects.create(
            owner=self.user, name="Alpha Engineering", slug="alpha-eng"
        )
        WorkspaceMember.objects.create(workspace=self.ws_allowed, user=self.user, role=WorkspaceRole.OWNER)

        self.ws_forbidden = Workspace.objects.create(
            owner=self.other, name="Alpha Secret", slug="alpha-secret"
        )
        WorkspaceMember.objects.create(workspace=self.ws_forbidden, user=self.other, role=WorkspaceRole.OWNER)

        self.proj_allowed = Project.objects.create(
            workspace=self.ws_allowed, owner=self.user, name="Alpha Roadmap"
        )
        self.proj_forbidden = Project.objects.create(
            workspace=self.ws_forbidden, owner=self.other, name="Alpha Hidden Roadmap"
        )

        self.task_allowed = Task.objects.create(
            workspace=self.ws_allowed, project=self.proj_allowed, created_by=self.user, title="Alpha API audit"
        )
        self.task_forbidden = Task.objects.create(
            workspace=self.ws_forbidden, project=self.proj_forbidden, created_by=self.other, title="Alpha Secret task"
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_global_search_respects_workspace_isolation_and_filters(self):
        res = self.client.get("/api/v1/search/", {"q": "Alpha"})
        self.assertEqual(res.status_code, 200)
        data = res.json()

        ws_names = [w["name"] for w in data["results"]["workspaces"]]
        proj_names = [p["name"] for p in data["results"]["projects"]]
        task_titles = [t["title"] for t in data["results"]["tasks"]]

        self.assertEqual(ws_names, ["Alpha Engineering"])
        self.assertEqual(proj_names, ["Alpha Roadmap"])
        self.assertEqual(task_titles, ["Alpha API audit"])
        self.assertEqual(data["results"]["users"], [])

        # Category filter
        res_tasks = self.client.get("/api/v1/search/", {"q": "Alpha", "type": "tasks"})
        self.assertEqual(res_tasks.status_code, 200)
        self.assertEqual(res_tasks.json()["results"]["workspaces"], [])
        self.assertEqual(len(res_tasks.json()["results"]["tasks"]), 1)

    def test_global_search_empty_query_returns_zero_results(self):
        res = self.client.get("/api/v1/search/", {"q": "   "})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["counts"]["total"], 0)

    def test_global_search_performance_with_realistic_volume(self):
        bulk_tasks = [
            Task(
                workspace=self.ws_allowed,
                project=self.proj_allowed,
                created_by=self.user,
                title=f"Benchmark item {i}" if i % 10 != 0 else f"Needle performance {i}",
            )
            for i in range(400)
        ]
        Task.objects.bulk_create(bulk_tasks)

        start = time.perf_counter()
        res = self.client.get("/api/v1/search/", {"q": "Needle", "limit": 10})
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(f"\n[benchmark] global_search(400+ tasks): {elapsed_ms:.2f} ms")

        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["results"]["tasks"]), 10)
        self.assertTrue(res.json()["has_more"]["tasks"])
        self.assertLess(elapsed_ms, 500.0)
