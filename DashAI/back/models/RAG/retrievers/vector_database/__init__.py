"""Vector databases a dense retriever stores and searches its chunk vectors in."""

from DashAI.back.models.RAG.retrievers.vector_database.base_vector_database import (
    BaseVectorDatabase,
    require_compatible_metric,
    require_vector_database,
)
from DashAI.back.models.RAG.retrievers.vector_database.faiss_vector_database import (
    FAISSFlatVectorDatabase,
    FAISSHNSWVectorDatabase,
    FAISSIVFVectorDatabase,
)
from DashAI.back.models.RAG.retrievers.vector_database.in_memory_vector_database import (  # noqa: E501
    InMemoryVectorDatabase,
)

__all__ = [
    "BaseVectorDatabase",
    "FAISSFlatVectorDatabase",
    "FAISSHNSWVectorDatabase",
    "FAISSIVFVectorDatabase",
    "InMemoryVectorDatabase",
    "require_compatible_metric",
    "require_vector_database",
]
