"""Pure factory for chunking models.

Resolves a component name and parameters into a BaseChunkingModel instance.
"""

from dataclasses import dataclass
from typing import Any, Final

from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.chunking_models.base_chunking_model import (
    BaseChunkingModel,
)
from DashAI.back.models.RAG.component_references import (
    CoreErrorTypes,
    build_rag_component,
)
from DashAI.back.models.RAG.documents.chunk import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGReferenceValidationError,
)

#: The family every chunking model derives from.
_CHUNKING_FAMILY: Final[str] = BaseChunkingModel.__name__

#: Location of a chunking model, used in the error messages.
_CHUNKING_WHERE: Final[str] = "the chunking model factory"

#: RAG error types the core's component errors are reported as.
_CHUNKING_ERRORS: Final[CoreErrorTypes] = CoreErrorTypes(
    not_registered=RAGComponentNotFoundError,
    family=RAGReferenceValidationError,
    field=None,
)


@dataclass(frozen=True)
class ChunkingFactoryResult:
    """A chunking model and the chunks of one chunk set.

    Attributes
    ----------
    model : BaseChunkingModel
        The instantiated chunking model.
    chunks : dict
        Chunks keyed by document id, then by position.
    """

    model: BaseChunkingModel
    chunks: dict[int, dict[int, Chunk]]


class ChunkingModelFactory:
    """Creates a chunking model from a registered component name."""

    def __init__(self, registry: ComponentRegistry):
        """Store the registry.

        Parameters
        ----------
        registry : ComponentRegistry
            Registry resolving chunking model classes by name.
        """
        self._registry = registry

    def create(self, component_name: str, params: dict[str, Any]) -> BaseChunkingModel:
        """Build a chunking model.

        Parameters
        ----------
        component_name : str
            Registered component name.
        params : dict
            Parameters passed to the model constructor.

        Returns
        -------
        BaseChunkingModel
            The instantiated model.

        Raises
        ------
        RAGComponentNotFoundError
            If the component is not registered.
        RAGReferenceValidationError
            If the registered class is not a chunking model.
        pydantic.ValidationError
            If *params* do not satisfy the model's schema.
        """
        model: BaseChunkingModel = build_rag_component(
            self._registry,
            component_name,
            params,
            family=_CHUNKING_FAMILY,
            where=_CHUNKING_WHERE,
            errors=_CHUNKING_ERRORS,
        )
        return model
