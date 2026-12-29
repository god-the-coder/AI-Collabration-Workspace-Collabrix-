"""Knowledge base ingestion, embedding, and vector retrieval (RAG foundation)."""

from .embeddings import BaseEmbeddingProvider, EmbeddingService, get_embedding_provider
from .ingestion import DocumentIngestionService, TextChunker, TextCleaner
from .retriever import VectorRetriever, cosine_similarity

__all__ = [
    "BaseEmbeddingProvider",
    "DocumentIngestionService",
    "EmbeddingService",
    "TextChunker",
    "TextCleaner",
    "VectorRetriever",
    "cosine_similarity",
    "get_embedding_provider",
]
