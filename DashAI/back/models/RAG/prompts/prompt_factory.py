"""Pure factory for prompt models. Phase 1 only — no DB."""

from dataclasses import dataclass
from typing import Any, Final

from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.component_references import (
    CoreErrorTypes,
    build_rag_component,
)
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGReferenceValidationError,
)
from DashAI.back.models.RAG.prompts import BasePrompt

#: The family every prompt component derives from.
_PROMPT_FAMILY: Final[str] = BasePrompt.__name__

#: Location of a prompt component, used in the error messages.
_PROMPT_WHERE: Final[str] = "the prompt factory"

#: RAG error types the core's component errors are reported as.
_PROMPT_ERRORS: Final[CoreErrorTypes] = CoreErrorTypes(
    not_registered=RAGComponentNotFoundError,
    family=RAGReferenceValidationError,
    field=None,
)


@dataclass(frozen=True)
class PromptFactoryResult:
    """Result of prompt instantiation via PromptFactory."""

    model: BasePrompt


class PromptFactory:
    """Creates Prompt instances from the component registry."""

    def __init__(self, registry: ComponentRegistry):
        """Initialize the factory with a component registry.

        Args:
            registry: The component registry to resolve prompt components.
        """
        self._registry = registry

    def create(
        self, component_name: str, params: dict[str, Any]
    ) -> PromptFactoryResult:
        """Build a Prompt instance from a registered component.

        Args:
            component_name: Name of the registered prompt component.
            params: Parameters to pass to the prompt constructor.

        Returns:
            Contains only the instantiated Prompt model.

        Raises:
            RAGComponentNotFoundError: If the component_name is not found
                in the registry.
            RAGReferenceValidationError: If the registered class is not a
                prompt.
        """
        model: BasePrompt = build_rag_component(
            self._registry,
            component_name,
            params,
            family=_PROMPT_FAMILY,
            where=_PROMPT_WHERE,
            errors=_PROMPT_ERRORS,
        )
        return PromptFactoryResult(model=model)
