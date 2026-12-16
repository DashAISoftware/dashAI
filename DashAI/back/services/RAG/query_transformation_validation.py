"""Validation for the optional RAG query transformation stage.

Single-responsibility service extracted from ``SessionValidationService``. It
owns the structural and class checks for the optional
``query_transformation`` parameter and resolves the stage's schema defaults.
Prompt-template validation is injected as a callable so this class never
reaches into ``PromptService`` internals.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.prompts.transformation import (
    DefaultQueryDecompositionPrompt,
    DefaultQueryExpansionPrompt,
    DefaultQueryRewritingPrompt,
    QueryTransformationPrompt,
)
from DashAI.back.models.RAG.RAG_constants import (
    COMPONENT_KEY,
    MAX_SUBQUERIES_KEY,
    PARAMS_KEY,
    RAG_PARAM_QUERY_TRANSFORMATION,
    RERANKER_KEY,
)
from DashAI.back.models.RAG.RAG_defaults import merge_rag_helper_llm_params
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.ref_utils import resolve_subclass
from DashAI.back.models.RAG.transformation import BaseQueryTransformation
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

log = logging.getLogger(__name__)

#: Nested transformation-parameter keys, hoisted to avoid magic strings.
_PROMPT_KEY = "prompt"
_LLM_MODEL_KEY = "llm_model"

#: Optional keys a stored stage runs without when omitted: an update that
#: resends the stage without them keeps them off instead of taking the schema
#: placeholder a new session starts from.
STORED_OPTIONAL_KEYS = (RERANKER_KEY, MAX_SUBQUERIES_KEY)

#: Default transformation prompts whose ``template`` may be injected from
#: ``metadata["templates"]`` before schema validation, exactly like the default
#: generation prompts. Kept separate so the two families stay semantically
#: distinct even though they share the injection mechanism.
DEFAULT_TRANSFORMATION_PROMPT_NAMES = frozenset(
    {
        DefaultQueryRewritingPrompt.__name__,
        DefaultQueryExpansionPrompt.__name__,
        DefaultQueryDecompositionPrompt.__name__,
    }
)


class QueryTransformationValidationService:
    """Validates and defaults the optional query transformation stage.

    ``validate`` performs the full structural plus class check (prompt and
    ``llm_model`` subclass enforcement, plus template validation through the
    injected callable). ``apply_defaults`` resolves the transformer's and the
    nested LLM's omitted parameters from their schemas, under any caller-sent
    value.
    """

    def __init__(
        self,
        registry: ComponentRegistry,
        prompt_validator: Callable[[str, str], None],
    ):
        """Initialise the validator.

        Parameters
        ----------
        registry : ComponentRegistry
            Application component registry.
        prompt_validator : Callable[[str, str], None]
            ``PromptService.validate_prompt_template`` injected as a
            dependency; called as ``(component_name, template)`` and raises
            when the template is invalid.
        """
        self._registry = registry
        self._prompt_validator = prompt_validator

    def validate(self, normalized: Dict[str, Any]) -> None:
        """Validate the optional ``query_transformation`` stage structurally.

        Semantics
        ---------
        - Absent key → the stage stays absent (disabled).
        - Explicit ``None`` → the stage is disabled; ``None`` is preserved so a
          PUT can use it to turn an existing transformation off.
        - A dict ``{component, params}`` → the stage is enabled. The outer
          component must be a registered :class:`BaseQueryTransformation`, and
          its nested ``prompt`` / ``llm_model`` refs must be present and of the
          correct type. An optional ``reranker`` ref, when present and not
          ``None``, must name a registered :class:`ChunkScorer` whose children
          are of the parents its schema requires. A
          caller-provided nested prompt template is validated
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
        if "component" not in ref or not isinstance(ref["component"], str):
            raise ValueError(
                f"Missing or invalid 'component' in '{RAG_PARAM_QUERY_TRANSFORMATION}'."
            )
        if "params" not in ref or not isinstance(ref["params"], dict):
            raise ValueError(
                f"Missing or invalid 'params' in '{RAG_PARAM_QUERY_TRANSFORMATION}'."
            )

        component_name = ref["component"]
        component_class = resolve_subclass(
            self._registry,
            component_name,
            BaseQueryTransformation,
            f"'{RAG_PARAM_QUERY_TRANSFORMATION}.component'",
        )

        params = ref["params"]
        self._validate_prompt_ref(params, component_name, component_class)
        self._validate_llm_ref(params)
        self._validate_reranker_ref(params, component_name, component_class)
        log.debug(
            "Query transformation stage enabled with %s", component_class.__name__
        )

    def _validate_prompt_ref(
        self, params: Dict[str, Any], component_name: str, component_class: type
    ) -> None:
        """Validate the nested ``prompt`` reference and its template.

        Parameters
        ----------
        params : Dict[str, Any]
            The transformer's ``params``.
        component_name : str
            The transformer's registered name, for error messages.
        component_class : type
            The resolved transformer class, which names its prompt family.

        Raises
        ------
        ValueError
            If the prompt is missing, malformed, of the wrong family or carries
            an invalid template.
        """
        prompt_ref = params.get(_PROMPT_KEY)
        if not isinstance(prompt_ref, dict) or "component" not in prompt_ref:
            raise ValueError(
                f"'prompt' is required in '{RAG_PARAM_QUERY_TRANSFORMATION}' "
                "and must be a component reference."
            )
        prompt_name = self._require_component_name(prompt_ref, _PROMPT_KEY)
        prompt_class = resolve_subclass(
            self._registry,
            prompt_name,
            QueryTransformationPrompt,
            f"'{RAG_PARAM_QUERY_TRANSFORMATION}.params.prompt'",
        )
        prompt_base = getattr(
            component_class, "TRANSFORMATION_PROMPT_BASE", QueryTransformationPrompt
        )
        if not issubclass(prompt_class, prompt_base):
            raise ValueError(
                f"Transformer '{component_name}' requires a prompt of type "
                f"{prompt_base.__name__} family, got {prompt_class.__name__}."
            )

        prompt_params = prompt_ref.get("params")
        if prompt_params is not None and not isinstance(prompt_params, dict):
            raise ValueError(
                f"'params' of '{RAG_PARAM_QUERY_TRANSFORMATION}.params.prompt' "
                f"must be a dict, got {type(prompt_params).__name__}."
            )
        template = (
            prompt_params.get("template") if isinstance(prompt_params, dict) else None
        )
        self._validate_nested_template(prompt_name, template)

    def _validate_llm_ref(self, params: Dict[str, Any]) -> None:
        """Validate the nested ``llm_model`` reference.

        Parameters
        ----------
        params : Dict[str, Any]
            The transformer's ``params``.

        Raises
        ------
        ValueError
            If the model is missing, malformed or not a text-to-text model.
        """
        llm_ref = params.get(_LLM_MODEL_KEY)
        if not isinstance(llm_ref, dict) or "component" not in llm_ref:
            raise ValueError(
                f"'llm_model' is required in '{RAG_PARAM_QUERY_TRANSFORMATION}' "
                "and must be a component reference."
            )
        llm_name = self._require_component_name(llm_ref, _LLM_MODEL_KEY)
        resolve_subclass(
            self._registry,
            llm_name,
            TextToTextGenerationTaskModel,
            f"'{RAG_PARAM_QUERY_TRANSFORMATION}.params.llm_model'",
        )
        llm_params = llm_ref.get("params")
        if llm_params is not None and not isinstance(llm_params, dict):
            raise ValueError(
                f"'params' of '{RAG_PARAM_QUERY_TRANSFORMATION}.params.llm_model' "
                f"must be a dict, got {type(llm_params).__name__}."
            )

    def _validate_reranker_ref(
        self, params: Dict[str, Any], component_name: str, component_class: type
    ) -> None:
        """Validate the optional nested ``reranker`` reference.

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
            If a reranker is set on a transformer that has none (the rewriter
            emits one query, so there is no pool to reorder), or if it is not a
            reference to a registered :class:`ChunkScorer`.
        """
        reranker_ref = params.get(RERANKER_KEY)
        if reranker_ref is None:
            return
        if RERANKER_KEY not in component_class.SCHEMA.model_fields:
            raise ValueError(
                f"Transformer '{component_name}' emits a single query, so it "
                f"has no pool to rerank; remove '{RERANKER_KEY}' or set it to null."
            )
        if not isinstance(reranker_ref, dict) or "component" not in reranker_ref:
            raise ValueError(
                f"'reranker' in '{RAG_PARAM_QUERY_TRANSFORMATION}' must be a "
                "component reference or null."
            )
        reranker_params = reranker_ref.get(PARAMS_KEY)
        if reranker_params is not None and not isinstance(reranker_params, dict):
            raise ValueError(
                f"'params' of '{RAG_PARAM_QUERY_TRANSFORMATION}.params.reranker' "
                f"must be a dict, got {type(reranker_params).__name__}."
            )
        where = f"'{RAG_PARAM_QUERY_TRANSFORMATION}.params.reranker'"
        resolve_subclass(
            self._registry,
            self._require_component_name(reranker_ref, where),
            ChunkScorer,
            where,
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
        reranker_ref = ref["params"].get(RERANKER_KEY)
        if reranker_ref is None:
            return
        BaseRetriever.validate_tree(reranker_ref, self._registry)

    @staticmethod
    def _require_component_name(ref: Dict[str, Any], key: str) -> str:
        """Return the ``component`` of a nested reference, which must be a string.

        Parameters
        ----------
        ref : Dict[str, Any]
            The nested reference; its ``component`` key is known to exist.
        key : str
            The nested parameter's name, for the error message.

        Returns
        -------
        str
            The component name.

        Raises
        ------
        ValueError
            If ``component`` is not a string.
        """
        name = ref["component"]
        if not isinstance(name, str):
            raise ValueError(
                f"'component' of '{RAG_PARAM_QUERY_TRANSFORMATION}.params.{key}' "
                f"must be a string, got {type(name).__name__}."
            )
        return name

    def apply_defaults(self, normalized: Dict[str, Any], is_new: bool) -> None:
        """Fill the transformation stage's omitted params from its schema.

        Mirrors the generation-model defaults for the optional stage: the
        transformer's own schema placeholders (for example ``history_window``)
        plus the nested LLM's, prompt's and reranker's placeholders are
        resolved server-side, sitting *under* whatever the caller sent. The
        resolved prompt template is later injected from its language-driven
        defaults by the component-params pass.

        The nested LLM gets its own schema placeholders, the same defaults it
        has in plain inference.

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
        """
        ref = normalized.get(RAG_PARAM_QUERY_TRANSFORMATION)
        if not isinstance(ref, dict):
            return
        name = ref.get("component")
        params = ref.get("params")
        if not name or not isinstance(params, dict):
            return

        merged = {**resolve_component_defaults(name, self._registry), **params}
        if not is_new:
            for key in STORED_OPTIONAL_KEYS:
                if key in merged and key not in params:
                    merged[key] = None
        llm_ref = merged.get(_LLM_MODEL_KEY)
        if isinstance(llm_ref, dict):
            self._apply_llm_defaults(llm_ref)
        prompt_ref = merged.get(_PROMPT_KEY)
        if isinstance(prompt_ref, dict):
            self._apply_prompt_defaults(prompt_ref)
        reranker_ref = merged.get(RERANKER_KEY)
        if isinstance(reranker_ref, dict):
            self._apply_reranker_defaults(reranker_ref)
        ref["params"] = merged

    def _apply_llm_defaults(self, llm_ref: Dict[str, Any]) -> None:
        """Resolve the nested transformation LLM's omitted params.

        The omitted params come from the LLM's schema, except the temperature,
        which is the RAG helper temperature (see
        :func:`~DashAI.back.models.RAG.RAG_defaults.merge_rag_helper_llm_params`).

        Parameters
        ----------
        llm_ref : Dict[str, Any]
            The nested ``llm_model`` reference, mutated in place. A missing or
            malformed ``params`` container counts as empty, so the reference is
            normalized to the full defaults.
        """
        llm_name = llm_ref.get("component")
        llm_params = llm_ref.get("params")
        if not llm_name:
            return
        caller_params = llm_params if isinstance(llm_params, dict) else {}
        llm_ref["params"] = merge_rag_helper_llm_params(
            resolve_component_defaults(llm_name, self._registry),
            caller_params,
        )

    def _apply_prompt_defaults(self, prompt_ref: Dict[str, Any]) -> None:
        """Resolve the nested prompt's placeholders under the caller values.

        Parameters
        ----------
        prompt_ref : Dict[str, Any]
            The nested ``prompt`` reference, mutated in place when its
            ``params`` is a dict. Left untouched otherwise.
        """
        prompt_name = prompt_ref.get("component")
        prompt_params = prompt_ref.get("params")
        if not prompt_name or not isinstance(prompt_params, dict):
            return
        prompt_ref["params"] = {
            **resolve_component_defaults(prompt_name, self._registry),
            **prompt_params,
        }

    def _apply_reranker_defaults(self, reranker_ref: Dict[str, Any]) -> None:
        """Resolve the nested reranker retriever's placeholders under the caller values.

        The configuration form stores what the user picked, so a reranker
        selected by name alone -- or with a custom ``top_k`` -- arrives without
        the embedding reference its schema requires. Resolving the reranker's
        placeholders here is what makes the stored reference constructible for
        ``TransformationFactory``; an explicit ``null`` never reaches this
        helper, so turning reranking off stays a no-op.

        Parameters
        ----------
        reranker_ref : Dict[str, Any]
            The nested ``reranker`` reference, mutated in place. A reference
            without ``params`` is the minimal ``{"component": name}`` and takes
            the schema defaults; a ``params`` that is not a dict is malformed.

        Raises
        ------
        ValueError
            If ``params`` is present and not a dict.
        """
        reranker_name = reranker_ref.get(COMPONENT_KEY)
        if not reranker_name:
            return
        caller_params = reranker_ref.get(PARAMS_KEY)
        if caller_params is None:
            caller_params = {}
        elif not isinstance(caller_params, dict):
            raise ValueError(
                f"'params' of '{RAG_PARAM_QUERY_TRANSFORMATION}.params.reranker' "
                f"must be a dict, got {type(caller_params).__name__}."
            )
        reranker_ref[PARAMS_KEY] = {
            **resolve_component_defaults(reranker_name, self._registry),
            **caller_params,
        }

    def _validate_nested_template(self, prompt_name: str, template: Any) -> None:
        """Validate the nested transformation prompt's ``template`` value.

        Default transformation prompts may omit or blank their template: the
        language-driven template is injected later by the component-params pass
        (see ``SessionValidationService._validate_component_params``). Any
        other prompt must carry a non-blank string template with the required
        placeholders.

        Parameters
        ----------
        prompt_name : str
            Registered prompt component name.
        template : Any
            The raw ``template`` value sent for the prompt, or ``None`` when
            the key is absent.

        Raises
        ------
        ValueError
            If the template is not a string, or is blank/absent for a
            non-default prompt.
        """
        where = f"'{RAG_PARAM_QUERY_TRANSFORMATION}.params.prompt.params.template'"
        is_default = prompt_name in DEFAULT_TRANSFORMATION_PROMPT_NAMES
        is_blank = template is None or (
            isinstance(template, str) and not template.strip()
        )
        if is_blank:
            if is_default:
                return
            raise ValueError(
                f"{where} must not be blank; provide a template containing the "
                "required placeholders."
            )
        if not isinstance(template, str):
            raise ValueError(
                f"{where} must be a string, got {type(template).__name__}."
            )
        self._prompt_validator(prompt_name, template)


__all__: List[str] = [
    "DEFAULT_TRANSFORMATION_PROMPT_NAMES",
    "QueryTransformationValidationService",
]
