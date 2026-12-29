"""Document ingestion, text cleaning, and semantic-friendly chunking."""

import re
from uuid import UUID

from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.files.models import File
from apps.knowledge.models import (
    DocumentChunk,
    KnowledgeDocument,
    KnowledgeDocumentStatus,
)
from apps.projects.models import Project
from apps.workspaces.models import Workspace, WorkspaceMember
from .embeddings import EmbeddingService


class TextCleaner:
    """Normalizes raw extracted text before chunking."""

    @staticmethod
    def clean(text: str) -> str:
        if not text:
            return ""
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        normalized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", normalized)
        normalized = re.sub(r"[ \t]+", " ", normalized)
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        return normalized.strip()


class TextChunker:
    """Splits cleaned text into overlapping chunks respecting natural boundaries."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 80):
        self.chunk_size = max(100, int(chunk_size))
        self.chunk_overlap = max(0, min(int(chunk_overlap), self.chunk_size // 2))

    def split(self, text: str) -> list[str]:
        cleaned = TextCleaner.clean(text)
        if not cleaned:
            return []
        if len(cleaned) <= self.chunk_size:
            return [cleaned]

        chunks: list[str] = []
        start = 0
        total = len(cleaned)

        while start < total:
            end = min(total, start + self.chunk_size)
            if end < total:
                split_at = self._find_split_boundary(cleaned, start, end)
                if split_at > start:
                    end = split_at

            chunk = cleaned[start:end].strip()
            if chunk:
                chunks.append(chunk)

            if end >= total:
                break
            next_start = max(start + 1, end - self.chunk_overlap)
            start = next_start

        return chunks

    @staticmethod
    def _find_split_boundary(text: str, start: int, end: int) -> int:
        min_pos = start + (end - start) // 2
        for sep in ("\n\n", "\n", ". ", " "):
            idx = text.rfind(sep, min_pos, end)
            if idx != -1:
                return idx + len(sep)
        return end


class DocumentIngestionService:
    """Extracts text from workspace files or raw content, chunks, and embeds."""

    def __init__(
        self,
        *,
        chunker: TextChunker | None = None,
        embedding_service: EmbeddingService | None = None,
    ):
        self.chunker = chunker or TextChunker()
        self.embedding_service = embedding_service or EmbeddingService()

    def ingest(
        self,
        *,
        user_id: UUID,
        workspace_id: UUID,
        title: str,
        content_text: str | None = None,
        file_id: UUID | None = None,
        project_id: UUID | None = None,
    ) -> KnowledgeDocument:
        if not Workspace.objects.filter(id=workspace_id).exists():
            raise NotFound("Workspace not found.")
        if not WorkspaceMember.objects.filter(workspace_id=workspace_id, user_id=user_id).exists():
            raise PermissionDenied("You are not a member of this workspace.")

        project = None
        if project_id is not None:
            project = Project.objects.filter(
                id=project_id, workspace_id=workspace_id, is_deleted=False
            ).first()
            if project is None:
                raise NotFound("Project not found in this workspace.")

        source_file = None
        extracted_text = content_text or ""
        if file_id is not None:
            source_file = File.objects.filter(id=file_id, workspace_id=workspace_id).first()
            if source_file is None:
                raise NotFound("Source file not found in this workspace.")
            if not extracted_text:
                extracted_text = self._extract_text_from_file(source_file)

        cleaned_text = TextCleaner.clean(extracted_text)
        if not cleaned_text:
            raise ValidationError("Document contains no extractable text.")

        chunks = self.chunker.split(cleaned_text)
        vectors = self.embedding_service.embed_documents(chunks)

        with transaction.atomic():
            doc = KnowledgeDocument.objects.create(
                workspace_id=workspace_id,
                project=project,
                source_file=source_file,
                uploaded_by_id=user_id,
                title=title.strip()[:255],
                content_text=cleaned_text,
                status=KnowledgeDocumentStatus.INDEXED,
                chunk_count=len(chunks),
                embedding_model=self.embedding_service.model_name,
            )
            chunk_objs = [
                DocumentChunk(
                    document=doc,
                    workspace_id=workspace_id,
                    chunk_index=idx,
                    content=chunk_text,
                    token_estimate=max(1, len(chunk_text) // 4),
                    embedding=vectors[idx],
                )
                for idx, chunk_text in enumerate(chunks)
            ]
            DocumentChunk.objects.bulk_create(chunk_objs)

        return doc

    @staticmethod
    def _extract_text_from_file(source_file: File) -> str:
        try:
            with source_file.file.open("rb") as fh:
                raw_bytes = fh.read()
            return raw_bytes.decode("utf-8", errors="replace")
        except Exception as exc:
            raise ValidationError("Unable to extract text from source file.") from exc
