"""Hybrid retrieval combining permission-filtered SQL context and RAG chunks."""

from dataclasses import dataclass, field
from typing import Any

from api.v1.ai.context.engine import ContextEngine, ContextScope
from api.v1.ai.exceptions import AIError
from api.v1.ai.rag.retriever import VectorRetriever


@dataclass(frozen=True)
class SourceReference:
    """Grounded citation pointing back to an authorized Collabrix record."""

    source_type: str
    id: str
    title: str
    snippet: str
    score: float


@dataclass
class HybridRetrievalResult:
    """Combined structured context, ranked document chunks, and source references."""

    context: dict[str, Any]
    document_chunks: list[dict[str, Any]] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)


class HybridRetriever:
    """Coordinates SQL ContextEngine + semantic VectorRetriever with relevance ranking."""

    def __init__(
        self,
        *,
        context_engine: ContextEngine | None = None,
        vector_retriever: VectorRetriever | None = None,
        min_semantic_score: float = 0.15,
    ):
        self.context_engine = context_engine or ContextEngine()
        self.vector_retriever = vector_retriever or VectorRetriever()
        self.min_semantic_score = float(min_semantic_score)

    def retrieve(
        self,
        scope: ContextScope,
        query: str,
        *,
        top_k_docs: int = 4,
    ) -> HybridRetrievalResult:
        structured_context = self.context_engine.build_context(scope, query)
        facts = structured_context.get("facts") or {}

        # Semantic RAG retrieval (permission-checked; gracefully degrades if unconfigured)
        raw_chunks: list[dict[str, Any]] = []
        try:
            raw_chunks = self.vector_retriever.search(
                user_id=scope.user_id,
                workspace_id=scope.workspace_id,
                query=query,
                top_k=top_k_docs,
                project_id=scope.project_id,
            )
        except AIError:
            raw_chunks = []

        filtered_chunks = [
            chunk
            for chunk in raw_chunks
            if float(chunk.get("score", 0.0)) >= self.min_semantic_score
        ]

        # Score and rank SQL records + semantic chunks into grounded source references
        references: list[SourceReference] = []
        terms = [t for t in (query or "").lower().split() if len(t) > 2]

        for proj in facts.get("projects", []):
            text = f"{proj.get('name', '')} {proj.get('description', '')}".strip()
            references.append(
                SourceReference(
                    source_type="project",
                    id=str(proj["id"]),
                    title=str(proj.get("name") or "Project"),
                    snippet=text[:140],
                    score=self._keyword_score(text, terms, base=0.55),
                )
            )

        for task in facts.get("tasks", []):
            text = f"{task.get('title', '')} {task.get('description', '')}".strip()
            references.append(
                SourceReference(
                    source_type="task",
                    id=str(task["id"]),
                    title=str(task.get("title") or "Task"),
                    snippet=f"[{task.get('status', '')}] {text}"[:140],
                    score=self._keyword_score(text, terms, base=0.6),
                )
            )

        for msg in facts.get("conversations", []):
            content = str(msg.get("content") or "")
            references.append(
                SourceReference(
                    source_type="chat_message",
                    id=str(msg["id"]),
                    title=str(msg.get("conversation_name") or "Chat"),
                    snippet=f"{msg.get('sender_username', 'Member')}: {content}"[:140],
                    score=self._keyword_score(content, terms, base=0.5),
                )
            )

        for chunk in filtered_chunks:
            references.append(
                SourceReference(
                    source_type="knowledge_chunk",
                    id=str(chunk["chunk_id"]),
                    title=str(chunk.get("document_title") or "Document"),
                    snippet=str(chunk.get("content") or "")[:140],
                    score=round(float(chunk.get("score", 0.0)), 4),
                )
            )

        references.sort(key=lambda ref: ref.score, reverse=True)
        top_sources = [
            {
                "source_type": ref.source_type,
                "id": ref.id,
                "title": ref.title,
                "snippet": ref.snippet,
                "score": ref.score,
            }
            for ref in references[:8]
        ]

        if filtered_chunks:
            structured_context["knowledge_chunks"] = filtered_chunks

        return HybridRetrievalResult(
            context=structured_context,
            document_chunks=filtered_chunks,
            sources=top_sources,
        )

    @staticmethod
    def _keyword_score(text: str, terms: list[str], *, base: float) -> float:
        if not terms:
            return round(base, 4)
        lower = text.lower()
        hits = sum(1 for term in terms if term in lower)
        bonus = min(0.35, hits * 0.12)
        return round(base + bonus, 4)
