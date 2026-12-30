import uuid
from rest_framework.test import APITestCase

from apps.accounts.models import UserModel
from apps.audit.models import EventLog, EventResourceType, EventType
from apps.projects.models import Project, ProjectMember, ProjectStatus
from apps.tasks.models import Task, TaskStatus
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole


class UserProfileDetailTests(APITestCase):
    def setUp(self):
        self.viewer = UserModel.objects.create_user(
            username="viewer",
            email="viewer@example.com",
            password="Password-123!",
            first_name="View",
            last_name="User",
        )
        self.teammate = UserModel.objects.create_user(
            username="teammate",
            email="teammate@example.com",
            password="Password-123!",
            first_name="Team",
            last_name="Mate",
            bio="Backend engineer",
            is_email_verified=True,
        )
        self.outsider = UserModel.objects.create_user(
            username="outsider",
            email="outsider@example.com",
            password="Password-123!",
        )

        # Shared workspace + project
        self.shared_ws = Workspace.objects.create(
            name="Shared WS",
            slug="shared-ws",
            owner=self.viewer,
        )
        WorkspaceMember.objects.create(
            workspace=self.shared_ws,
            user=self.viewer,
            role=WorkspaceRole.OWNER,
        )
        WorkspaceMember.objects.create(
            workspace=self.shared_ws,
            user=self.teammate,
            role=WorkspaceRole.MEMBER,
        )

        self.shared_project = Project.objects.create(
            workspace=self.shared_ws,
            name="Shared Project",
            status=ProjectStatus.ACTIVE,
            owner=self.viewer,
        )
        ProjectMember.objects.create(project=self.shared_project, user=self.viewer)
        ProjectMember.objects.create(project=self.shared_project, user=self.teammate)

        # Private workspace + project belonging only to teammate
        self.private_ws = Workspace.objects.create(
            name="Secret WS",
            slug="secret-ws",
            owner=self.teammate,
        )
        WorkspaceMember.objects.create(
            workspace=self.private_ws,
            user=self.teammate,
            role=WorkspaceRole.OWNER,
        )
        self.private_project = Project.objects.create(
            workspace=self.private_ws,
            name="Secret Project",
            status=ProjectStatus.ACTIVE,
            owner=self.teammate,
        )
        ProjectMember.objects.create(project=self.private_project, user=self.teammate)

        # Private project inside shared workspace (viewer is NOT a member)
        self.unshared_project_in_shared_ws = Project.objects.create(
            workspace=self.shared_ws,
            name="Teammate Only Project",
            status=ProjectStatus.ACTIVE,
            owner=self.teammate,
        )
        ProjectMember.objects.create(
            project=self.unshared_project_in_shared_ws,
            user=self.teammate,
        )

        # Tasks
        Task.objects.create(
            workspace=self.shared_ws,
            project=self.shared_project,
            title="Shared open task",
            assignee=self.teammate,
            created_by=self.viewer,
            status=TaskStatus.IN_PROGRESS,
        )
        Task.objects.create(
            workspace=self.shared_ws,
            project=self.shared_project,
            title="Shared done task",
            assignee=self.teammate,
            created_by=self.viewer,
            status=TaskStatus.COMPLETED,
        )
        Task.objects.create(
            workspace=self.private_ws,
            project=self.private_project,
            title="Secret open task",
            assignee=self.teammate,
            created_by=self.teammate,
            status=TaskStatus.TODO,
        )

        # Activity logs
        EventLog.objects.create(
            actor=self.teammate,
            workspace=self.shared_ws,
            project=self.shared_project,
            event_type=EventType.TASK_STATUS_CHANGED,
            title="Updated shared task",
            description="Moved task to In Progress",
            resource_type=EventResourceType.TASK,
            resource_id=uuid.uuid4(),
        )
        EventLog.objects.create(
            actor=self.teammate,
            workspace=self.private_ws,
            project=self.private_project,
            event_type=EventType.TASK_CREATED,
            title="Created secret task",
            description="Created task in private workspace",
            resource_type=EventResourceType.TASK,
            resource_id=uuid.uuid4(),
        )

    def test_teammate_profile_scopes_to_shared_workspaces_and_projects(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get(f"/api/v1/profiles/{self.teammate.id}/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["is_self"])
        self.assertEqual(data["profile"]["username"], "teammate")
        self.assertNotIn("is_email_verified", data["profile"])

        self.assertEqual(
            data["summary"],
            {
                "workspaces": 1,
                "projects": 1,
                "assigned_tasks": 1,
                "completed_tasks": 1,
            },
        )
        self.assertEqual([w["name"] for w in data["workspaces"]], ["Shared WS"])
        self.assertEqual([p["name"] for p in data["active_projects"]], ["Shared Project"])
        self.assertEqual(len(data["recent_activity"]), 1)

    def test_outsider_cannot_view_unrelated_user_profile(self):
        self.client.force_authenticate(user=self.outsider)
        response = self.client.get(f"/api/v1/profiles/{self.teammate.id}/")

        self.assertEqual(response.status_code, 403)

    def test_viewing_own_id_returns_full_self_profile(self):
        self.client.force_authenticate(user=self.teammate)
        response = self.client.get(f"/api/v1/profiles/{self.teammate.id}/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["is_self"])
        self.assertIn("is_email_verified", data["profile"])
        self.assertEqual(data["summary"]["workspaces"], 2)

    def test_nonexistent_user_returns_404(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get(f"/api/v1/profiles/{uuid.uuid4()}/")

        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_request_returns_401(self):
        response = self.client.get(f"/api/v1/profiles/{self.teammate.id}/")

        self.assertEqual(response.status_code, 401)
