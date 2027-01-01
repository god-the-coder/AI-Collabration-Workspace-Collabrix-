from unittest.mock import patch
from rest_framework.test import APITestCase

from apps.accounts.models import UserModel
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole


class WorkspaceInvitationAndPendingMembersTests(APITestCase):
    def setUp(self):
        self.owner = UserModel.objects.create_user(
            username="ws-owner",
            email="owner@example.com",
            password="Password-123!",
            first_name="Owner",
            last_name="User",
        )
        self.invitee = UserModel.objects.create_user(
            username="pending-user",
            email="pending@example.com",
            password="Password-123!",
            first_name="Pending",
            last_name="User",
        )
        self.workspace = Workspace.objects.create(
            name="Invite Test WS",
            slug="invite-test-ws",
            owner=self.owner,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceRole.OWNER,
        )

    def test_invite_nonexistent_user_returns_error(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            f"/api/v1/workspaces/{self.workspace.id}/invite/",
            {"email": "nobody@example.com", "role": WorkspaceRole.MEMBER},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("User does not exist.", str(response.data))

    @patch("api.v1.workspaces.services.InvitationService._send_invitation_email")
    def test_pending_invitations_include_user_name_and_avatar(self, mock_send_email):
        self.client.force_authenticate(user=self.owner)
        invite_resp = self.client.post(
            f"/api/v1/workspaces/{self.workspace.id}/invite/",
            {"email": "PENDING@example.com", "role": WorkspaceRole.MEMBER},
            format="json",
        )
        self.assertEqual(invite_resp.status_code, 200)
        mock_send_email.assert_called_once()

        members_resp = self.client.get(
            f"/api/v1/workspaces/{self.workspace.id}/members/"
        )
        self.assertEqual(members_resp.status_code, 200)
        data = members_resp.json()
        self.assertEqual(data["summary"]["pending_invites"], 1)
        self.assertEqual(len(data["pending_invitations"]), 1)

        pending = data["pending_invitations"][0]
        self.assertEqual(pending["user_id"], str(self.invitee.id))
        self.assertEqual(pending["username"], "pending-user")
        self.assertEqual(pending["first_name"], "Pending")
        self.assertEqual(pending["last_name"], "User")
        self.assertEqual(pending["email"], "pending@example.com")
        self.assertEqual(pending["initials"], "PE")
        self.assertIsNone(pending["avatar"])
