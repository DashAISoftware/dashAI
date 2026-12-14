"""Vector-database-related RAG exceptions."""

from DashAI.back.models.RAG.exceptions.base import RAGWorkflowError


class RAGVectorDatabaseError(RAGWorkflowError):
    """Error while building, querying or persisting a vector database."""


class RAGVectorIndexLoadError(RAGVectorDatabaseError):
    """A persisted vector index is unreadable or does not match the chunk set."""
