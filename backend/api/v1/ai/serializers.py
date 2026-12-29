"""DRF serializers for the Collabrix AI Assistant API."""

from rest_framework import serializers

from apps.communications.models import AIMessage, Conversation


class AIChatRequestSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    prompt = serializers.CharField(max_length=2000)
    project_id = serializers.UUIDField(required=False, allow_null=True)
    task_id = serializers.UUIDField(required=False, allow_null=True)
    conversation_id = serializers.UUIDField(required=False, allow_null=True)
    prompt_version = serializers.CharField(
        max_length=20, required=False, allow_null=True, allow_blank=True
    )

    def validate_prompt(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Prompt cannot be empty.")
        return cleaned


class AIConversationCreateSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    title = serializers.CharField(
        max_length=32, required=False, allow_blank=True, allow_null=True
    )


class AIConversationSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="name")

    class Meta:
        model = Conversation
        fields = ["id", "workspace_id", "title", "created_at", "updated_at"]


class AIMessageSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = AIMessage
        fields = ["id", "role", "content", "created_at"]

    def get_role(self, obj) -> str:
        return obj.role.lower()

