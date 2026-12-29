from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from rest_framework.exceptions import APIException

from .realtime import (
    broadcast_presence_event,
    broadcast_typing_event,
    get_peer_user_ids,
    user_group_name,
)
from .serializers import (
    CreateMessageSerializer,
    ReactionToggleSerializer,
    UpdateMessageSerializer,
)
from .services import ChatPresenceService, CommunicationService


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """
    Authenticated user-scoped WebSocket consumer for Collabrix chat.

    All inbound mutations delegate directly to `CommunicationService` so
    authorization, membership checks, and validation are identical to REST.
    """

    @database_sync_to_async
    def _get_peer_ids(self):
        return get_peer_user_ids(self.user.id)

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            await self.close(code=4401)
            return

        self.user = user
        self.group_name = user_group_name(user.id)
        self.presence_connection_id, should_broadcast_online = (
            await database_sync_to_async(ChatPresenceService.register_connection)(
                user.id
            )
        )

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        peer_ids = await self._get_peer_ids()
        online_peer_ids = await database_sync_to_async(
            ChatPresenceService.online_user_ids
        )(peer_ids)
        await self.send_json(
            {
                "type": "presence.snapshot",
                "online_user_ids": [str(user_id) for user_id in online_peer_ids],
            }
        )
        if should_broadcast_online and peer_ids:
            await database_sync_to_async(broadcast_presence_event)(
                user.id, peer_ids, True
            )

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

        if hasattr(self, "presence_connection_id"):
            should_broadcast_offline = await database_sync_to_async(
                ChatPresenceService.unregister_connection
            )(self.user.id, self.presence_connection_id)
            if should_broadcast_offline:
                peer_ids = await self._get_peer_ids()
                if peer_ids:
                    await database_sync_to_async(broadcast_presence_event)(
                        self.user.id, peer_ids, False
                    )

    async def receive_json(self, content, **kwargs):
        if not isinstance(content, dict):
            await self.send_json({"type": "error", "detail": "Invalid message payload."})
            return

        action = content.get("type")

        if action == "ping":
            await database_sync_to_async(ChatPresenceService.refresh_connection)(
                self.user.id,
                self.presence_connection_id,
            )
            peer_ids = await self._get_peer_ids()
            if peer_ids:
                await database_sync_to_async(broadcast_presence_event)(
                    self.user.id, peer_ids, True
                )
            await self.send_json({"type": "pong"})
            return

        try:
            if action == "message.send":
                await self._handle_send(content)
            elif action == "message.edit":
                await self._handle_edit(content)
            elif action == "message.delete":
                await self._handle_delete(content)
            elif action == "message.pin":
                await self._handle_toggle_pin(content)
            elif action == "reaction.toggle":
                await self._handle_toggle_reaction(content)
            elif action == "typing.start":
                await self._handle_typing(content, True)
            elif action == "typing.stop":
                await self._handle_typing(content, False)
            elif action == "conversation.read":
                await self._handle_mark_read(content)
            else:
                await self.send_json(
                    {"type": "error", "action": action, "detail": "Unknown action."}
                )
        except APIException as exc:
            await self.send_json(
                {
                    "type": "error",
                    "action": action,
                    "detail": exc.detail,
                }
            )
        except Exception:
            await self.send_json(
                {
                    "type": "error",
                    "action": action,
                    "detail": "Unable to process request.",
                }
            )

    @database_sync_to_async
    def _handle_send_sync(self, conversation_id, raw_content):
        serializer = CreateMessageSerializer(data={"content": raw_content})
        serializer.is_valid(raise_exception=True)
        CommunicationService.create_message(
            user=self.user,
            conversation_id=conversation_id,
            content=serializer.validated_data["content"],
        )

    async def _handle_send(self, content):
        conversation_id = content.get("conversation_id")
        if not conversation_id:
            await self.send_json(
                {
                    "type": "error",
                    "action": "message.send",
                    "detail": "conversation_id is required.",
                }
            )
            return
        await self._handle_send_sync(conversation_id, content.get("content", ""))

    @database_sync_to_async
    def _handle_edit_sync(self, message_id, raw_content):
        serializer = UpdateMessageSerializer(data={"content": raw_content})
        serializer.is_valid(raise_exception=True)
        CommunicationService.update_message(
            user=self.user,
            message_id=message_id,
            content=serializer.validated_data["content"],
        )

    async def _handle_edit(self, content):
        message_id = content.get("message_id")
        if not message_id:
            await self.send_json(
                {
                    "type": "error",
                    "action": "message.edit",
                    "detail": "message_id is required.",
                }
            )
            return
        await self._handle_edit_sync(message_id, content.get("content", ""))

    @database_sync_to_async
    def _handle_delete_sync(self, message_id):
        CommunicationService.delete_message(user=self.user, message_id=message_id)

    async def _handle_delete(self, content):
        message_id = content.get("message_id")
        if not message_id:
            await self.send_json(
                {
                    "type": "error",
                    "action": "message.delete",
                    "detail": "message_id is required.",
                }
            )
            return
        await self._handle_delete_sync(message_id)

    @database_sync_to_async
    def _handle_toggle_pin_sync(self, message_id):
        CommunicationService.toggle_pin_message(
            user=self.user,
            message_id=message_id,
        )

    async def _handle_toggle_pin(self, content):
        message_id = content.get("message_id")
        if not message_id:
            await self.send_json(
                {
                    "type": "error",
                    "action": "message.pin",
                    "detail": "message_id is required.",
                }
            )
            return
        await self._handle_toggle_pin_sync(message_id)

    @database_sync_to_async
    def _handle_toggle_reaction_sync(self, message_id, reaction):
        serializer = ReactionToggleSerializer(data={"reaction": reaction})
        serializer.is_valid(raise_exception=True)
        CommunicationService.toggle_reaction(
            user=self.user,
            message_id=message_id,
            reaction=serializer.validated_data["reaction"],
        )

    async def _handle_toggle_reaction(self, content):
        message_id = content.get("message_id")
        if not message_id:
            await self.send_json(
                {
                    "type": "error",
                    "action": "reaction.toggle",
                    "detail": "message_id is required.",
                }
            )
            return
        await self._handle_toggle_reaction_sync(message_id, content.get("reaction", ""))

    @database_sync_to_async
    def _handle_typing_sync(self, conversation_id, is_typing):
        participant = CommunicationService._get_participant(self.user, conversation_id)
        broadcast_typing_event(participant.conversation, self.user, is_typing)

    async def _handle_typing(self, content, is_typing):
        conversation_id = content.get("conversation_id")
        if not conversation_id:
            await self.send_json(
                {
                    "type": "error",
                    "action": "typing.start" if is_typing else "typing.stop",
                    "detail": "conversation_id is required.",
                }
            )
            return
        await self._handle_typing_sync(conversation_id, is_typing)

    @database_sync_to_async
    def _handle_mark_read_sync(self, conversation_id):
        return CommunicationService.mark_conversation_read(
            user=self.user,
            conversation_id=conversation_id,
        )

    async def _handle_mark_read(self, content):
        conversation_id = content.get("conversation_id")
        if not conversation_id:
            await self.send_json(
                {
                    "type": "error",
                    "action": "conversation.read",
                    "detail": "conversation_id is required.",
                }
            )
            return
        result = await self._handle_mark_read_sync(conversation_id)
        await self.send_json({"type": "conversation.read", **result})

    async def chat_event(self, event):
        await self.send_json(event["payload"])

    async def workspace_event(self, event):
        await self.send_json(event["payload"])
