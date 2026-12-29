"""DRF serializers for the Collabrix AI Assistant API."""

from rest_framework import serializers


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
