"""Validation for the optional RAG query transformation stage.

Single-responsibility service extracted from ``SessionValidationService``. It
owns what is specific to the optional ``query_transformation`` parameter: its
structure, the rule that a transformer without a pool cannot take a reranker,
the stored-session defaults of the optional keys, and the check of the reranker's
retriever tree. The nested ``prompt``, ``llm_model`` and ``reranker`` references
are checked and defaulted by :class:`NestedComponentValidator`, from the schema
fields of each transformer.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Dict, List

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.RAG_constants import (
    COMPONENT_KEY,
    MAX_SUBQUERIES_KEY,
    PARAMS_KEY,
    RAG_PARAM_QUERY_TRANSFORMATION,
    RERANKER_KEY,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.ref_utils import (
    resolve_component_class,
    resolve_subclass,
)
from DashAI.back.models.RAG.transformation import BaseQueryTransformation
from DashAI.back.services.RAG.nested_component_validation import (
    NestedComponentValidator,
)

log = logging.getLogger(__name__)

#: Optional keys a stored stage runs without when omitted: an update that
#: resends the stage without them keeps them off instead of taking the schema
#: placeholder a new session starts from.
STORED_OPTIONAL_KEYS = (RERANKER_KEY, MAX_SUBQUERIES_KEY)

#: Where the transformation stage sits in error messages.
_STAGE_PARAMS_PATH = f"{RAG_PARAM_QUERY_TRANSFORMATION}.{PARAMS_KEY}"


class QueryTransformationValidationService:
    """Validates and defaults the optional query transformation stage.

    ``validate`` checks the stage's structure, its nested references and the
    reranker rule. ``apply_defaults`` resolves the transformer's and its nested
    references' omitted parameters from their schemas, under any caller-sent
    value.

    Parameters
    ----------
    registry : ComponentRegistry
        Application component registry.
    """

    def __init__(self, registry: ComponentRegistry) -> None:
        self._registry = registry
        self._nested = NestedComponentValidator(registry)

    def validate(self, normalized: Dict[str, Any]) -> None:
        """Validate the optional ``query_transformation`` stage structurally.

        Semantics
        ---------
        - Absent key → the stage stays absent (disabled).
        - Explicit ``None`` → the stage is disabled; ``None`` is preserved so a
          PUT can use it to turn an existing transformation off.
        - A dict ``{component, params}`` → the stage is enabled. The outer
          component must be a registered :class:`BaseQueryTransformation`, and
          its nested references must match the families its schema declares.
          An optional ``reranker`` ref, when present and not ``None``, must name
          a registered :class:`ChunkScorer` whose children are of the parents its
          schema requires. A caller-provided nested prompt template is validated
          here; default templates are injected later by the validation
          service's component-params pass.

        Parameters
        ----------
        normalized : Dict[str, Any]
            Normalised parameters dict, read-only here.

        Raises
        ------
        ValueError
            If the stage is present but malformed.
        """
        if RAG_PARAM_QUERY_TRANSFORMATION not in normalized:
            return
        ref = normalized[RAG_PARAM_QUERY_TRANSFORMATION]
        if ref is None:
            return
        if not isinstance(ref, dict):
            raise ValueError(
                f"'{RAG_PARAM_QUERY_TRANSFORMATION}' must be a dict or null, got "
                f"{type(ref).__name__}."
            )
        if COMPONENT_KEY not in ref or not isinstance(ref[COMPONENT_KEY], str):
            raise ValueError(
                f"Missing or invalid 'component' in '{RAG_PARAM_QUERY_TRANSFORMATION}'."
            )
        if PARAMS_KEY not in ref or not isinstance(ref[PARAMS_KEY], dict):
            raise ValueError(
                f"Missing or invalid 'params' in '{RAG_PARAM_QUERY_TRANSFORMATION}'."
            )

        component_name = ref[COMPONENT_KEY]
        component_class = resolve_subclass(
            self._registry,
            component_name,
            BaseQueryTransformation,
            f"'{RAG_PARAM_QUERY_TRANSFORMATION}.component'",
        )

        params = ref[PARAMS_KEY]
        self._nested.validate_nested(component_class, params, _STAGE_PARAMS_PATH)
        self._validate_reranker_allowed(params, component_name, component_class)
        log.debug(
            "Query transformation stage enabled with %s", component_class.__name__
        )

    @staticmethod
    def _validate_reranker_allowed(
        params: Dict[str, Any], component_name: str, component_class: type
    ) -> None:
        """Reject a reranker on a transformer that emits a single query.

        A transformer whose schema has no ``reranker`` field (the rewriter emits
        one query) has no pool to reorder. Its reference is checked by
        :class:`NestedComponentValidator` only when the schema declares it.

        Parameters
        ----------
        params : Dict[str, Any]
            The transformer's ``params``.
        component_name : str
            The transformer's registered name, for error messages.
        component_class : type
            The resolved transformer class.

        Raises
        ------
        ValueError
            If a reranker is set on a transformer whose schema has none.
        """
        if params.get(RERANKER_KEY) is None:
            return
        if RERANKER_KEY not in component_class.SCHEMA.model_fields:
            raise ValueError(
                f"Transformer '{component_name}' emits a single query, so it "
                f"has no pool to rerank; remove '{RERANKER_KEY}' or set it to null."
            )

    def validate_reranker_tree(self, normalized: Dict[str, Any]) -> None:
        """Check the reranker's retriever tree once its defaults are applied.

        The structural check in :meth:`validate` only resolves the reranker's
        class, because a reranker given by name alone has no params until
        :meth:`apply_defaults` fills them. The session calls this after the
        defaults, so the whole tree is checked as it will be built.

        Parameters
        ----------
        normalized : Dict[str, Any]
            Normalised parameters dict, read-only here.

        Raises
        ------
        ValueError
            If the reranker's retriever tree is malformed or misplaced.
        """
        ref = normalized.get(RAG_PARAM_QUERY_TRANSFORMATION)
        if not isinstance(ref, dict):
            return
        reranker_ref = ref[PARAMS_KEY].get(RERANKER_KEY)
        if reranker_ref is None:
            return
        BaseRetriever.validate_tree(reranker_ref, self._registry)

    def apply_defaults(self, normalized: Dict[str, Any], is_new: bool) -> None:
        """Fill the transformation stage's omitted params from its schema.

        Mirrors the generation-model defaults for the optional stage: the
        transformer's own schema placeholders (for example ``history_window``)
        plus the placeholders of its nested references are resolved
        server-side, sitting *under* whatever the caller sent. The resolved
        prompt template is later injected from its language-driven defaults by
        the component-params pass.

        The default reranker and the default sub-query cap are injected only
        for a new session. An update that resends a stage without the
        ``reranker`` or ``max_subqueries`` key keeps them off, matching how the
        job runs the same stored dict, so editing a stored session never
        silently turns reranking (and its index) on or caps its sub-queries.

        Parameters
        ----------
        normalized : Dict[str, Any]
            Normalised parameters dict, mutated in place only when the stage is
            present and not ``None``.
        is_new : bool
            ``True`` when the parameters create a session, ``False`` when they
            update a stored one.

        Raises
        ------
        ValueError
            If a nested reference carries params that are not a dict.
        """
        ref = normalized.get(RAG_PARAM_QUERY_TRANSFORMATION)
        if not isinstance(ref, dict):
            return
        name = ref.get(COMPONENT_KEY)
        params = ref.get(PARAMS_KEY)
        # An unregistered name is not an error here: the reference validation
        # reports it before the defaults are applied, so the reference is left as is.
        if not name or not isinstance(params, dict) or name not in self._registry:
            return

        component_class = resolve_component_class(self._registry, name)
        merged = {
            **copy.deepcopy(resolve_component_defaults(name, self._registry)),
            **params,
        }
        if not is_new:
            for key in STORED_OPTIONAL_KEYS:
                if key in merged and key not in params:
                    merged[key] = None
        self._nested.apply_nested_defaults(component_class, merged, _STAGE_PARAMS_PATH)
        ref[PARAMS_KEY] = merged


__all__: List[str] = [
    "QueryTransformationValidationService",
    "STORED_OPTIONAL_KEYS",
]
