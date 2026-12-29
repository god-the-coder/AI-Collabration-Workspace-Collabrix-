from rest_framework import serializers

from apps.audit.models import EventLog
from apps.accounts.models import UserModel


class ActorSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()
    initials = serializers.SerializerMethodField()

    class Meta:
        model = UserModel
        fields = [
            "id",
            "username",
            "avatar",
            "initials",
        ]

    def get_avatar(self, obj):
        if obj.avatar:
            return obj.avatar.file.url
        return None

    def get_initials(self, obj):
        first = obj.first_name[:1].upper() if obj.first_name else ""
        last = obj.last_name[:1].upper() if obj.last_name else ""

        if first or last:
            return f"{first}{last}"

        return obj.username[:2].upper() if obj.username else ""


class EventLogSerializer(serializers.ModelSerializer):
    actor = ActorSerializer(read_only=True)
    workspace_id = serializers.UUIDField(read_only=True)
    project_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = EventLog
        fields = [
            "id",
            "actor",
            "event_type",
            "title",
            "description",
            "resource_type",
            "resource_id",
            "metadata",
            "workspace_id",
            "project_id",
            "created_at",
        ]
