"""Family strategies for the nested component fields of RAG components.

A RAG component declares each nested component (a language model, a prompt, a
reranker) as a schema field built with ``component_field(parent=<Family>)``.
The schema is the only declaration: the field's parent names the family, and
the family's strategy decides how a reference to one of its components is
validated, defaulted and built. No parameter name selects behaviour, so a new
family is one entry in :data:`_STRATEGIES`.

Composite children are not nested components: they are the composite's
structure and are built by the retriever factory, so :func:`nested_component_fields`
leaves them out.
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any, Callable, Final

from pydantic import BaseModel

from DashAI.back.core.schema_fields.component_field import (
    ComponentFieldSpec,
    declared_component_fields,
)
from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.models.RAG.exceptions import RAGRetrieverError
from DashAI.back.models.RAG.exceptions.retriever import RAGRetrieverEvaluationError
from DashAI.back.models.RAG.llm_factory import LLMFactory
from DashAI.back.models.RAG.prompts.evaluation.agentic_reranker_prompt import (
    AgenticRerankerPrompt,
)
from DashAI.back.models.RAG.prompts.evaluation.agentic_retriever_prompt import (
    AgenticRetrieverPrompt,
)
from DashAI.back.models.RAG.prompts.prompt_factory import PromptFactory
from DashAI.back.models.RAG.prompts.transformation.transformation_prompt import (
    QueryDecompositionPrompt,
    QueryExpansionPrompt,
    QueryRewritingPrompt,
    QueryTransformationPrompt,
)
from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    PARAMS_KEY,
    TEMPLATE_KEY,
)
from DashAI.back.models.RAG.RAG_defaults import merge_rag_helper_llm_params
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.ref_utils import (
    resolve_component_class,
    resolve_subclass,
)
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry.component_registry import (
        ComponentRegistry,
    )

#: Resolves a nested ``llm_model`` reference as ``(component, params)`` to a
#: result exposing a ``model`` attribute. The setup service supplies a DB-backed
#: one; without it :class:`LLMFactory` is used.
LLMResolver = Callable[[str, dict[str, Any]], Any]


class NestedComponentStrategy:
    """How one component family is validated, defaulted and built when nested.

    The base behaviour is the one every family shares: a reference names a
    registered component of the family, its params are merged over the schema
    defaults, and it cannot be built as a nested component. A family that can
    be built overrides :meth:`instantiate`; a family with checks of its own
    overrides :meth:`validate_params`.

    Parameters
    ----------
    family : type
        The base class every component of the family derives from. Its name is
        the parent a schema field declares.
    """

    def __init__(self, family: type) -> None:
        self.family = family

    def resolve_class(
        self, registry: ComponentRegistry, component: str, where: str
    ) -> type[Any]:
        """Return the registered class of *component*, which must belong to the family.

        Parameters
        ----------
        registry : ComponentRegistry
            The application component registry.
        component : str
            The registered component name in the reference.
        where : str
            Human-readable location of the reference, used in error messages.

        Returns
        -------
        type[Any]
            The registered class.

        Raises
        ------
        RAGReferenceValidationError
            If the component is not registered or is not of the family.
        """
        return resolve_subclass(registry, component, self.family, where)

    def validate_params(
        self, component_class: type[Any], params: dict[str, Any] | None, where: str
    ) -> None:
        """Run the family's own checks on the params of a reference.

        The base family has none. Only a check that is specific to one family
        belongs here; the shape of the reference is checked by the validator.

        Parameters
        ----------
        component_class : type[Any]
            The resolved class of the reference.
        params : dict[str, Any] | None
            The reference's params, ``None`` when the reference omits them.
        where : str
            Human-readable location of the reference, used in error messages.
        """

    def apply_defaults(
        self,
        registry: ComponentRegistry,
        component: str,
        caller_params: dict[str, Any],
    ) -> dict[str, Any]:
        """Return the component's params: its schema defaults under the caller's values.

        Parameters
        ----------
        registry : ComponentRegistry
            The application component registry.
        component : str
            The registered component name, already known to be registered.
        caller_params : dict[str, Any]
            The params the caller sent; they win over the defaults.

        Returns
        -------
        dict[str, Any]
            The merged params.
        """
        defaults = copy.deepcopy(resolve_component_defaults(component, registry))
        return {**defaults, **caller_params}

    def instantiate(
        self,
        field: str,
        component: str,
        params: dict[str, Any],
        registry: ComponentRegistry,
        llm_resolver: LLMResolver | None,
    ) -> Any:
        """Build a live instance of a nested component of this family.

        Parameters
        ----------
        field : str
            The schema field the reference was declared in, used in messages.
        component : str
            Registered component name.
        params : dict[str, Any]
            Constructor parameters.
        registry : ComponentRegistry
            The application component registry.
        llm_resolver : LLMResolver | None
            Optional DB-backed resolver for language models.

        Returns
        -------
        Any
            The live instance.

        Raises
        ------
        RAGRetrieverError
            Always, for a family that cannot be built as a nested component.
        """
        raise RAGRetrieverError(
            f"Field '{field}' declares the family '{self.family.__name__}', whose "
            "components cannot be built as nested components of a composite."
        )


class LLMStrategy(NestedComponentStrategy):
    """Strategy of the language models a composite or transformer calls."""

    def apply_defaults(
        self,
        registry: ComponentRegistry,
        component: str,
        caller_params: dict[str, Any],
    ) -> dict[str, Any]:
        """Return the model's params with the RAG helper temperature applied.

        The temperature is the RAG helper temperature, see
        :func:`~DashAI.back.models.RAG.RAG_defaults.merge_rag_helper_llm_params`.
        """
        defaults = copy.deepcopy(resolve_component_defaults(component, registry))
        return merge_rag_helper_llm_params(defaults, caller_params)

    def instantiate(
        self,
        field: str,
        component: str,
        params: dict[str, Any],
        registry: ComponentRegistry,
        llm_resolver: LLMResolver | None,
    ) -> TextToTextGenerationTaskModel:
        """Instantiate the model through *llm_resolver* or :class:`LLMFactory`.

        Raises
        ------
        RAGRetrieverEvaluationError
            If the built object is not a text-to-text generation model.
        """
        if llm_resolver is not None:
            model = llm_resolver(component, params).model
        else:
            model = LLMFactory(registry).create(component, params).model
        if not isinstance(model, self.family):
            raise RAGRetrieverEvaluationError(
                f"Component '{component}' for '{field}' must be a "
                f"{self.family.__name__}."
            )
        return model


class PromptStrategy(NestedComponentStrategy):
    """Strategy of the prompts of one family (for example evaluation or transformation).

    The family is the prompt base the schema field declares. The prompt-specific
    rules (its template, its parameter merge) live on the prompt class itself.
    """

    def apply_defaults(
        self,
        registry: ComponentRegistry,
        component: str,
        caller_params: dict[str, Any],
    ) -> dict[str, Any]:
        """Return the prompt's params through its own :meth:`merge_defaults`."""
        defaults = copy.deepcopy(resolve_component_defaults(component, registry))
        prompt_class = resolve_component_class(registry, component)
        return prompt_class.merge_defaults(defaults, caller_params)

    def validate_params(
        self, component_class: type[Any], params: dict[str, Any] | None, where: str
    ) -> None:
        """Validate the prompt's template through the prompt class.

        A reference that omits its params has no template, which the prompt
        class accepts only for a prompt that gets it injected from metadata.
        """
        template: Any = None
        if params is not None:
            template = params.get(TEMPLATE_KEY)
        component_class.validate_nested_template(
            template, f"{where}.{PARAMS_KEY}.{TEMPLATE_KEY}"
        )

    def instantiate(
        self,
        field: str,
        component: str,
        params: dict[str, Any],
        registry: ComponentRegistry,
        llm_resolver: LLMResolver | None,
    ) -> Any:
        """Instantiate the prompt through :class:`PromptFactory`.

        Raises
        ------
        RAGRetrieverEvaluationError
            If the built prompt is not of the family the field declares.
        """
        model = PromptFactory(registry).create(component, params).model
        if not isinstance(model, self.family):
            raise RAGRetrieverEvaluationError(
                f"Component '{component}' for '{field}' must be a "
                f"{self.family.__name__}."
            )
        return model


#: One strategy per family a schema field may declare as its parent.
_STRATEGY_LIST: Final[tuple[NestedComponentStrategy, ...]] = (
    LLMStrategy(TextToTextGenerationTaskModel),
    PromptStrategy(AgenticRetrieverPrompt),
    PromptStrategy(AgenticRerankerPrompt),
    PromptStrategy(QueryTransformationPrompt),
    PromptStrategy(QueryRewritingPrompt),
    PromptStrategy(QueryExpansionPrompt),
    PromptStrategy(QueryDecompositionPrompt),
    NestedComponentStrategy(ChunkScorer),
)

#: Strategy of each family, keyed by the family's class name.
_STRATEGIES: Final[dict[str, NestedComponentStrategy]] = {
    strategy.family.__name__: strategy for strategy in _STRATEGY_LIST
}


def strategy_for(parent: str) -> NestedComponentStrategy:
    """Return the strategy of the family a schema field declares as its parent.

    Parameters
    ----------
    parent : str
        The ``parent`` of a component field.

    Returns
    -------
    NestedComponentStrategy
        The strategy registered for that family.

    Raises
    ------
    RAGRetrieverError
        If no strategy is registered for the family. A schema that declares an
        unknown family fails here, at the point of use, instead of being skipped.
    """
    if parent not in _STRATEGIES:
        raise RAGRetrieverError(
            f"No nested component strategy is registered for the family '{parent}'."
        )
    return _STRATEGIES[parent]


def nested_component_fields(schema: type[BaseModel]) -> dict[str, ComponentFieldSpec]:
    """Return the nested component fields of a schema, keyed by field name.

    These are the component fields a configuration refers to by name, such as
    ``llm_model`` or ``prompt``. The ``children`` of a composite are left out:
    they are built by the composite's own construction path.

    Parameters
    ----------
    schema : type[BaseModel]
        The schema class of the component.

    Returns
    -------
    dict[str, ComponentFieldSpec]
        The parent and optionality of each nested component field.
    """
    return {
        name: spec
        for name, spec in declared_component_fields(schema).items()
        if name != CHILDREN_KEY
    }
