import json
from datetime import timedelta
from unittest.mock import MagicMock, Mock, patch

from asgiref.sync import async_to_sync
from channels.routing import URLRouter
from channels.security.websocket import OriginValidator
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from api.v1.communications.lifecycle import ConversationLifecycleService
from api.v1.communications.realtime import get_peer_user_ids
from api.v1.communications.routing import websocket_urlpatterns
from api.v1.communications.services import (
    AIService,
    ChatPresenceService,
    CommunicationService,
)
from api.v1.projects.services import ProjectMembersService
from apps.communications.models import (
    AIMessage,
    AIMessageRole,
    ChatConnection,
    Conversation,
    ConversationParticipant,
    ConversationSummary,
    ConversationType,
    Message,
    MessageMention,
)
from apps.notifications.models import (
    Notification,
    NotificationTargetType,
    NotificationType,
)
from apps.projects.models import Project, ProjectMember, ProjectRole
from apps.tasks.models import Task
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from common.ws_auth import CookieJWTAuthMiddleware


IN_MEMORY_CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}


def _make_ws_app():
    return CookieJWTAuthMiddleware(URLRouter(websocket_urlpatterns))


def _make_origin_validated_ws_app():
    return OriginValidator(_make_ws_app(), settings.CORS_ALLOWED_ORIGINS)


class ConversationModelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="chat-owner",
            email="chat-owner@example.com",
            password="safe-password-123",
        )
        self.workspace = Workspace.objects.create(
            owner=self.user,
            name="Chat workspace",
            slug="chat-workspace",
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.user,
            role=WorkspaceRole.OWNER,
        )

    def test_workspace_can_have_only_one_general_conversation(self):
        Conversation.objects.create(
            workspace=self.workspace,
            name="General",
            conversation_type=ConversationType.GENERAL,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.create(
                workspace=self.workspace,
                name="Another general",
                conversation_type=ConversationType.GENERAL,
            )

    def test_project_conversation_requires_a_project(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.create(
                workspace=self.workspace,
                name="Orphan project chat",
                conversation_type=ConversationType.PROJECT,
            )

    def test_direct_pair_key_is_unique_within_a_workspace(self):
        pair_key = f"{self.user.id}:{self.user.id}"
        Conversation.objects.create(
            workspace=self.workspace,
            name="Direct",
            conversation_type=ConversationType.DIRECT,
            direct_key=pair_key,
        )
        other_workspace = Workspace.objects.create(
            owner=self.user,
            name="Other chat workspace",
            slug="other-chat-workspace",
        )
        Conversation.objects.create(
            workspace=other_workspace,
            name="Same pair in another workspace",
            conversation_type=ConversationType.DIRECT,
            direct_key=pair_key,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.create(
                workspace=self.workspace,
                name="Duplicate direct",
                conversation_type=ConversationType.DIRECT,
                direct_key=pair_key,
            )

    def test_project_conversation_is_valid_when_linked_to_a_project(self):
        project = Project.objects.create(
            owner=self.user,
            workspace=self.workspace,
            name="Chat project",
        )

        conversation = Conversation.objects.create(
            workspace=self.workspace,
            project=project,
            name="Chat project",
            conversation_type=ConversationType.PROJECT,
        )

        self.assertEqual(conversation.project, project)



class CommunicationServiceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username="chat-owner",
            email="chat-owner@example.com",
            password="safe-password-123",
        )
        self.member = user_model.objects.create_user(
            username="chat-member",
            email="chat-member@example.com",
            password="safe-password-123",
        )
        self.other_member = user_model.objects.create_user(
            username="chat-member-2",
            email="chat-member-2@example.com",
            password="safe-password-123",
        )
        self.outsider = user_model.objects.create_user(
            username="chat-outsider",
            email="chat-outsider@example.com",
            password="safe-password-123",
        )
        self.workspace = Workspace.objects.create(
            owner=self.owner,
            name="Chat workspace",
            slug="chat-service-workspace",
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceRole.OWNER,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceRole.MEMBER,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.other_member,
            role=WorkspaceRole.MEMBER,
        )
        self.conversation = Conversation.objects.create(
            workspace=self.workspace,
            name="General",
            conversation_type=ConversationType.GENERAL,
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation,
            user=self.owner,
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation,
            user=self.member,
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation,
            user=self.other_member,
        )

    def test_participant_can_send_a_message(self):
        message = CommunicationService.create_message(
            user=self.member,
            conversation_id=self.conversation.id,
            content="Hello team",
        )

        self.assertEqual(message.sender, self.member)
        self.assertEqual(message.content, "Hello team")

    def test_non_participant_cannot_read_or_send_messages(self):
        with self.assertRaises(NotFound):
            CommunicationService.get_messages(
                user=self.outsider,
                conversation_id=self.conversation.id,
            )

        with self.assertRaises(NotFound):
            CommunicationService.create_message(
                user=self.outsider,
                conversation_id=self.conversation.id,
                content="Let me in",
            )

    def test_stale_project_participant_without_project_membership_is_denied(self):
        project = Project.objects.create(
            owner=self.owner,
            workspace=self.workspace,
            name="Restricted project",
        )
        project_conversation = Conversation.objects.create(
            workspace=self.workspace,
            project=project,
            name="Restricted project",
            conversation_type=ConversationType.PROJECT,
        )
        ConversationParticipant.objects.create(
            conversation=project_conversation,
            user=self.member,
        )

        with self.assertRaises(PermissionDenied):
            CommunicationService.get_messages(
                user=self.member,
                conversation_id=project_conversation.id,
            )

        with self.assertRaises(PermissionDenied):
            CommunicationService.create_message(
                user=self.member,
                conversation_id=project_conversation.id,
                content="Should fail",
            )

    def test_project_conversation_cannot_cross_workspace_scope(self):
        other_workspace = Workspace.objects.create(
            owner=self.owner,
            name="Other workspace",
            slug="other-service-workspace",
        )
        project = Project.objects.create(
            owner=self.owner,
            workspace=other_workspace,
            name="Cross-workspace project",
        )
        project_conversation = Conversation.objects.create(
            workspace=self.workspace,
            project=project,
            name="Invalid cross-workspace chat",
            conversation_type=ConversationType.PROJECT,
        )
        ConversationParticipant.objects.create(
            conversation=project_conversation,
            user=self.member,
        )

        with self.assertRaises(PermissionDenied):
            CommunicationService.get_messages(
                user=self.member,
                conversation_id=project_conversation.id,
            )

    def test_sender_can_edit_message_within_the_edit_window(self):
        message = Message.objects.create(
            conversation=self.conversation,
            sender=self.member,
            content="Original",
        )

        edited_message = CommunicationService.update_message(
            user=self.member,
            message_id=message.id,
            content="Edited",
        )

        self.assertEqual(edited_message.content, "Edited")
        self.assertTrue(edited_message.is_edited)
        self.assertIsNotNone(edited_message.edited_at)

    def test_sender_cannot_edit_message_after_15_minutes(self):
        message = Message.objects.create(
            conversation=self.conversation,
            sender=self.member,
            content="Old message",
        )
        Message.objects.filter(id=message.id).update(
            created_at=timezone.now() - timedelta(minutes=16)
        )

        with self.assertRaises(ValidationError):
            CommunicationService.update_message(
                user=self.member,
                message_id=message.id,
                content="Too late",
            )

    def test_other_member_cannot_edit_or_delete_a_message(self):
        message = Message.objects.create(
            conversation=self.conversation,
            sender=self.member,
            content="Original",
        )

        with self.assertRaises(PermissionDenied):
            CommunicationService.update_message(
                user=self.owner,
                message_id=message.id,
                content="Overwritten",
            )

        with self.assertRaises(PermissionDenied):
            CommunicationService.delete_message(
                user=self.other_member,
                message_id=message.id,
            )

    def test_owner_can_soft_delete_member_message(self):
        message = Message.objects.create(
            conversation=self.conversation,
            sender=self.member,
            content="Remove me",
        )

        deleted_message = CommunicationService.delete_message(
            user=self.owner,
            message_id=message.id,
        )

        self.assertTrue(deleted_message.is_deleted)
        self.assertEqual(deleted_message.deleted_by, self.owner)
        self.assertIsNotNone(deleted_message.deleted_at)

    def test_read_marker_moves_to_the_latest_message_and_resets_unread_count(self):
        base_time = timezone.now()
        first_message = Message.objects.create(
            conversation=self.conversation,
            sender=self.owner,
            content="First update",
        )
        latest_message = Message.objects.create(
            conversation=self.conversation,
            sender=self.owner,
            content="Latest update",
        )
        Message.objects.filter(id=first_message.id).update(created_at=base_time)
        Message.objects.filter(id=latest_message.id).update(
            created_at=base_time + timedelta(seconds=1)
        )
        latest_message.refresh_from_db()

        before = CommunicationService.list_conversations(self.member)
        self.assertEqual(before[0].unread_count, 2)

        response = CommunicationService.mark_conversation_read(
            user=self.member,
            conversation_id=self.conversation.id,
        )
        participant = ConversationParticipant.objects.get(
            conversation=self.conversation,
            user=self.member,
        )
        after = CommunicationService.list_conversations(self.member)

        self.assertEqual(participant.last_read_message, latest_message)
        self.assertEqual(response["unread_count"], 0)
        self.assertEqual(after[0].unread_count, 0)

    def test_mentions_create_notifications_once_and_ignore_self_or_outsider(self):
        message = CommunicationService.create_message(
            user=self.owner,
            conversation_id=self.conversation.id,
            content=f"Hey @{self.member.username}, @{self.owner.username}, @{self.outsider.username}!",
        )

        mentions = list(
            MessageMention.objects.filter(message=message).values_list(
                "mention_user_id",
                flat=True,
            )
        )
        self.assertEqual(mentions, [self.member.id])

        notifications = Notification.objects.filter(
            notification_type=NotificationType.MENTION,
            target_type=NotificationTargetType.MESSAGE,
            target_id=message.id,
        )
        self.assertEqual(notifications.count(), 1)
        self.assertEqual(notifications.first().recipient, self.member)

        # Editing to mention a second member notifies only the newly added member.
        CommunicationService.update_message(
            user=self.owner,
            message_id=message.id,
            content=f"Hey @{self.member.username} and @{self.other_member.username}!",
        )
        self.assertEqual(notifications.count(), 2)
        recipient_ids = set(notifications.values_list("recipient_id", flat=True))
        self.assertEqual(recipient_ids, {self.member.id, self.other_member.id})

    def test_presence_tracks_multiple_connections_and_expires_stale_leases(self):
        first_connection, should_broadcast_online = (
            ChatPresenceService.register_connection(self.member.id)
        )
        second_connection, should_broadcast_online_again = (
            ChatPresenceService.register_connection(self.member.id)
        )

        self.assertTrue(should_broadcast_online)
        self.assertFalse(should_broadcast_online_again)
        self.assertEqual(
            ChatPresenceService.online_user_ids([self.member.id]),
            {self.member.id},
        )
        self.assertFalse(
            ChatPresenceService.unregister_connection(
                self.member.id,
                first_connection,
            )
        )
        self.assertTrue(
            ChatPresenceService.unregister_connection(
                self.member.id,
                second_connection,
            )
        )

        stale_connection, _ = ChatPresenceService.register_connection(self.member.id)
        ChatConnection.objects.filter(id=stale_connection).update(
            last_seen_at=timezone.now()
            - ChatPresenceService.CONNECTION_TIMEOUT
            - timedelta(seconds=1)
        )
        self.assertEqual(
            ChatPresenceService.online_user_ids([self.member.id]),
            set(),
        )
        _, should_broadcast_online_after_expiry = (
            ChatPresenceService.register_connection(self.member.id)
        )
        self.assertTrue(should_broadcast_online_after_expiry)

    def test_presence_peers_require_current_workspace_membership(self):
        WorkspaceMember.objects.filter(
            workspace=self.workspace,
            user=self.member,
        ).delete()

        self.assertNotIn(self.member.id, get_peer_user_ids(self.owner.id))


class ConversationLifecycleServiceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username="lifecycle-owner",
            email="lifecycle-owner@example.com",
            password="safe-password-123",
        )
        self.member = user_model.objects.create_user(
            username="lifecycle-member",
            email="lifecycle-member@example.com",
            password="safe-password-123",
        )
        self.workspace = Workspace.objects.create(
            owner=self.owner,
            name="Lifecycle workspace",
            slug="lifecycle-workspace",
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceRole.OWNER,
        )

    def test_workspace_conversation_is_idempotent_and_adds_members(self):
        conversation = ConversationLifecycleService.ensure_workspace_conversation(
            workspace=self.workspace,
            owner=self.owner,
        )
        same_conversation = ConversationLifecycleService.add_workspace_member(
            workspace=self.workspace,
            user=self.member,
        )

        self.assertEqual(conversation, same_conversation)
        self.assertEqual(
            Conversation.objects.filter(
                workspace=self.workspace,
                conversation_type=ConversationType.GENERAL,
            ).count(),
            1,
        )
        self.assertTrue(
            ConversationParticipant.objects.filter(
                conversation=conversation,
                user=self.member,
            ).exists()
        )

    def test_workspace_removal_revokes_all_conversation_participation(self):
        workspace_conversation = ConversationLifecycleService.add_workspace_member(
            workspace=self.workspace,
            user=self.member,
        )
        project = Project.objects.create(
            owner=self.owner,
            workspace=self.workspace,
            name="Lifecycle project",
        )
        ProjectMember.objects.create(
            project=project,
            user=self.member,
        )
        project_conversation = ConversationLifecycleService.add_project_member(
            project=project,
            user=self.member,
        )

        ConversationLifecycleService.remove_workspace_member(
            workspace=self.workspace,
            user=self.member,
        )

        self.assertFalse(
            ConversationParticipant.objects.filter(
                conversation__in=[workspace_conversation, project_conversation],
                user=self.member,
            ).exists()
        )

    def test_project_conversation_is_created_with_new_project_member(self):
        project = Project.objects.create(
            owner=self.owner,
            workspace=self.workspace,
            name="Lifecycle project",
        )

        conversation = ConversationLifecycleService.add_project_member(
            project=project,
            user=self.member,
        )

        self.assertEqual(conversation.conversation_type, ConversationType.PROJECT)
        self.assertEqual(conversation.project, project)

    def test_project_member_removal_revokes_project_chat_participation(self):
        project = Project.objects.create(
            owner=self.owner,
            workspace=self.workspace,
            name="Lifecycle removal project",
        )
        owner_membership = ProjectMember.objects.create(
            project=project,
            user=self.owner,
            role=ProjectRole.ADMIN,
        )
        target_membership = ProjectMember.objects.create(
            project=project,
            user=self.member,
            role=ProjectRole.MEMBER,
        )
        conversation = ConversationLifecycleService.add_project_member(
            project=project,
            user=self.member,
        )

        ProjectMembersService.remove_member(
            user=self.owner,
            project_id=project.id,
            member_id=self.member.id,
        )

        self.assertFalse(
            ProjectMember.objects.filter(id=target_membership.id).exists()
        )
        self.assertFalse(
            ConversationParticipant.objects.filter(
                conversation=conversation,
                user=self.member,
            ).exists()
        )
        self.assertTrue(
            ProjectMember.objects.filter(id=owner_membership.id).exists()
        )
        self.assertTrue(
            ConversationParticipant.objects.filter(
                conversation=conversation,
                user=self.owner,
            ).exists()
        )


@override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNEL_LAYERS)
class CommunicationAPITests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username="api-owner",
            email="api-owner@example.com",
            password="safe-password-123",
        )
        self.member = user_model.objects.create_user(
            username="api-member",
            email="api-member@example.com",
            password="safe-password-123",
        )
        self.outsider = user_model.objects.create_user(
            username="api-outsider",
            email="api-outsider@example.com",
            password="safe-password-123",
        )
        self.workspace = Workspace.objects.create(
            owner=self.owner,
            name="API workspace",
            slug="api-workspace",
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceRole.OWNER,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceRole.MEMBER,
        )
        self.conversation = ConversationLifecycleService.add_workspace_member(
            workspace=self.workspace,
            user=self.member,
        )

    def test_create_direct_conversation_is_idempotent_and_returns_peer(self):
        self.client.force_authenticate(user=self.member)
        url = "/api/v1/communications/conversations/direct/"
        payload = {
            "workspace_id": str(self.workspace.id),
            "recipient_id": str(self.owner.id),
        }

        created = self.client.post(url, payload, format="json")
        repeated = self.client.post(url, payload, format="json")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(created.data["conversation_type"], ConversationType.DIRECT)
        self.assertEqual(created.data["direct_user"]["id"], str(self.owner.id))
        self.assertEqual(repeated.data["id"], created.data["id"])
        self.assertEqual(
            set(
                ConversationParticipant.objects.filter(
                    conversation_id=created.data["id"],
                ).values_list("user_id", flat=True)
            ),
            {self.owner.id, self.member.id},
        )
        self.assertEqual(
            Conversation.objects.filter(
                workspace=self.workspace,
                conversation_type=ConversationType.DIRECT,
            ).count(),
            1,
        )
        conversations = self.client.get("/api/v1/communications/conversations/")
        direct_item = next(
            item for item in conversations.data if item["id"] == created.data["id"]
        )
        self.assertEqual(direct_item["direct_user"]["id"], str(self.owner.id))

    def test_direct_conversation_requires_another_current_workspace_member(self):
        self.client.force_authenticate(user=self.member)
        self_response = self.client.post(
            "/api/v1/communications/conversations/direct/",
            {
                "workspace_id": str(self.workspace.id),
                "recipient_id": str(self.member.id),
            },
            format="json",
        )
        self.assertEqual(self_response.status_code, 400)
        response = self.client.post(
            "/api/v1/communications/conversations/direct/",
            {
                "workspace_id": str(self.workspace.id),
                "recipient_id": str(self.outsider.id),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            Conversation.objects.filter(
                workspace=self.workspace,
                conversation_type=ConversationType.DIRECT,
            ).exists()
        )
        self.client.force_authenticate(user=self.outsider)
        outsider_response = self.client.post(
            "/api/v1/communications/conversations/direct/",
            {
                "workspace_id": str(self.workspace.id),
                "recipient_id": str(self.owner.id),
            },
            format="json",
        )
        self.assertEqual(outsider_response.status_code, 403)

    def test_direct_message_access_is_limited_to_its_two_participants(self):
        self.client.force_authenticate(user=self.member)
        created = self.client.post(
            "/api/v1/communications/conversations/direct/",
            {
                "workspace_id": str(self.workspace.id),
                "recipient_id": str(self.owner.id),
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        conversation_id = created.data["id"]

        sent = self.client.post(
            f"/api/v1/communications/conversations/{conversation_id}/messages/",
            {"content": "Private message"},
            format="json",
        )
        self.assertEqual(sent.status_code, 201)

        self.client.force_authenticate(user=self.owner)
        opened_by_recipient = self.client.post(
            "/api/v1/communications/conversations/direct/",
            {
                "workspace_id": str(self.workspace.id),
                "recipient_id": str(self.member.id),
            },
            format="json",
        )
        self.assertEqual(opened_by_recipient.status_code, 200)
        self.assertEqual(opened_by_recipient.data["unread_count"], 1)

        self.client.force_authenticate(user=self.outsider)
        denied = self.client.get(
            f"/api/v1/communications/conversations/{conversation_id}/messages/"
        )
        self.assertEqual(denied.status_code, 404)

    def test_direct_conversation_reactivates_pair_after_membership_cleanup(self):
        conversation, _ = CommunicationService.get_or_create_direct_conversation(
            user=self.member,
            workspace_id=self.workspace.id,
            recipient_id=self.owner.id,
        )

        ConversationLifecycleService.remove_workspace_member(
            workspace=self.workspace,
            user=self.member,
        )
        ConversationLifecycleService.add_workspace_member(
            workspace=self.workspace,
            user=self.member,
        )
        self.assertFalse(
            ConversationParticipant.objects.filter(
                conversation=conversation,
                user=self.member,
            ).exists()
        )

        restored, created = CommunicationService.get_or_create_direct_conversation(
            user=self.member,
            workspace_id=self.workspace.id,
            recipient_id=self.owner.id,
        )
        self.assertFalse(created)
        self.assertEqual(restored.id, conversation.id)
        self.assertEqual(
            set(
                ConversationParticipant.objects.filter(
                    conversation=conversation,
                ).values_list("user_id", flat=True)
            ),
            {self.member.id, self.owner.id},
        )

    def test_cursor_pagination_order_and_non_overlapping_pages(self):
        base_time = timezone.now() - timedelta(minutes=60)
        for index in range(55):
            msg = Message.objects.create(
                conversation=self.conversation,
                sender=self.owner,
                content=f"msg-{index}",
            )
            Message.objects.filter(id=msg.id).update(
                created_at=base_time + timedelta(seconds=index)
            )

        self.client.force_authenticate(user=self.member)
        first_page = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/"
        )
        self.assertEqual(first_page.status_code, 200)
        first_results = first_page.data["results"]
        self.assertEqual(len(first_results), 50)
        self.assertEqual(first_results[0]["content"], "msg-54")
        self.assertIsNotNone(first_page.data["next"])

        second_page = self.client.get(first_page.data["next"])
        self.assertEqual(second_page.status_code, 200)
        second_results = second_page.data["results"]
        self.assertEqual(len(second_results), 5)
        self.assertEqual(second_results[-1]["content"], "msg-0")

        first_ids = {item["id"] for item in first_results}
        second_ids = {item["id"] for item in second_results}
        self.assertEqual(len(first_ids & second_ids), 0)

    def test_send_edit_delete_and_outsider_access(self):
        self.client.force_authenticate(user=self.member)
        created = self.client.post(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/",
            {"content": "Hello API"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        message_id = created.data["id"]

        edited = self.client.patch(
            f"/api/v1/communications/messages/{message_id}/",
            {"content": "Hello API edited"},
            format="json",
        )
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.data["content"], "Hello API edited")
        self.assertTrue(edited.data["is_edited"])

        deleted = self.client.delete(
            f"/api/v1/communications/messages/{message_id}/"
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.data["is_deleted"])
        self.assertEqual(deleted.data["content"], "This message was deleted.")

        self.client.force_authenticate(user=self.outsider)
        forbidden_get = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/"
        )
        self.assertEqual(forbidden_get.status_code, 404)

    def test_toggle_reaction_add_remove_and_deleted_rejected(self):
        self.client.force_authenticate(user=self.member)
        created = self.client.post(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/",
            {"content": "React to me"},
            format="json",
        )
        message_id = created.data["id"]

        added = self.client.post(
            f"/api/v1/communications/messages/{message_id}/reactions/",
            {"reaction": "👍"},
            format="json",
        )
        self.assertEqual(added.status_code, 200)
        self.assertEqual(len(added.data["reactions"]), 1)
        self.assertEqual(added.data["reactions"][0]["emoji"], "👍")
        self.assertEqual(added.data["reactions"][0]["count"], 1)
        self.assertIn(str(self.member.id), added.data["reactions"][0]["user_ids"])

        removed = self.client.post(
            f"/api/v1/communications/messages/{message_id}/reactions/",
            {"reaction": "👍"},
            format="json",
        )
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(removed.data["reactions"], [])

        # Outsider cannot react.
        self.client.force_authenticate(user=self.outsider)
        forbidden = self.client.post(
            f"/api/v1/communications/messages/{message_id}/reactions/",
            {"reaction": "👍"},
            format="json",
        )
        self.assertEqual(forbidden.status_code, 404)

        # Cannot react to deleted message.
        self.client.force_authenticate(user=self.member)
        self.client.delete(f"/api/v1/communications/messages/{message_id}/")
        on_deleted = self.client.post(
            f"/api/v1/communications/messages/{message_id}/reactions/",
            {"reaction": "👍"},
            format="json",
        )
        self.assertEqual(on_deleted.status_code, 400)

    def test_pin_unpin_permissions_and_delete_clears_pin(self):
        self.client.force_authenticate(user=self.member)
        created = self.client.post(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/",
            {"content": "Important announcement"},
            format="json",
        )
        message_id = created.data["id"]

        # Regular member cannot pin.
        denied = self.client.post(f"/api/v1/communications/messages/{message_id}/pin/")
        self.assertEqual(denied.status_code, 403)

        # Workspace owner can pin.
        self.client.force_authenticate(user=self.owner)
        pinned = self.client.post(f"/api/v1/communications/messages/{message_id}/pin/")
        self.assertEqual(pinned.status_code, 200)
        self.assertTrue(pinned.data["is_pinned"])
        self.assertIsNotNone(pinned.data["pinned_at"])

        pins_list = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/pins/"
        )
        self.assertEqual(pins_list.status_code, 200)
        self.assertEqual([item["id"] for item in pins_list.data], [message_id])

        # Soft deleting a pinned message automatically clears the pin.
        self.client.delete(f"/api/v1/communications/messages/{message_id}/")
        pins_after_delete = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/pins/"
        )
        self.assertEqual(pins_after_delete.status_code, 200)
        self.assertEqual(pins_after_delete.data, [])

    def test_send_message_with_file_attachment_and_deleted_hides_attachments(self):
        self.client.force_authenticate(user=self.member)
        upload = SimpleUploadedFile(
            "notes.txt",
            b"hello attachment",
            content_type="text/plain",
        )
        created = self.client.post(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/",
            {"content": "", "attachments": [upload]},
            format="multipart",
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(len(created.data["attachments"]), 1)
        self.assertEqual(created.data["attachments"][0]["original_name"], "notes.txt")
        self.assertEqual(created.data["attachments"][0]["file_type"], "DOCUMENT")

        message_id = created.data["id"]
        deleted = self.client.delete(
            f"/api/v1/communications/messages/{message_id}/"
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.data["attachments"], [])

    def test_search_messages_participant_only_and_excludes_deleted(self):
        self.client.force_authenticate(user=self.member)
        self.client.post(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/",
            {"content": "Deploy pipeline green"},
            format="json",
        )
        removed = self.client.post(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/",
            {"content": "Deploy secret draft"},
            format="json",
        )
        self.client.delete(f"/api/v1/communications/messages/{removed.data['id']}/")

        results = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/search/?q=deploy"
        )
        self.assertEqual(results.status_code, 200)
        self.assertEqual(len(results.data), 1)
        self.assertEqual(results.data[0]["content"], "Deploy pipeline green")

        empty = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/search/?q="
        )
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.data, [])

        self.client.force_authenticate(user=self.outsider)
        forbidden = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/messages/search/?q=deploy"
        )
        self.assertEqual(forbidden.status_code, 404)


@override_settings(
    OPENAI_API_KEY="test-provider-key",
    OPENAI_MODEL="test-model",
    OPENAI_BASE_URL="https://provider.test/v1",
    AI_REQUEST_TIMEOUT=1,
)
class AIConversationTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.member = user_model.objects.create_user(
            username="ai-member",
            email="ai-member@example.com",
            password="safe-password-123",
        )
        self.peer = user_model.objects.create_user(
            username="ai-peer",
            email="ai-peer@example.com",
            password="safe-password-123",
        )
        self.outsider = user_model.objects.create_user(
            username="ai-outsider",
            email="ai-outsider@example.com",
            password="safe-password-123",
        )
        self.workspace = Workspace.objects.create(
            owner=self.member,
            name="AI workspace",
            slug="ai-workspace",
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceRole.OWNER,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.peer,
            role=WorkspaceRole.MEMBER,
        )
        self.project = Project.objects.create(
            owner=self.member,
            workspace=self.workspace,
            name="AI-visible project",
        )
        ProjectMember.objects.create(
            project=self.project,
            user=self.member,
            role=ProjectRole.ADMIN,
        )
        self.private_project = Project.objects.create(
            owner=self.peer,
            workspace=self.workspace,
            name="AI-hidden project",
        )
        ProjectMember.objects.create(
            project=self.private_project,
            user=self.peer,
        )
        self.ai_conversation = AIService.create_conversation(
            self.member,
            self.workspace.id,
        )
        self.conversation = ConversationLifecycleService.add_workspace_member(
            workspace=self.workspace,
            user=self.peer,
        )

    def mock_provider(self, content="AI response"):
        response = Mock()
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": content}}]}
        ).encode("utf-8")
        context_manager = MagicMock()
        context_manager.__enter__.return_value = response
        return patch(
            "api.v1.communications.ai_provider.urlopen",
            return_value=context_manager,
        )

    def test_create_and_list_ai_conversations_are_private_and_workspace_scoped(self):
        self.client.force_authenticate(user=self.member)
        created = self.client.post(
            "/api/v1/communications/ai/conversations/",
            {"workspace_id": str(self.workspace.id)},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["workspace"]["id"], str(self.workspace.id))

        listed = self.client.get("/api/v1/communications/ai/conversations/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(
            {item["id"] for item in listed.data},
            {str(self.ai_conversation.id), created.data["id"]},
        )

        self.client.force_authenticate(user=self.peer)
        self.assertEqual(
            self.client.get("/api/v1/communications/ai/conversations/").data,
            [],
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/communications/ai/conversations/{self.ai_conversation.id}/messages/"
            ).status_code,
            404,
        )

        self.client.force_authenticate(user=self.outsider)
        denied = self.client.post(
            "/api/v1/communications/ai/conversations/",
            {"workspace_id": str(self.workspace.id)},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

    def test_ai_message_persists_both_roles_and_uses_only_authorized_workspace_context(self):
        Task.objects.create(
            workspace=self.workspace,
            project=self.project,
            created_by=self.member,
            title="Visible task",
            description="Visible task details",
        )
        Task.objects.create(
            workspace=self.workspace,
            project=self.private_project,
            created_by=self.peer,
            title="Hidden project task",
        )

        self.client.force_authenticate(user=self.member)
        with self.mock_provider("Here is the answer.") as provider:
            response = self.client.post(
                f"/api/v1/communications/ai/conversations/{self.ai_conversation.id}/messages/",
                {"content": "What is in this workspace?"},
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["user_message"]["role"], AIMessageRole.USER)
        self.assertEqual(
            response.data["assistant_message"]["content"],
            "Here is the answer.",
        )
        self.assertEqual(
            list(
                AIMessage.objects
                .filter(conversation=self.ai_conversation)
                .values_list("role", flat=True)
            ),
            [AIMessageRole.USER, AIMessageRole.ASSISTANT],
        )
        provider_messages = json.loads(
            provider.call_args.args[0].data.decode("utf-8")
        )["messages"]
        system_context = provider_messages[0]["content"]
        self.assertIn("AI-visible project", system_context)
        self.assertIn("Visible task", system_context)
        self.assertNotIn("AI-hidden project", system_context)
        self.assertNotIn("Hidden project task", system_context)

    def test_ai_provider_failure_does_not_persist_a_partial_turn(self):
        self.client.force_authenticate(user=self.member)
        with patch(
            "api.v1.communications.ai_provider.urlopen",
            side_effect=TimeoutError(),
        ):
            response = self.client.post(
                f"/api/v1/communications/ai/conversations/{self.ai_conversation.id}/messages/",
                {"content": "Do not lose this question"},
                format="json",
            )

        self.assertEqual(response.status_code, 502)
        self.assertFalse(
            AIMessage.objects.filter(conversation=self.ai_conversation).exists()
        )

    def test_ai_disabled_status_and_regular_chat_endpoints_do_not_expose_ai_history(self):
        self.client.force_authenticate(user=self.member)
        with override_settings(OPENAI_API_KEY=""):
            status_response = self.client.get("/api/v1/communications/ai/status/")
        self.assertEqual(status_response.status_code, 200)
        self.assertFalse(status_response.data["configured"])

        rejected = self.client.post(
            f"/api/v1/communications/conversations/{self.ai_conversation.id}/messages/",
            {"content": "Not a normal chat message"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 404)

    def test_chat_summary_persists_authorized_non_deleted_transcript_summary(self):
        old_message = Message.objects.create(
            conversation=self.conversation,
            sender=self.member,
            content="We decided to use the new API.",
        )
        latest_message = Message.objects.create(
            conversation=self.conversation,
            sender=self.peer,
            content="I will implement it tomorrow.",
        )
        deleted_message = Message.objects.create(
            conversation=self.conversation,
            sender=self.peer,
            content="Deleted secret",
            is_deleted=True,
        )
        base_time = timezone.now()
        Message.objects.filter(id=old_message.id).update(created_at=base_time)
        Message.objects.filter(id=latest_message.id).update(
            created_at=base_time + timedelta(seconds=1)
        )
        Message.objects.filter(id=deleted_message.id).update(
            created_at=base_time + timedelta(seconds=2)
        )

        self.client.force_authenticate(user=self.member)
        with self.mock_provider("Decision: use the new API. Action: implement tomorrow.") as provider:
            response = self.client.post(
                f"/api/v1/communications/conversations/{self.conversation.id}/summaries/",
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["through_message_id"], str(latest_message.id))
        self.assertEqual(
            ConversationSummary.objects.get(id=response.data["id"]).requested_by,
            self.member,
        )
        provider_messages = json.loads(
            provider.call_args.args[0].data.decode("utf-8")
        )["messages"]
        transcript = provider_messages[1]["content"]
        self.assertIn("We decided to use the new API.", transcript)
        self.assertIn("I will implement it tomorrow.", transcript)
        self.assertNotIn("Deleted secret", transcript)

        self.client.force_authenticate(user=self.peer)
        peer_summaries = self.client.get(
            f"/api/v1/communications/conversations/{self.conversation.id}/summaries/"
        )
        self.assertEqual(peer_summaries.status_code, 200)
        self.assertEqual(peer_summaries.data, [])

        self.client.force_authenticate(user=self.outsider)
        denied = self.client.post(
            f"/api/v1/communications/conversations/{self.conversation.id}/summaries/",
            format="json",
        )
        self.assertEqual(denied.status_code, 404)

@override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNEL_LAYERS)
class ChatWebSocketTests(TransactionTestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username="ws-owner",
            email="ws-owner@example.com",
            password="safe-password-123",
        )
        self.member = user_model.objects.create_user(
            username="ws-member",
            email="ws-member@example.com",
            password="safe-password-123",
        )
        self.outsider = user_model.objects.create_user(
            username="ws-outsider",
            email="ws-outsider@example.com",
            password="safe-password-123",
        )
        self.workspace = Workspace.objects.create(
            owner=self.owner,
            name="WS workspace",
            slug="ws-workspace",
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceRole.OWNER,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceRole.MEMBER,
        )
        self.conversation = ConversationLifecycleService.add_workspace_member(
            workspace=self.workspace,
            user=self.member,
        )

    def _cookie_headers(self, user):
        token = str(AccessToken.for_user(user))
        return [(b"cookie", f"access_token={token}".encode("latin1"))]

    async def _receive_until_type(self, communicator, expected_type, max_frames=6):
        for _ in range(max_frames):
            frame = await communicator.receive_json_from()
            if frame.get("type") == expected_type:
                return frame
        raise AssertionError(f"Did not receive frame of type {expected_type!r}")

    def test_unauthenticated_websocket_is_rejected(self):
        async def run():
            communicator = WebsocketCommunicator(_make_ws_app(), "/ws/communications/")
            connected, close_code = await communicator.connect()
            self.assertFalse(connected)
            self.assertEqual(close_code, 4401)

        async_to_sync(run)()

    def test_allowed_frontend_origin_can_upgrade_websocket(self):
        async def run():
            communicator = WebsocketCommunicator(
                _make_origin_validated_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.member)
                + [(b"origin", b"http://localhost:5173")],
            )
            connected, _ = await communicator.connect()
            self.assertTrue(connected)
            snapshot = await communicator.receive_json_from()
            self.assertEqual(snapshot["type"], "presence.snapshot")
            await communicator.disconnect()

        async_to_sync(run)()

    def test_presence_snapshot_and_multi_connection_transitions(self):
        async def run():
            owner_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.owner),
            )
            member_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.member),
            )
            second_member_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.member),
            )

            connected_owner, _ = await owner_ws.connect()
            self.assertTrue(connected_owner)
            self.assertEqual(
                await owner_ws.receive_json_from(),
                {"type": "presence.snapshot", "online_user_ids": []},
            )

            connected_member, _ = await member_ws.connect()
            self.assertTrue(connected_member)
            member_snapshot = await member_ws.receive_json_from()
            self.assertEqual(member_snapshot["type"], "presence.snapshot")
            self.assertEqual(member_snapshot["online_user_ids"], [str(self.owner.id)])
            owner_online = await self._receive_until_type(owner_ws, "presence.updated")
            self.assertEqual(owner_online["user_id"], str(self.member.id))
            self.assertTrue(owner_online["is_online"])

            connected_second_member, _ = await second_member_ws.connect()
            self.assertTrue(connected_second_member)
            second_snapshot = await second_member_ws.receive_json_from()
            self.assertEqual(second_snapshot["online_user_ids"], [str(self.owner.id)])
            self.assertTrue(await owner_ws.receive_nothing())

            await member_ws.disconnect()
            self.assertTrue(await owner_ws.receive_nothing())

            await second_member_ws.disconnect()
            owner_offline = await self._receive_until_type(owner_ws, "presence.updated")
            self.assertEqual(owner_offline["user_id"], str(self.member.id))
            self.assertFalse(owner_offline["is_online"])
            await owner_ws.disconnect()

        async_to_sync(run)()

    def test_message_send_broadcasts_to_participants_and_blocks_outsider(self):
        async def run():
            owner_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.owner),
            )
            member_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.member),
            )
            outsider_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.outsider),
            )

            connected_owner, _ = await owner_ws.connect()
            connected_member, _ = await member_ws.connect()
            connected_outsider, _ = await outsider_ws.connect()
            self.assertTrue(connected_owner and connected_member and connected_outsider)

            # Ping/pong heartbeat works.
            await member_ws.send_json_to({"type": "ping"})
            await self._receive_until_type(member_ws, "pong")

            # Typing indicator reaches authorized peer and blocks outsider.
            await member_ws.send_json_to(
                {
                    "type": "typing.start",
                    "conversation_id": str(self.conversation.id),
                }
            )
            typing_event = await self._receive_until_type(owner_ws, "typing.updated")
            self.assertTrue(typing_event["is_typing"])
            self.assertEqual(typing_event["user"]["id"], str(self.member.id))

            await member_ws.send_json_to(
                {
                    "type": "typing.stop",
                    "conversation_id": str(self.conversation.id),
                }
            )
            typing_stopped = await self._receive_until_type(
                owner_ws,
                "typing.updated",
            )
            self.assertFalse(typing_stopped["is_typing"])

            await outsider_ws.send_json_to(
                {
                    "type": "typing.start",
                    "conversation_id": str(self.conversation.id),
                }
            )
            typing_error = await self._receive_until_type(outsider_ws, "error")
            self.assertEqual(typing_error["action"], "typing.start")

            # Member sends a message; both owner and member receive message.created.
            await member_ws.send_json_to(
                {
                    "type": "message.send",
                    "conversation_id": str(self.conversation.id),
                    "content": "Live hello!",
                }
            )
            owner_event = await self._receive_until_type(owner_ws, "message.created")
            member_event = await self._receive_until_type(member_ws, "message.created")
            self.assertEqual(owner_event["message"]["content"], "Live hello!")
            self.assertEqual(
                owner_event["conversation_id"],
                str(self.conversation.id),
            )
            self.assertEqual(member_event["message"]["content"], "Live hello!")

            # Outsider cannot send into the conversation.
            await outsider_ws.send_json_to(
                {
                    "type": "message.send",
                    "conversation_id": str(self.conversation.id),
                    "content": "Unauthorized!",
                }
            )
            error_event = await self._receive_until_type(outsider_ws, "error")
            self.assertEqual(error_event["action"], "message.send")

            await owner_ws.disconnect()
            await member_ws.disconnect()
            await outsider_ws.disconnect()

        async_to_sync(run)()

    def test_direct_message_websocket_is_limited_to_the_pair(self):
        conversation, _ = CommunicationService.get_or_create_direct_conversation(
            user=self.owner,
            workspace_id=self.workspace.id,
            recipient_id=self.member.id,
        )

        async def run():
            owner_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.owner),
            )
            member_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.member),
            )
            outsider_ws = WebsocketCommunicator(
                _make_ws_app(),
                "/ws/communications/",
                headers=self._cookie_headers(self.outsider),
            )

            connected_owner, _ = await owner_ws.connect()
            connected_member, _ = await member_ws.connect()
            connected_outsider, _ = await outsider_ws.connect()
            self.assertTrue(connected_owner and connected_member and connected_outsider)

            member_snapshot = await self._receive_until_type(
                member_ws,
                "presence.snapshot",
            )
            self.assertEqual(member_snapshot["online_user_ids"], [str(self.owner.id)])
            outsider_snapshot = await self._receive_until_type(
                outsider_ws,
                "presence.snapshot",
            )
            self.assertEqual(outsider_snapshot["online_user_ids"], [])

            await owner_ws.send_json_to(
                {
                    "type": "message.send",
                    "conversation_id": str(conversation.id),
                    "content": "Private live message",
                }
            )
            owner_event = await self._receive_until_type(owner_ws, "message.created")
            member_event = await self._receive_until_type(member_ws, "message.created")
            self.assertEqual(owner_event["message"]["content"], "Private live message")
            self.assertEqual(member_event["message"]["content"], "Private live message")
            self.assertTrue(await outsider_ws.receive_nothing())

            await outsider_ws.send_json_to(
                {
                    "type": "message.send",
                    "conversation_id": str(conversation.id),
                    "content": "Unauthorized",
                }
            )
            error_event = await self._receive_until_type(outsider_ws, "error")
            self.assertEqual(error_event["action"], "message.send")

            await outsider_ws.disconnect()
            await member_ws.disconnect()
            await owner_ws.disconnect()

        async_to_sync(run)()
