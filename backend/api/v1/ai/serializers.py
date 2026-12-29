"""DRF serializers for the Collabrix AI Assistant API."""

from rest_framework import serializers

from apps.communications.models import AIMessage, Conversation
from apps.knowledge.models import KnowledgeDocument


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


class KnowledgeDocumentIngestSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    title = serializers.CharField(max_length=255)
    content_text = serializers.CharField(required=False, allow_blank=True, default="")
    file_id = serializers.UUIDField(required=False, allow_null=True)
    project_id = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        if not (attrs.get("content_text") or "").strip() and not attrs.get("file_id"):
            raise serializers.ValidationError(
                "Either content_text or file_id must be provided."
            )
        return attrs


class KnowledgeDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeDocument
        fields = [
            "id",
            "workspace_id",
            "project_id",
            "source_file_id",
            "title",
            "status",
            "chunk_count",
            "embedding_model",
            "created_at",
        ]


class KnowledgeSearchSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    query = serializers.CharField(max_length=1000)
    top_k = serializers.IntegerField(required=False, default=5, min_value=1, max_value=20)
    project_id = serializers.UUIDField(required=False, allow_null=True)


class WorkspaceIntelligenceSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    project_id = serializers.UUIDField(required=False, allow_null=True)
    include_ai_narrative = serializers.BooleanField(required=False, default=True)


