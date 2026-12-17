"""Unified RAG exception hierarchy.

All RAG-related exceptions live here.  Every layer — models, services,
factories, API endpoints, jobs — must import from this package when
raising or catching RAG exceptions so that callers can rely on a single
source of truth.

Exception tree (simplified)::

    RAGWorkflowError
    ├── RAGDocumentError
    │   ├── RAGDocumentParsingError
    │   ├── RAGDocumentNotFoundError
    │   ├── RAGDocumentFileTypeError
    │   └── RAGDocumentExtractionError
    ├── RAGChunkingError
    │   └── RAGChunkingOverlapError
    ├── RAGRetrieverError
    │   ├── RAGRetrieverMissingParameterError
    │   ├── RAGRetrieverCompositeValidationError
    │   ├── RAGReferenceValidationError
    │   ├── RAGRetrieverEmptyChildrenError
    │   ├── RAGRetrieverEvaluationError
    │   └── RAGRetrieverRerankError
    ├── RAGPromptError
    │   ├── RAGPromptValidationError
    │   └── RAGPromptTemplateError
    ├── RAGGenerationError
    │   └── RAGGenerationModelError
    ├── RAGPipelineError
    │   ├── RAGPipelineConfigError
    │   ├── RAGPipelineInitializationError
    │   ├── RAGPipelineRuntimeError
    │   ├── RAGPipelineInputError
    │   └── RAGDatabaseError
    ├── RAGEmbeddingError
    │   ├── RAGEmbeddingLoadError
    │   └── RAGEmbeddingEmptyInputError
    ├── RAGVectorDatabaseError
    │   └── RAGVectorIndexLoadError
    ├── RAGFactoryError
    │   └── RAGComponentNotFoundError
    └── RAGQueryTransformationError
        └── RAGTransformationError
            ├── RAGTransformationConfigError
            ├── RAGTransformationOutputError
            └── RAGTransformationGenerationError
"""

from DashAI.back.models.RAG.exceptions.base import RAGWorkflowError
from DashAI.back.models.RAG.exceptions.chunking import (
    RAGChunkingError,
    RAGChunkingOverlapError,
)
from DashAI.back.models.RAG.exceptions.document import (
    RAGDocumentError,
    RAGDocumentExtractionError,
    RAGDocumentFileTypeError,
    RAGDocumentNotFoundError,
    RAGDocumentParsingError,
)
from DashAI.back.models.RAG.exceptions.embedding import (
    RAGEmbeddingEmptyInputError,
    RAGEmbeddingError,
    RAGEmbeddingLoadError,
)
from DashAI.back.models.RAG.exceptions.factory import (
    RAGComponentNotFoundError,
    RAGFactoryError,
)
from DashAI.back.models.RAG.exceptions.generation import (
    RAGGenerationError,
    RAGGenerationModelError,
)
from DashAI.back.models.RAG.exceptions.pipeline import (
    RAGDatabaseError,
    RAGPipelineConfigError,
    RAGPipelineError,
    RAGPipelineInitializationError,
    RAGPipelineInputError,
    RAGPipelineRuntimeError,
)
from DashAI.back.models.RAG.exceptions.prompt import (
    RAGPromptError,
    RAGPromptTemplateError,
    RAGPromptValidationError,
)
from DashAI.back.models.RAG.exceptions.retriever import (
    RAGReferenceValidationError,
    RAGRetrieverCompositeValidationError,
    RAGRetrieverEmptyChildrenError,
    RAGRetrieverError,
    RAGRetrieverEvaluationError,
    RAGRetrieverMissingParameterError,
    RAGRetrieverRerankError,
)
from DashAI.back.models.RAG.exceptions.transformation import (
    RAGQueryTransformationError,
    RAGTransformationConfigError,
    RAGTransformationError,
    RAGTransformationGenerationError,
    RAGTransformationOutputError,
)
from DashAI.back.models.RAG.exceptions.vector_database import (
    RAGVectorDatabaseError,
    RAGVectorIndexLoadError,
)

__all__ = [
    # Base
    "RAGWorkflowError",
    # Document
    "RAGDocumentError",
    "RAGDocumentParsingError",
    "RAGDocumentNotFoundError",
    "RAGDocumentFileTypeError",
    "RAGDocumentExtractionError",
    # Chunking
    "RAGChunkingError",
    "RAGChunkingOverlapError",
    # Retriever
    "RAGRetrieverError",
    "RAGRetrieverMissingParameterError",
    "RAGRetrieverCompositeValidationError",
    "RAGReferenceValidationError",
    "RAGRetrieverEmptyChildrenError",
    "RAGRetrieverEvaluationError",
    "RAGRetrieverRerankError",
    # Prompt
    "RAGPromptError",
    "RAGPromptValidationError",
    "RAGPromptTemplateError",
    # Generation
    "RAGGenerationError",
    "RAGGenerationModelError",
    # Pipeline
    "RAGPipelineError",
    "RAGPipelineConfigError",
    "RAGPipelineInitializationError",
    "RAGPipelineRuntimeError",
    "RAGPipelineInputError",
    "RAGDatabaseError",
    # Embedding
    "RAGEmbeddingError",
    "RAGEmbeddingLoadError",
    "RAGEmbeddingEmptyInputError",
    # Vector database
    "RAGVectorDatabaseError",
    "RAGVectorIndexLoadError",
    # Factory
    "RAGFactoryError",
    "RAGComponentNotFoundError",
    # Transformation
    "RAGQueryTransformationError",
    "RAGTransformationError",
    "RAGTransformationConfigError",
    "RAGTransformationOutputError",
    "RAGTransformationGenerationError",
]
