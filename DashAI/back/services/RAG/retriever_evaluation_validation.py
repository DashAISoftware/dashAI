"""Validation for the agentic composite retrievers.

Single-responsibility service extracted from ``SessionValidationService``. It
owns what is specific to the language-model-judged retrievers: finding them in
the retriever tree, and requiring their language model to support function
calling. The nested ``prompt`` and ``llm_model`` references are checked and
defaulted by :class:`NestedComponentValidator`, from the schema fields of each
retriever.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Callable, Dict, List

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.RAG_constants import (
    COMPONENT_KEY,
    PARAMS_KEY,
    RAG_LLM_MODEL_KEY,
    RAG_PARAM_RETRIEVER_MODEL,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.llm_judged_composite import (
    LLMJudgedComposite,
)
from DashAI.back.models.RAG.retrievers.ref_utils import (
    ParamsRecurse,
    component_is_subclass_of,
    map_params,
    resolve_component_class,
    resolve_subclass,
)
from DashAI.back.services.RAG.nested_component_validation import (
    NestedComponentValidator,
)

log = logging.getLogger(__name__)


class RetrieverEvaluationValidationService:
    """Validates and defaults the nested refs of the LLM-judged retrievers.

    ``validate`` checks a judged retriever's nested references and its
    function-calling model. ``apply_defaults`` resolves the retriever's and its
    nested references' omitted parameters from their schemas.

    Parameters
    ----------
    registry : ComponentRegistry
        Application component registry.
    """

    def __init__(self, registry: ComponentRegistry) -> None:
        self._registry = registry
        self._nested = NestedComponentValidator(registry)

    def validate(self, retriever_ref: Dict[str, Any]) -> None:
        """Validate an agentic retriever's nested references.

        The retriever must be a ``{component, params}`` dict with a registered
        outer component. Its nested references are checked against the families
        its schema declares (see :class:`NestedComponentValidator`), and its
        ``llm_model`` must support function calling. A caller-provided nested
        prompt template is validated here; default templates are injected later
        by the validation service's component-params pass.

        Parameters
        ----------
        retriever_ref : Dict[str, Any]
            The ``retriever_model`` reference, read-only here.

        Raises
        ------
        ValueError
            If the reference is present but malformed.
        """
        where = f"'{RAG_PARAM_RETRIEVER_MODEL}'"
        if not isinstance(retriever_ref, dict):
            raise ValueError(
                f"{where} must be a dict, got {type(retriever_ref).__name__}."
            )
        component_name = retriever_ref.get(COMPONENT_KEY)
        if not isinstance(component_name, str):
            raise ValueError(f"Missing or invalid 'component' in {where}.")
        params = retriever_ref.get(PARAMS_KEY)
        if not isinstance(params, dict):
            raise ValueError(f"Missing or invalid 'params' in {where}.")
        component_class = resolve_subclass(
            self._registry, component_name, BaseRetriever, where
        )

        self._nested.validate_nested(
            component_class, params, f"{RAG_PARAM_RETRIEVER_MODEL}.{PARAMS_KEY}"
        )
        self._require_function_calling(params)
        log.debug("Agentic retriever enabled with %s", component_class.__name__)

    def apply_defaults(self, retriever_ref: Dict[str, Any]) -> None:
        """Fill the retriever's omitted nested params from their schemas.

        The retriever's own schema placeholders plus the placeholders of its
        nested references are resolved server-side, sitting *under* whatever the
        caller sent. The resolved default prompt template is later injected from
        its language-driven defaults by the component-params pass.

        Parameters
        ----------
        retriever_ref : Dict[str, Any]
            The ``retriever_model`` reference, mutated in place only when the
            shape allows it.
        """
        if not isinstance(retriever_ref, dict):
            return
        name = retriever_ref.get(COMPONENT_KEY)
        params = retriever_ref.get(PARAMS_KEY)
        # An unregistered name is not an error here: validate() reports it, and
        # the defaults are applied only to a reference that can be resolved.
        if not name or not isinstance(params, dict) or name not in self._registry:
            return

        # Copy the resolved defaults: list-valued placeholders (notably
        # ``children``) are assigned by reference by the shared resolver, so
        # mutating this payload would otherwise mutate the registry schema for
        # every later session.
        merged = {
            **copy.deepcopy(resolve_component_defaults(name, self._registry)),
            **params,
        }
        component_class = resolve_component_class(self._registry, name)
        self._nested.apply_nested_defaults(
            component_class, merged, f"{RAG_PARAM_RETRIEVER_MODEL}.{PARAMS_KEY}"
        )
        retriever_ref[PARAMS_KEY] = merged

    def validate_recursive(self, value: Any) -> None:
        """Validate every agentic retriever found in ``value``.

        Mirrors :meth:`apply_defaults_recursive`: a composite can nest an
        agentic retriever as one of its children, so validating only the
        top-level ``retriever_model`` would let a malformed nested prompt or LLM
        family reach the retriever constructor instead of failing at save time.

        Parameters
        ----------
        value : Any
            A ``{component, params}`` reference, a params container, or a list
            of either, read-only here.

        Raises
        ------
        ValueError
            If any nested agentic reference is malformed.
        """
        self._for_each_judged(value, self.validate)

    def apply_defaults_recursive(self, value: Any) -> None:
        """Apply defaults to every agentic retriever found in ``value``.

        A composite retriever can nest an agentic retriever as one of its
        children. Defaults must be resolved for those nested references too, so
        a persisted configuration stays complete instead of relying on the
        retriever constructor to fill the gaps at run time.

        Parameters
        ----------
        value : Any
            A ``{component, params}`` reference, a params container, or a list
            of either. Mutated in place when an agentic ref is found.
        """
        self._for_each_judged(value, self.apply_defaults)

    def _for_each_judged(
        self, value: Any, action: Callable[[Dict[str, Any]], None]
    ) -> None:
        """Run *action* on every language-model-judged reference under *value*.

        The walk is :func:`map_params`; this method only decides which mappings
        are judged. The action runs before the walk descends into the mapping,
        so a defaulted mapping's new params are walked too.

        Parameters
        ----------
        value : Any
            The params tree to search.
        action : Callable[[Dict[str, Any]], None]
            Applied to each judged reference, which it may mutate.
        """

        def on_mapping(
            mapping: Dict[str, Any], recurse: ParamsRecurse
        ) -> Dict[str, Any]:
            if self._is_llm_judged(mapping.get(COMPONENT_KEY)):
                action(mapping)
            for child in mapping.values():
                recurse(child)
            return mapping

        map_params(value, on_mapping=on_mapping)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _is_llm_judged(self, component: Any) -> bool:
        """Whether a component name is a language-model-judged composite.

        Such components carry a nested ``llm_model`` and ``prompt`` reference
        that need validation and default resolution. The decision follows the
        registered class, so a new judged retriever needs no name list.

        Parameters
        ----------
        component : Any
            The ``component`` value of a reference; a value that is not a string
            is not judged.

        Returns
        -------
        bool
            ``True`` when the registered class derives from
            :class:`LLMJudgedComposite`.
        """
        if not isinstance(component, str):
            return False
        return component_is_subclass_of(self._registry, component, LLMJudgedComposite)

    def _require_function_calling(self, params: Dict[str, Any]) -> None:
        """Require the judged retriever's language model to support function calling.

        Parameters
        ----------
        params : Dict[str, Any]
            The retriever params, whose nested ``llm_model`` is already validated.

        Raises
        ------
        ValueError
            If the language model does not support function calling.
        """
        llm_name = params[RAG_LLM_MODEL_KEY][COMPONENT_KEY]
        llm_class = resolve_component_class(self._registry, llm_name)
        if not llm_class.supports_function_calling():
            raise ValueError(
                f"Component '{llm_name}' at "
                f"'{RAG_PARAM_RETRIEVER_MODEL}.{PARAMS_KEY}.{RAG_LLM_MODEL_KEY}' "
                "must support function calling; the LLM-backed retrievers require a "
                "function-calling model."
            )


__all__: List[str] = [
    "RetrieverEvaluationValidationService",
]
