from rest_framework import serializers

from apps.accounts.models import UserModel
from apps.communications.models import (
    AIMessage,
    Conversation,
    ConversationSummary,
    Message,
    MessageReaction,
)
from apps.files.models import AttachmentResourceType, FileAttach
from apps.projects.models import Project
from apps.workspaces.models import Workspace


class ChatUserSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()
    initials = serializers.SerializerMethodField()

    class Meta:
        model = UserModel
        fields = ["id", "username", "avatar", "initials"]

    def get_avatar(self, obj):
        return obj.avatar.file.url if obj.avatar else None

    def get_initials(self, obj):
        initials = f"{obj.first_name[:1]}{obj.last_name[:1]}".upper()
        return initials or obj.username[:2].upper()


class ChatWorkspaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ["id", "name"]


class ChatProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ["id", "name"]


class MessageSerializer(serializers.ModelSerializer):
    sender = ChatUserSerializer(read_only=True)
    content = serializers.SerializerMethodField()
    deleted_by_id = serializers.UUIDField(read_only=True)
    pinned_by_id = serializers.UUIDField(read_only=True)
    reactions = serializers.SerializerMethodField()
    mentions = serializers.SerializerMethodField()
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation_id",
            "sender",
            "content",
            "is_edited",
            "edited_at",
            "is_pinned",
            "pinned_at",
            "pinned_by_id",
            "is_deleted",
            "deleted_by_id",
            "deleted_at",
            "reactions",
            "mentions",
            "attachments",
            "created_at",
            "updated_at",
        ]

    def get_content(self, obj):
        return "This message was deleted." if obj.is_deleted else obj.content

    def get_reactions(self, obj):
        if obj.is_deleted:
            return []
        grouped = {}
        for item in obj.message_reactions.all():
            bucket = grouped.setdefault(
                item.reaction,
                {"emoji": item.reaction, "count": 0, "user_ids": []},
            )
            bucket["count"] += 1
            bucket["user_ids"].append(str(item.user_id))
        return list(grouped.values())

    def get_mentions(self, obj):
        if obj.is_deleted:
            return []
        return [
            {
                "id": str(item.mention_user_id),
                "username": item.mention_user.username,
            }
            for item in obj.message_mentions.all()
        ]

    def get_attachments(self, obj):
        if obj.is_deleted:
            return []
        files = getattr(obj, "attached_files", None)
        if files is None:
            links = (
                FileAttach.objects
                .filter(
                    resource_type=AttachmentResourceType.MESSAGE,
                    resource_id=obj.id,
                    file__is_deleted=False,
                )
                .select_related("file")
                .order_by("created_at")
            )
            files = [link.file for link in links]
        return [
            {
                "id": str(file_obj.id),
                "original_name": file_obj.original_name,
                "url": file_obj.file.url if file_obj.file else None,
                "mime_type": file_obj.mime_type,
                "file_type": file_obj.file_type,
                "extension": file_obj.extension,
                "file_size": file_obj.file_size,
            }
            for file_obj in files
        ]


class ConversationListSerializer(serializers.ModelSerializer):
    workspace = ChatWorkspaceSerializer(read_only=True)
    project = ChatProjectSerializer(read_only=True, allow_null=True)
    direct_user = ChatUserSerializer(read_only=True, allow_null=True)
    latest_message = serializers.SerializerMethodField()
    unread_count = serializers.IntegerField(read_only=True)
    can_moderate = serializers.BooleanField(read_only=True)

    class Meta:
        model = Conversation
        fields = [
            "id",
            "name",
            "conversation_type",
            "workspace",
            "project",
            "direct_user",
            "latest_message",
            "unread_count",
            "can_moderate",
            "created_at",
            "updated_at",
        ]

    def get_latest_message(self, obj):
        message = getattr(obj, "latest_message", None)
        return MessageSerializer(message).data if message else None


class AIMessageSerializer(serializers.ModelSerializer):
    sender = ChatUserSerializer(read_only=True, allow_null=True)

    class Meta:
        model = AIMessage
        fields = ["id", "role", "sender", "content", "created_at"]


class AIConversationSerializer(serializers.ModelSerializer):
    workspace = ChatWorkspaceSerializer(read_only=True)
    latest_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "name", "workspace", "latest_message", "created_at", "updated_at"]

    def get_latest_message(self, obj):
        messages = getattr(obj, "latest_ai_messages", None)
        if messages is None:
            message = obj.ai_messages.order_by("-created_at", "-id").first()
        else:
            message = messages[0] if messages else None
        return AIMessageSerializer(message).data if message else None


class ConversationSummarySerializer(serializers.ModelSerializer):
    through_message_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = ConversationSummary
        fields = ["id", "content", "through_message_id", "created_at"]


class CreateAIConversationSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()


class CreateAIMessageSerializer(serializers.Serializer):
    content = serializers.CharField(
        max_length=4000,
        allow_blank=False,
        trim_whitespace=True,
    )


class CreateDirectConversationSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    recipient_id = serializers.UUIDField()


class CreateMessageSerializer(serializers.Serializer):
    content = serializers.CharField(
        max_length=4000,
        allow_blank=True,
        required=False,
        default="",
        trim_whitespace=True,
    )


class UpdateMessageSerializer(serializers.Serializer):
    content = serializers.CharField(
        max_length=4000,
        allow_blank=False,
        trim_whitespace=True,
    )


class ReactionToggleSerializer(serializers.Serializer):
    reaction = serializers.CharField(
        max_length=10,
        allow_blank=False,
        trim_whitespace=True,
    )
