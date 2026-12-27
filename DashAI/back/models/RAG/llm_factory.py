"""Pure factory for text-to-text generation models (LLMs).

Resolves a component name + parameters into an instantiated model
via the component registry, without any database access.
DB concerns are handled by LLMService.
"""

from dataclasses import dataclass
from typing import Any, Final

from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.component_references import (
    CoreErrorTypes,
    build_rag_component,
)
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGGenerationModelError,
)
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

#: The family every LLM component derives from.
_LLM_FAMILY: Final[str] = TextToTextGenerationTaskModel.__name__

#: Location of an LLM component, used in the error messages.
_LLM_WHERE: Final[str] = "the LLM factory"

#: RAG error types the core's component errors are reported as.
_LLM_ERRORS: Final[CoreErrorTypes] = CoreErrorTypes(
    not_registered=RAGComponentNotFoundError,
    family=RAGGenerationModelError,
    field=None,
)


@dataclass(frozen=True)
class LLMFactoryResult:
    """Result of LLM instantiation via LLMFactory."""

    model: TextToTextGenerationTaskModel


class LLMFactory:
    """Creates LLM instances from the component registry."""

    def __init__(self, component_registry: ComponentRegistry):
        """Initialize the factory with a component registry.

        Args:
            component_registry: The component registry to resolve LLM
                components.
        """
        self._registry = component_registry

    def create(self, component_name: str, params: dict[str, Any]) -> LLMFactoryResult:
        """Build an LLM instance from a registered component.

        Args:
            component_name: Name of the registered LLM component.
            params: Parameters to pass to the model constructor.

        Returns:
            Contains only the instantiated model.

        Raises:
            RAGComponentNotFoundError: If the component_name is not found
                in the registry.
            RAGGenerationModelError: If the registered class is not a
                text-to-text generation model.
        """
        model: TextToTextGenerationTaskModel = build_rag_component(
            self._registry,
            component_name,
            params,
            family=_LLM_FAMILY,
            where=_LLM_WHERE,
            errors=_LLM_ERRORS,
        )
        return LLMFactoryResult(model=model)
