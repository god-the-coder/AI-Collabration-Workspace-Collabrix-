from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings

from api.v1.communications.consumers import ChatConsumer
from api.v1.tasks.services import TaskActionService, TaskCommentService, TaskService
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole

User = get_user_model()

IN_MEMORY_CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}


@override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNEL_LAYERS)
class MultiClientRealtimeSyncTests(TransactionTestCase):
    async def test_multi_user_task_and_comment_sync_with_workspace_isolation(self):
        user_a = await sync_to_async(User.objects.create_user)(
            username="rt_alice", email="rt_alice@example.com", password="pw"
        )
        user_b = await sync_to_async(User.objects.create_user)(
            username="rt_bob", email="rt_bob@example.com", password="pw"
        )
        user_c = await sync_to_async(User.objects.create_user)(
            username="rt_outsider", email="rt_outsider@example.com", password="pw"
        )

        ws = await sync_to_async(Workspace.objects.create)(
            owner=user_a, name="Realtime Eng", slug="realtime-eng"
        )
        await sync_to_async(WorkspaceMember.objects.create)(
            workspace=ws, user=user_a, role=WorkspaceRole.OWNER
        )
        await sync_to_async(WorkspaceMember.objects.create)(
            workspace=ws, user=user_b, role=WorkspaceRole.MEMBER
        )

        comm_b = WebsocketCommunicator(ChatConsumer.as_asgi(), "/ws/communications/")
        comm_b.scope["user"] = user_b
        connected_b, _ = await comm_b.connect()
        self.assertTrue(connected_b)
        snapshot_b = await comm_b.receive_json_from(timeout=2)
        self.assertEqual(snapshot_b["type"], "presence.snapshot")

        comm_c = WebsocketCommunicator(ChatConsumer.as_asgi(), "/ws/communications/")
        comm_c.scope["user"] = user_c
        connected_c, _ = await comm_c.connect()
        self.assertTrue(connected_c)
        snapshot_c = await comm_c.receive_json_from(timeout=2)
        self.assertEqual(snapshot_c["type"], "presence.snapshot")

        # User A creates a task -> User B receives task.created, User C receives nothing
        task = await sync_to_async(TaskService.create_task)(
            user=user_a,
            workspace=ws,
            validated_data={"title": "Sync WebSocket task", "priority": "HIGH"},
        )
        ev_created = await comm_b.receive_json_from(timeout=2)
        self.assertEqual(ev_created["type"], "task.created")
        self.assertTrue(ev_created.get("event_id"))
        self.assertTrue(ev_created.get("timestamp"))
        self.assertEqual(ev_created["data"]["task_id"], str(task.id))
        self.assertTrue(await comm_c.receive_nothing(timeout=0.2))

        # User A updates task -> User B receives task.updated
        await sync_to_async(TaskActionService.update_task)(
            user=user_a,
            task_id=task.id,
            validated_data={"status": "IN_PROGRESS"},
        )
        ev_updated = await comm_b.receive_json_from(timeout=2)
        self.assertEqual(ev_updated["type"], "task.updated")
        self.assertEqual(ev_updated["data"]["status"], "IN_PROGRESS")

        # User A adds comment -> User B receives comment.created
        comment = await sync_to_async(TaskCommentService.create_comment)(
            user=user_a,
            task_id=task.id,
            content="Looks good!",
        )
        ev_comment = await comm_b.receive_json_from(timeout=2)
        self.assertEqual(ev_comment["type"], "comment.created")
        self.assertEqual(ev_comment["data"]["comment_id"], str(comment.id))
        self.assertTrue(await comm_c.receive_nothing(timeout=0.2))

        await comm_b.disconnect()
        await comm_c.disconnect()
