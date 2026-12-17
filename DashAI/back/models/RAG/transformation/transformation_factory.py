"""Pure factory for query transformer instances.

Resolves a component name and parameters into an instantiated transformer via
the component registry. Phase 1 only -- no I/O, no DB.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Any, Final

from DashAI.back.core.schema_fields.utils import (
    ComponentFieldError,
    ComponentNotRegisteredError,
    build_component_fields,
    normalize_payload,
    resolve_component_family,
)
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.lazy_llm import LazyLLM
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGTransformationConfigError,
)
from DashAI.back.models.RAG.retrievers.ref_utils import resolve_component_class
from DashAI.back.models.RAG.transformation.base_query_transformation import (
    BaseQueryTransformation,
)
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

#: The family every query transformer derives from.
_TRANSFORMATION_FAMILY: Final[str] = BaseQueryTransformation.__name__

#: The family of the nested LLM references, which are built lazily.
_LLM_FAMILY: Final[str] = TextToTextGenerationTaskModel.__name__

#: Location of a transformer, used in the error messages.
_TRANSFORMATION_WHERE: Final[str] = "the query transformation factory"


def _build_lazy_llm(
    component_registry: ComponentRegistry,
    component_name: str,
    params: dict[str, Any],
) -> LazyLLM:
    """Wrap a nested LLM in a proxy that constructs it on first use.

    The params were validated by :func:`build_component_fields` already, so a
    bad configuration still fails during assembly. Only the construction of the
    model is deferred, and the proxy reports the capability of its class
    without constructing it.

    Parameters
    ----------
    component_registry : ComponentRegistry
        Registry used to resolve the component name to its class.
    component_name : str
        Registered name of the LLM component.
    params : dict[str, Any]
        Validated parameters the LLM is constructed with.

    Returns
    -------
    LazyLLM
        The proxy around the not yet constructed LLM.
    """
    model_class = resolve_component_class(component_registry, component_name)
    return LazyLLM(
        partial(model_class, **params),
        label=component_name,
        supports_function_calling=model_class.supports_function_calling(),
    )


@dataclass(frozen=True)
class TransformationFactoryResult:
    """Result of query transformer instantiation.

    Attributes
    ----------
    model : BaseQueryTransformation
        The fully constructed transformer instance.
    """

    model: BaseQueryTransformation


class TransformationFactory:
    """Creates query transformer instances from the component registry."""

    def __init__(self, registry: ComponentRegistry) -> None:
        """Initialize the factory with a component registry.

        Parameters
        ----------
        registry : ComponentRegistry
            The registry used to resolve prompt and LLM components.
        """
        self._registry = registry

    def create(
        self,
        component_name: str,
        params: dict[str, Any],
    ) -> TransformationFactoryResult:
        """Build a transformer instance from a registered component.

        Parameters
        ----------
        component_name : str
            Name of the registered transformer component.
        params : dict[str, Any]
            Transformer parameters, including the nested ``prompt`` and
            ``llm_model`` component references. They must be schema-complete,
            as session validation produces them: a nested prompt's ``template``
            is required, and an omitted one is an incomplete payload, not a
            request for the language default.

        Returns
        -------
        TransformationFactoryResult
            Wraps the constructed transformer.

        Raises
        ------
        RAGComponentNotFoundError
            If ``component_name`` is not registered.
        RAGTransformationConfigError
            If the resolved class is not a :class:`BaseQueryTransformation`, or
            a nested component is not of the family its field declares.
        pydantic.ValidationError
            If *params*, or the params of a nested component, do not satisfy the
            schema of the class they configure.
        """
        params = normalize_payload(params)
        try:
            model_class = resolve_component_family(
                self._registry,
                component_name,
                family=_TRANSFORMATION_FAMILY,
                where=_TRANSFORMATION_WHERE,
            )
            # The top-level transformer is not built through ``build_component``:
            # its validated schema is needed to build the nested fields and to
            # read ``model_fields_set`` for ``STORED_ABSENT_VALUES`` below.
            validated = model_class.SCHEMA.model_validate(params)
            # ``validated`` fills an omitted parameter with its schema default, but
            # a stored configuration that omits some keys means something else
            # (see ``STORED_ABSENT_VALUES``), so those are restored below.
            # Deferred fields (the reranker, a retriever that needs the index
            # infrastructure) are attached by the index setup, not built here. They
            # are excluded from the build and handed to the constructor as None.
            resolved = build_component_fields(
                validated,
                self._registry,
                exclude=model_class.DEFERRED_COMPONENT_FIELDS,
                builders={_LLM_FAMILY: partial(_build_lazy_llm, self._registry)},
            )
        except ComponentNotRegisteredError as error:
            raise RAGComponentNotFoundError(str(error)) from error
        except ComponentFieldError as error:
            raise RAGTransformationConfigError(str(error)) from error
        for name in model_class.DEFERRED_COMPONENT_FIELDS:
            resolved[name] = None
        for key, absent_value in model_class.STORED_ABSENT_VALUES.items():
            if key not in validated.model_fields_set:
                resolved[key] = absent_value
        model = model_class(**resolved)
        return TransformationFactoryResult(model=model)
