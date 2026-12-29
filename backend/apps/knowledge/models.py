from django.db import models

from apps.accounts.models import UserModel
from apps.files.models import File
from apps.projects.models import Project
from apps.workspaces.models import Workspace
from common.utils.models import TimeStampedModel, UUIDModel


class KnowledgeDocumentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    INDEXED = "INDEXED", "Indexed"
    FAILED = "FAILED", "Failed"


class KnowledgeDocument(UUIDModel, TimeStampedModel):
    """Represents an indexed knowledge document linked to workspace/project and optional File."""

    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.CASCADE,
        related_name="knowledge_documents",
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="knowledge_documents",
    )
    source_file = models.ForeignKey(
        File,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="knowledge_documents",
    )
    uploaded_by = models.ForeignKey(
        UserModel,
        on_delete=models.CASCADE,
        related_name="knowledge_documents",
    )
    title = models.CharField(max_length=255)
    content_text = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=KnowledgeDocumentStatus.choices,
        default=KnowledgeDocumentStatus.PENDING,
    )
    chunk_count = models.PositiveIntegerField(default=0)
    embedding_model = models.CharField(max_length=120, blank=True, default="")

    class Meta:
        indexes = [
            models.Index(fields=["workspace", "-created_at"], name="know_doc_ws_created_idx"),
            models.Index(fields=["workspace", "project"], name="know_doc_ws_proj_idx"),
        ]

    def __str__(self):
        return f"{self.title} ({self.workspace.name})"


class DocumentChunk(UUIDModel, TimeStampedModel):
    """Chunked text segment with its stored embedding vector."""

    document = models.ForeignKey(
        KnowledgeDocument,
        on_delete=models.CASCADE,
        related_name="chunks",
    )
    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.CASCADE,
        related_name="knowledge_chunks",
    )
    chunk_index = models.PositiveIntegerField()
    content = models.TextField()
    token_estimate = models.PositiveIntegerField(default=0)
    embedding = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["document", "chunk_index"],
                name="unique_document_chunk_index",
            ),
        ]
        indexes = [
            models.Index(fields=["workspace", "document"], name="know_chunk_ws_doc_idx"),
        ]

    def __str__(self):
        return f"{self.document.title} [chunk {self.chunk_index}]"
