"""Vector similarity search and permission-aware RAG chunk retrieval."""

import math
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import connection
from django.db.models import Q

from apps.knowledge.models import DocumentChunk, KnowledgeDocumentStatus
from apps.workspaces.models import WorkspaceMember, WorkspaceSetting
from .embeddings import EmbeddingService


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorRetriever:
    """Retrieves top-k authorized document chunks using pgvector or cosine fallback."""

    def __init__(self, embedding_service: EmbeddingService | None = None):
        self.embedding_service = embedding_service or EmbeddingService()

    def search(
        self,
        *,
        user_id: UUID,
        workspace_id: UUID,
        query: str,
        top_k: int = 5,
        project_id: UUID | None = None,
    ) -> list[dict[str, Any]]:
        if not self._is_authorized(user_id, workspace_id):
            return []

        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return []

        query_vector = self.embedding_service.embed_query(cleaned_query)
        limit = max(1, min(20, int(top_k)))

        if getattr(settings, "USE_PGVECTOR", False) and connection.vendor == "postgresql":
            return self._search_pgvector(
                workspace_id=workspace_id,
                query_vector=query_vector,
                top_k=limit,
                project_id=project_id,
            )

        return self._search_in_process(
            workspace_id=workspace_id,
            query_vector=query_vector,
            top_k=limit,
            project_id=project_id,
        )

    @staticmethod
    def _is_authorized(user_id: UUID, workspace_id: UUID) -> bool:
        if not WorkspaceMember.objects.filter(
            workspace_id=workspace_id, user_id=user_id
        ).exists():
            return False

        ws_setting = (
            WorkspaceSetting.objects
            .filter(workspace_id=workspace_id)
            .only("ai_enabled", "ai_file_access_enabled")
            .first()
        )
        if ws_setting is not None:
            if not ws_setting.ai_enabled or not ws_setting.ai_file_access_enabled:
                return False
        return True

    @staticmethod
    def _search_in_process(
        *,
        workspace_id: UUID,
        query_vector: list[float],
        top_k: int,
        project_id: UUID | None,
    ) -> list[dict[str, Any]]:
        qs = (
            DocumentChunk.objects
            .select_related("document")
            .filter(
                workspace_id=workspace_id,
                document__status=KnowledgeDocumentStatus.INDEXED,
            )
            .filter(
                Q(document__project__isnull=True)
                | Q(document__project__is_deleted=False)
            )
            .only(
                "id",
                "chunk_index",
                "content",
                "embedding",
                "document__id",
                "document__title",
                "document__project_id",
            )
        )
        if project_id is not None:
            qs = qs.filter(document__project_id=project_id)

        scored: list[tuple[float, DocumentChunk]] = []
        for chunk in qs:
            score = cosine_similarity(query_vector, chunk.embedding)
            scored.append((score, chunk))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            {
                "chunk_id": str(chunk.id),
                "document_id": str(chunk.document.id),
                "document_title": chunk.document.title,
                "project_id": (
                    str(chunk.document.project_id) if chunk.document.project_id else None
                ),
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "score": round(score, 6),
            }
            for score, chunk in scored[:top_k]
        ]

    @staticmethod
    def _search_pgvector(
        *,
        workspace_id: UUID,
        query_vector: list[float],
        top_k: int,
        project_id: UUID | None,
    ) -> list[dict[str, Any]]:
        vector_literal = "[" + ",".join(str(float(x)) for x in query_vector) + "]"
        project_clause = "AND d.project_id = %s" if project_id is not None else ""
        params: list[Any] = [vector_literal, str(workspace_id)]
        if project_id is not None:
            params.append(str(project_id))
        params.extend([vector_literal, top_k])

        sql = f"""
            SELECT c.id, c.document_id, d.title, d.project_id, c.chunk_index, c.content,
                   1 - (c.embedding::vector <=> %s::vector) AS score
            FROM knowledge_documentchunk c
            INNER JOIN knowledge_knowledgedocument d ON d.id = c.document_id
            LEFT JOIN projects_project p ON p.id = d.project_id
            WHERE c.workspace_id = %s
              AND d.status = 'INDEXED'
              AND (d.project_id IS NULL OR p.is_deleted = FALSE)
              {project_clause}
            ORDER BY c.embedding::vector <=> %s::vector ASC
            LIMIT %s
        """
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        return [
            {
                "chunk_id": str(row[0]),
                "document_id": str(row[1]),
                "document_title": row[2],
                "project_id": str(row[3]) if row[3] else None,
                "chunk_index": row[4],
                "content": row[5],
                "score": round(float(row[6]), 6),
            }
            for row in rows
        ]
