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
