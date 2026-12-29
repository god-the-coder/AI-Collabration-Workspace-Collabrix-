from django.test import TestCase
from django.test import override_settings
from django.core import mail
from rest_framework.test import APITestCase

from apps.accounts.models import UserModel
from apps.notifications.models import (
    Notification,
    NotificationTargetType,
    NotificationType,
)
from apps.workspaces.models import Invitation, InvitationStatus, Workspace, WorkspaceMember, WorkspaceRole
from api.v1.workspaces.services import (
    InvitationEmailDeliveryError,
    InvitationService,
)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_HOST_USER="collabrix@example.com",
    EMAIL_HOST_PASSWORD="test-app-password",
    DEFAULT_FROM_EMAIL="Collabrix <collabrix@example.com>",
)
class InvitationServiceTests(APITestCase):
    def setUp(self):
        mail.outbox = []
        self.owner = UserModel.objects.create_user(
            username="owner",
            email="owner@example.com",
            password="password123",
            first_name="Ada",
            last_name="Lovelace",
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
            description="A space for project collaboration.",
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
            title="Invitation Accepted",
        ).first()

        self.assertIsNotNone(notification)
        self.assertEqual(notification.actor, self.invitee)
        self.assertIsNone(notification.target_id)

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

    def test_accept_invitation_from_notification_adds_invitee_and_marks_notification_read(self):
        invitation = Invitation.objects.create(
            workspace=self.workspace,
            email=self.invitee.email,
            role=WorkspaceRole.MEMBER,
            invited_by=self.owner,
            expires_at="2099-01-01T00:00:00Z",
        )
        notification = Notification.objects.create(
            actor=self.owner,
            recipient=self.invitee,
            workspace=self.workspace,
            title="Workspace Invitation",
            message="You have been invited.",
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_type=NotificationTargetType.INVITATION,
            target_id=invitation.id,
        )
        self.client.force_authenticate(user=self.invitee)

        response = self.client.post(
            "/api/v1/workspaces/invitations/accept-from-notification/",
            {"notification_id": str(notification.id)},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["workspace"]["id"], self.workspace.id)
        self.assertTrue(
            WorkspaceMember.objects.filter(
                workspace=self.workspace,
                user=self.invitee,
            ).exists()
        )
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

    def test_user_cannot_accept_another_users_invitation_notification(self):
        other_user = UserModel.objects.create_user(
            username="other",
            email="other@example.com",
            password="password123",
        )
        invitation = Invitation.objects.create(
            workspace=self.workspace,
            email=self.invitee.email,
            role=WorkspaceRole.MEMBER,
            invited_by=self.owner,
            expires_at="2099-01-01T00:00:00Z",
        )
        notification = Notification.objects.create(
            actor=self.owner,
            recipient=self.invitee,
            workspace=self.workspace,
            title="Workspace Invitation",
            message="You have been invited.",
            notification_type=NotificationType.WORKSPACE_INVITATION,
            target_type=NotificationTargetType.INVITATION,
            target_id=invitation.id,
        )
        self.client.force_authenticate(user=other_user)

        response = self.client.post(
            "/api/v1/workspaces/invitations/accept-from-notification/",
            {"notification_id": str(notification.id)},
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            WorkspaceMember.objects.filter(
                workspace=self.workspace,
                user=other_user,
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
        self.assertIn("Ada Lovelace (owner@example.com)", mail.outbox[0].body)
        self.assertIn("Workspace: Test Workspace", mail.outbox[0].body)
        self.assertIn(
            "Description: A space for project collaboration.",
            mail.outbox[0].body,
        )
        self.assertIn("Your role: member", mail.outbox[0].body)
        self.assertIn("Ada Lovelace invited you to Test Workspace", mail.outbox[0].subject)

    @override_settings(EMAIL_HOST_USER="", EMAIL_HOST_PASSWORD="")
    def test_invitation_fails_explicitly_when_email_is_not_configured(self):
        with self.assertRaises(InvitationEmailDeliveryError):
            InvitationService.invite_member(
                user=self.owner,
                workspace_id=self.workspace.id,
                validated_data={
                    "email": "new-invitee@example.com",
                    "role": WorkspaceRole.MEMBER,
                },
            )

        self.assertFalse(
            Invitation.objects.filter(email="new-invitee@example.com").exists()
        )
