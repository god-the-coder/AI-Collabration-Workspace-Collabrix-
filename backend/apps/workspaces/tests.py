from django.test import TestCase
from django.test import override_settings
from django.core import mail
from rest_framework.test import APITestCase

from apps.accounts.models import UserModel
from apps.notifications.models import Notification, NotificationType
from apps.workspaces.models import Invitation, InvitationStatus, Workspace, WorkspaceMember, WorkspaceRole
from api.v1.workspaces.services import InvitationService


class InvitationServiceTests(APITestCase):
    def setUp(self):
        self.owner = UserModel.objects.create_user(
            username="owner",
            email="owner@example.com",
            password="password123",
        )
        self.invitee = UserModel.objects.create_user(
            username="invitee",
            email="invitee@example.com",
            password="password123",
        )
        self.workspace = Workspace.objects.create(
            owner=self.owner,
            name="Test Workspace",
            slug="test-workspace",
        )
        WorkspaceMember.objects.create(
            user=self.owner,
            workspace=self.workspace,
            role=WorkspaceRole.OWNER,
        )

    def test_invite_member_creates_workspace_invitation_notification_for_existing_user(self):
        InvitationService.invite_member(
            user=self.owner,
            workspace_id=self.workspace.id,
            validated_data={
                "email": self.invitee.email,
                "role": WorkspaceRole.MEMBER,
            },
        )

        invitation = Invitation.objects.get(workspace=self.workspace, email=self.invitee.email)
        notification = Notification.objects.filter(
            recipient=self.invitee,
            workspace=self.workspace,
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_id=invitation.id,
        ).first()

        self.assertIsNotNone(notification)
        self.assertEqual(notification.actor, self.owner)

    def test_accept_invitation_creates_notification_for_inviter(self):
        invitation = Invitation.objects.create(
            workspace=self.workspace,
            email=self.invitee.email,
            role=WorkspaceRole.MEMBER,
            invited_by=self.owner,
            expires_at="2099-01-01T00:00:00Z",
        )

        InvitationService.accept_invitation(user=self.invitee, token=invitation.token)

        notification = Notification.objects.filter(
            recipient=self.owner,
            workspace=self.workspace,
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_id=invitation.id,
        ).first()

        self.assertIsNotNone(notification)
        self.assertEqual(notification.actor, self.invitee)

    def test_accept_invitation_matches_email_case_insensitively_and_is_idempotent(self):
        invitation = Invitation.objects.create(
            workspace=self.workspace,
            email="Invitee@Example.com",
            role=WorkspaceRole.MEMBER,
            invited_by=self.owner,
            expires_at="2099-01-01T00:00:00Z",
        )

        first_acceptance = InvitationService.accept_invitation(
            user=self.invitee,
            token=invitation.token,
        )
        repeated_acceptance = InvitationService.accept_invitation(
            user=self.invitee,
            token=invitation.token,
        )

        self.assertEqual(first_acceptance, self.workspace)
        self.assertEqual(repeated_acceptance, self.workspace)
        self.assertEqual(
            WorkspaceMember.objects.filter(
                workspace=self.workspace,
                user=self.invitee,
            ).count(),
            1,
        )

    def test_accept_invitation_api_adds_authenticated_invitee(self):
        invitation = Invitation.objects.create(
            workspace=self.workspace,
            email=self.invitee.email,
            role=WorkspaceRole.MEMBER,
            invited_by=self.owner,
            expires_at="2099-01-01T00:00:00Z",
        )
        self.client.force_authenticate(user=self.invitee)

        response = self.client.post(
            f"/api/v1/workspaces/invitations/{invitation.token}/accept/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["workspace"]["id"], self.workspace.id)
        self.assertTrue(
            WorkspaceMember.objects.filter(
                workspace=self.workspace,
                user=self.invitee,
            ).exists()
        )

    @override_settings(FRONTEND_URL="https://collabrix.example")
    def test_invitation_email_uses_registered_frontend_accept_route(self):
        InvitationService.invite_member(
            user=self.owner,
            workspace_id=self.workspace.id,
            validated_data={
                "email": "new-invitee@example.com",
                "role": WorkspaceRole.MEMBER,
            },
        )

        invitation = Invitation.objects.get(email="new-invitee@example.com")

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(
            f"https://collabrix.example/invitations/{invitation.token}/accept",
            mail.outbox[0].body,
        )
