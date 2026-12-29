from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings

from api.v1.communications.consumers import ChatConsumer
from api.v1.notifications.services import NotificationService
from apps.accounts.models import UserSettingsModel
from apps.notifications.models import Notification
from apps.tasks.models import Task
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole

User = get_user_model()

IN_MEMORY_CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}


@override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNEL_LAYERS)
class NotificationRealtimeAndPreferencesTests(TransactionTestCase):
    async def test_preferences_grouping_and_multi_session_sync(self):
        actor = await sync_to_async(User.objects.create_user)(
            username="notif_actor", email="notif_actor@example.com", password="pw"
        )
        recipient = await sync_to_async(User.objects.create_user)(
            username="notif_recip", email="notif_recip@example.com", password="pw"
        )
        ws = await sync_to_async(Workspace.objects.create)(
            owner=actor, name="Notif WS", slug="notif-ws"
        )
        await sync_to_async(WorkspaceMember.objects.create)(
            workspace=ws, user=actor, role=WorkspaceRole.OWNER
        )
        await sync_to_async(WorkspaceMember.objects.create)(
            workspace=ws, user=recipient, role=WorkspaceRole.MEMBER
        )
        task = await sync_to_async(Task.objects.create)(
            workspace=ws, created_by=actor, title="Test Task"
        )

        # Open 2 concurrent WebSocket sessions for recipient
        s1 = WebsocketCommunicator(ChatConsumer.as_asgi(), "/ws/communications/")
        s1.scope["user"] = recipient
        ok1, _ = await s1.connect()
        self.assertTrue(ok1)
        await s1.receive_json_from(timeout=2)

        s2 = WebsocketCommunicator(ChatConsumer.as_asgi(), "/ws/communications/")
        s2.scope["user"] = recipient
        ok2, _ = await s2.connect()
        self.assertTrue(ok2)
        await s2.receive_json_from(timeout=2)

        # 1st assignment -> creates notification and delivers to both sessions
        notif = await sync_to_async(NotificationService.task_assigned)(
            actor=actor, recipient=recipient, workspace=ws, task=task
        )
        ev1 = await s1.receive_json_from(timeout=2)
        ev2 = await s2.receive_json_from(timeout=2)
        self.assertEqual(ev1["type"], "notification.created")
        self.assertEqual(ev2["type"], "notification.created")

        # 2nd assignment for same task within 10m -> grouped into same notification
        await sync_to_async(NotificationService.task_assigned)(
            actor=actor, recipient=recipient, workspace=ws, task=task
        )
        count = await sync_to_async(
            Notification.objects.filter(recipient=recipient).count
        )()
        self.assertEqual(count, 1)
        ev_grouped = await s1.receive_json_from(timeout=2)
        await s2.receive_json_from(timeout=2)
        self.assertEqual(ev_grouped["type"], "notification.updated")
        self.assertTrue(ev_grouped["data"]["grouped"])

        # Mark read -> synchronizes across both sessions
        await sync_to_async(NotificationService.mark_as_read)(
            user=recipient, notification_id=notif.id
        )
        ev_read_1 = await s1.receive_json_from(timeout=2)
        ev_read_2 = await s2.receive_json_from(timeout=2)
        self.assertEqual(ev_read_1["type"], "notification.updated")
        self.assertEqual(ev_read_2["type"], "notification.updated")
        self.assertTrue(ev_read_2["data"]["is_read"])

        # Preference enforcement: disabling inapp_tasks suppresses new task notifications
        await sync_to_async(UserSettingsModel.objects.create)(
            user=recipient, inapp_tasks=False
        )
        task2 = await sync_to_async(Task.objects.create)(
            workspace=ws, created_by=actor, title="Suppressed Task"
        )
        suppressed = await sync_to_async(NotificationService.task_assigned)(
            actor=actor, recipient=recipient, workspace=ws, task=task2
        )
        self.assertIsNone(suppressed)
        self.assertTrue(await s1.receive_nothing(timeout=0.2))

        await s1.disconnect()
        await s2.disconnect()
