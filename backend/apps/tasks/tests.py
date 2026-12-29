from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import UserModel
from apps.tasks.models import Task, TaskPriorities, TaskStatus
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole


class TaskUpdateAPITests(APITestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="taskuser",
            email="taskuser@example.com",
            password="Password123!",
        )
        self.outsider = UserModel.objects.create_user(
            username="outsider",
            email="outsider@example.com",
            password="Password123!",
        )
        self.workspace = Workspace.objects.create(
            name="Test Workspace",
            slug="test-workspace-tasks",
            owner=self.user,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.user,
            role=WorkspaceRole.OWNER,
        )
        self.completed_task = Task.objects.create(
            workspace=self.workspace,
            created_by=self.user,
            assignee=self.user,
            title="Completed Task",
            description="Initial description",
            priority=TaskPriorities.MEDIUM,
            status=TaskStatus.COMPLETED,
            completed_at=timezone.now(),
        )
        self.url = reverse("tasks:task-detail-actions", args=[self.completed_task.id])

    def test_can_update_completed_task_fields(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(
            self.url,
            {
                "title": "Updated Completed Task",
                "description": "Updated description",
                "priority": TaskPriorities.HIGH,
                "due_date": "2027-01-15",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.completed_task.refresh_from_db()
        self.assertEqual(self.completed_task.title, "Updated Completed Task")
        self.assertEqual(self.completed_task.description, "Updated description")
        self.assertEqual(self.completed_task.priority, TaskPriorities.HIGH)
        self.assertEqual(str(self.completed_task.due_date), "2027-01-15")
        self.assertEqual(self.completed_task.status, TaskStatus.COMPLETED)
        self.assertIsNotNone(self.completed_task.completed_at)

    def test_can_reopen_completed_task_clears_completed_at(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(
            self.url,
            {"status": TaskStatus.IN_PROGRESS},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.completed_task.refresh_from_db()
        self.assertEqual(self.completed_task.status, TaskStatus.IN_PROGRESS)
        self.assertIsNone(self.completed_task.completed_at)

    def test_non_member_cannot_update_task(self):
        self.client.force_authenticate(user=self.outsider)
        response = self.client.patch(
            self.url,
            {"title": "Hacked"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_task_comments_crud_and_permissions(self):
        comments_url = reverse("tasks:task-comments", args=[self.completed_task.id])
        self.client.force_authenticate(user=self.user)

        create_res = self.client.post(
            comments_url,
            {"content": "Initial comment"},
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        comment_id = create_res.data["id"]

        list_res = self.client.get(comments_url)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)
        self.assertEqual(list_res.data[0]["content"], "Initial comment")

        detail_url = reverse("tasks:task-comment-detail", args=[comment_id])
        edit_res = self.client.patch(detail_url, {"content": "Edited comment"}, format="json")
        self.assertEqual(edit_res.status_code, status.HTTP_200_OK)
        self.assertEqual(edit_res.data["content"], "Edited comment")
        self.assertIsNotNone(edit_res.data["edited_at"])

        self.client.force_authenticate(user=self.outsider)
        self.assertEqual(self.client.get(comments_url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.user)
        del_res = self.client.delete(detail_url)
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(self.client.get(comments_url).data), 0)

    def test_global_tasks_uses_consolidated_queries(self):
        self.client.force_authenticate(user=self.user)
        with self.assertNumQueries(4):
            res = self.client.get(reverse("tasks:global_tasks"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("overview", res.data)

    def test_global_tasks_under_realistic_volume_keeps_constant_queries(self):
        from datetime import date, timedelta

        today = date.today()
        bulk_tasks = [
            Task(
                workspace=self.workspace,
                created_by=self.user,
                assignee=self.user,
                title=f"Bulk Task {i}",
                status=TaskStatus.IN_PROGRESS if i % 3 else TaskStatus.COMPLETED,
                due_date=today + timedelta(days=(i % 7) - 3),
                completed_at=timezone.now() if i % 3 == 0 else None,
            )
            for i in range(120)
        ]
        Task.objects.bulk_create(bulk_tasks)

        self.client.force_authenticate(user=self.user)
        with self.assertNumQueries(4):
            res = self.client.get(reverse("tasks:global_tasks"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["overview"]["assigned_to_me"], 121)

    def test_projects_summary_cache_hit_and_invalidation(self):
        from api.v1.projects.services import ProjectsListService
        from common.cache import cache_metrics, invalidate_projects_summary

        cache_metrics.reset()
        invalidate_projects_summary(self.user.id)

        first = ProjectsListService.get_projects_summary(self.user)
        with self.assertNumQueries(0):
            second = ProjectsListService.get_projects_summary(self.user)
        self.assertEqual(first, second)

        snap = cache_metrics.snapshot()
        self.assertGreaterEqual(snap["hits"], 1)
        self.assertGreaterEqual(snap["misses"], 1)

        invalidate_projects_summary(self.user.id)
        self.assertGreaterEqual(cache_metrics.snapshot()["invalidations"], 1)

