"""Validation service for RAG session parameters.

Centralises all RAG-specific parameter validation for both session
creation (POST) and parameter updates (PUT), keeping the endpoint
layer thin and the validation logic testable in isolation.

Usage
-----
    validation_svc = RAGSessionValidationService(db, component_registry)

    # For session creation (all keys required):
    validated = validation_svc.prepare_RAG_params(raw_params)

    # For parameter updates (partial payloads allowed):
    validated = validation_svc.validate_update_payload(update_params)
"""

import copy
import logging
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from DashAI.back.core.component_validation import (
    find_component_refs,
    validate_component_refs,
)
from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.core.schema_fields.utils import normalize_payload
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.exceptions import RAGReferenceValidationError
from DashAI.back.models.RAG.prompts.generation.default_QA_RAG_generation_prompt import (
    DefaultQARAGGenerationPrompt,
)
from DashAI.back.models.RAG.prompts.generation.default_RAG_generation_prompt import (
    DefaultRAGGenerationPrompt,
)
from DashAI.back.models.RAG.RAG_constants import (
    RAG_MODEL_KEYS,
    RAG_OPTIONAL_MODEL_KEYS,
    RAG_PARAM_DOCUMENTS,
    RAG_PARAM_GENERATION_MODEL,
    RAG_PARAM_KEYS,
    RAG_PARAM_RETRIEVER_MODEL,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.services.RAG.exceptions import RAGPromptValidationError
from DashAI.back.services.RAG.prompt_service import PromptService
from DashAI.back.services.RAG.query_transformation_validation import (
    DEFAULT_TRANSFORMATION_PROMPT_NAMES,
    QueryTransformationValidationService,
)
from DashAI.back.services.RAG.retriever_evaluation_validation import (
    DEFAULT_AGENTIC_PROMPT_NAMES,
    RetrieverEvaluationValidationService,
)
from DashAI.back.services.RAG.session_defaults_service import (
    build_default_parameters,
)

log = logging.getLogger(__name__)

#: Rejection message for clients trying to set the document list directly.
_DOCUMENTS_NOT_SETTABLE = (
    "'documents' is managed by the session documents endpoints: attach a Data "
    "document to the session instead of setting this list."
)

STALE_RETRIEVER_MESSAGE = (
    "This session's retriever configuration uses components that no longer "
    "exist or have changed. Choose a retriever again."
)

#: Top-level keys a RAG session configuration may carry. ``prompts`` is
#: accepted here because the create payload may merge it back for the binding
#: sync. Anything else is a client bug: it would be stored verbatim and never
#: read by the pipeline.
_ALLOWED_SESSION_KEYS = frozenset(
    {*RAG_PARAM_KEYS, *RAG_OPTIONAL_MODEL_KEYS, "prompt_id", "prompts"}
)

DEFAULT_PROMPT_NAMES = frozenset(
    {
        DefaultRAGGenerationPrompt.__name__,
        DefaultQARAGGenerationPrompt.__name__,
    }
)


class SessionValidationService:
    """Validates and normalises RAG session parameters.

    Provides two entry points with different strictness levels:

    - **prepare_RAG_params** — for session creation (POST): all model
      keys are required.
    - **validate_update_payload** — for session updates (PUT): only
      provided keys are validated (partial updates).

    Both methods raise ``ValueError`` on the first validation failure
    with a human-readable message suitable for a 400 response.
    """

    def __init__(
        self,
        db: Session,
        registry: ComponentRegistry,
    ):
        """Initialise the validation service.

        Parameters
        ----------
        db : Session
            SQLAlchemy session for DB lookups (documents, prompts).
        registry : ComponentRegistry
            Application component registry.
        """
        self._db = db
        self._registry = registry
        self._prompt_service = PromptService(db, registry)
        self._transformation_validator = QueryTransformationValidationService(
            registry, self._prompt_service.validate_prompt_template
        )
        self._retriever_evaluation_validator = RetrieverEvaluationValidationService(
            registry, self._prompt_service.validate_prompt_template
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def prepare_RAG_params(  # noqa: N802
        self,
        raw_params: dict[str, Any],
        accept_language: str | None = None,
    ) -> dict[str, Any]:
        """Validate and normalise parameters for a *new* RAG session.

        Only ``generation_model`` is required: it has no sensible default.
        ``chunking_model``, ``retriever_model`` and ``prompt`` are filled in
        from the backend defaults when the caller omits them, so a session can
        be created from just a name and a model. ``documents`` always starts
        empty -- documents are uploaded into the session afterwards.

        Parameters
        ----------
        raw_params : dict
            Raw ``parameters`` payload from the create request.
        accept_language : str | None
            Request language, used to pick the default prompt template.

        Returns
        -------
        dict
            Normalised and validated parameters dict, with
            ``prompt_id`` resolved into ``prompt`` and kept for the binding
            sync.

        Raises
        ------
        ValueError
            If any validation check fails.
        """
        normalized = normalize_payload(dict(raw_params))
        self._reject_unknown_keys(normalized)

        # ── 0a. Fill in the components the user does not have to choose ──
        # Only keys the caller actually omitted are defaulted; anything sent
        # explicitly wins, including an explicit ``None`` being rejected later.
        defaults = build_default_parameters(self._registry, accept_language)
        if "prompt_id" in normalized:
            defaults.pop("prompt", None)
        normalized = {**defaults, **normalized}

        # ── 0b. Resolve prompt_id early (before structure validation) ──
        # The caller may provide prompt_id (an integer FK) instead of a full
        # prompt component ref. Convert it *before* validating model keys so
        # that prompt_id is transparently treated as prompt. The id is kept in
        # the generation input: the binding sync needs it to tell an explicit
        # selection (which must pass the draft-ownership guard) from a
        # content-addressed edit.
        if "prompt_id" in normalized:
            self._prompt_service.validate_prompt_exists(normalized["prompt_id"])
            prompt_id = normalized["prompt_id"]
            prompt = self._prompt_service.resolve_prompt_id_to_component(prompt_id)
            normalized["prompt"] = {**prompt, "prompt_id": prompt_id}

        # ── 1. Validate structure of every model key (defaults applied) ──
        self._validate_model_keys(normalized, require_all=True)

        # Validate the optional query transformation stage.
        self._transformation_validator.validate(normalized)

        # ── 2. Validate components exist in registry ──
        component_errors = validate_component_refs(normalized, self._registry)
        if component_errors:
            raise ValueError("; ".join(component_errors))

        # ── 2b. Fill in the defaults, then check the retriever tree ──
        self._apply_defaults_and_validate_retrievers(normalized, is_new=True)

        # ── 3. Strictly validate every component's params against its schema ──
        param_errors = self._validate_component_params(normalized)
        if param_errors:
            raise ValueError("; ".join(param_errors))

        # ── 4. Documents are owned by the document endpoints ──
        # A session starts empty: there is no session id to attach documents to
        # until it exists. Say so instead of silently dropping the list.
        if normalized.get(RAG_PARAM_DOCUMENTS):
            raise ValueError(_DOCUMENTS_NOT_SETTABLE)
        normalized[RAG_PARAM_DOCUMENTS] = []

        # ── 5. Validate prompt template placeholders ──
        if "prompt" in normalized:
            self._prompt_service.validate_component_ref(normalized["prompt"])

        return normalized

    def validate_update_payload(
        self,
        new_params: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate a partial RAG parameter update payload.

        Only the keys present in ``new_params`` are validated; missing
        keys are allowed (partial update semantics).

        Parameters
        ----------
        new_params : dict
            Raw update payload from the request body.

        Returns
        -------
        dict
            Normalised and validated params dict, with ``prompt_id``
            resolved into ``prompt`` and kept for the binding sync.

        Raises
        ------
        ValueError
            If any validation check fails.
        """
        normalized = normalize_payload(dict(new_params))
        self._reject_unknown_keys(normalized)

        # ── 0. Resolve prompt_id early (before schema validation) ──
        # Mirror the POST flow: resolve prompt_id to a ``{component, params}``
        # ref BEFORE validating component schemas so the resolved prompt is
        # validated against its own schema (strict contract on updates too).
        # ``prompt_id`` is preserved so the binding sync can enforce the
        # draft-ownership guard instead of treating the edit as content-only.
        if "prompt_id" in normalized:
            self._prompt_service.validate_prompt_exists(normalized["prompt_id"])
            prompt_id = normalized["prompt_id"]
            normalized["prompt"] = {
                **self._prompt_service.resolve_prompt_id_to_component(prompt_id),
                "prompt_id": prompt_id,
            }

        # ── 1. Validate structure of provided model keys ──
        self._validate_model_keys(normalized, require_all=False)

        # Validate the optional query transformation stage.
        self._transformation_validator.validate(normalized)

        # ── 2. Validate components exist in registry ──
        component_errors = validate_component_refs(normalized, self._registry)
        if component_errors:
            raise ValueError("; ".join(component_errors))

        # ── 2b. Fill in the defaults, then check the retriever tree ──
        self._apply_defaults_and_validate_retrievers(normalized, is_new=False)

        # ── 3. Strictly validate every component's params against its schema ──
        param_errors = self._validate_component_params(normalized)
        if param_errors:
            raise ValueError("; ".join(param_errors))

        # ── 4. Documents are not editable through this endpoint ──
        if RAG_PARAM_DOCUMENTS in normalized:
            raise ValueError(_DOCUMENTS_NOT_SETTABLE)

        # ── 5. Validate prompt component ref (already resolved in step 0) ──
        if "prompt" in normalized:
            self._prompt_service.validate_component_ref(normalized["prompt"])

        return normalized

    def validate_stored_retriever(self, parameters: dict[str, Any]) -> None:
        """Check that a stored retriever still matches the current components.

        Sessions saved by older versions can reference components that were
        removed or whose schema changed. Nothing is written back.

        Parameters
        ----------
        parameters : dict
            The session's stored parameters.

        Raises
        ------
        ValueError
            With :data:`STALE_RETRIEVER_MESSAGE` if the stored
            ``retriever_model`` fails the component and schema checks.
        """
        retriever = parameters.get("retriever_model")
        if retriever is None:
            return
        try:
            self.validate_update_payload({"retriever_model": copy.deepcopy(retriever)})
        except ValueError as e:
            log.warning("Stale retriever configuration: %s", e)
            raise ValueError(STALE_RETRIEVER_MESSAGE) from e

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _reject_unknown_keys(self, normalized: dict[str, Any]) -> None:
        """Reject top-level keys no RAG component reads.

        A typo such as ``retreiver_model`` would otherwise be stored in the
        session configuration, silently ignored by the pipeline, and the user
        would see the parameter they set disappear from the session.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict.

        Raises
        ------
        ValueError
            If the payload carries keys outside the RAG contract.
        """
        unknown = sorted(set(normalized) - _ALLOWED_SESSION_KEYS)
        if unknown:
            raise ValueError(
                "Unknown session parameter(s): "
                + ", ".join(repr(key) for key in unknown)
                + "."
            )

    def _validate_model_keys(
        self,
        normalized: dict[str, Any],
        require_all: bool,
    ) -> None:
        """Check each RAG model key has ``{component, params}`` structure.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict.
        require_all : bool
            When ``True`` every key in ``_RAG_MODEL_KEYS`` must be
            present; when ``False`` missing keys are skipped.

        Raises
        ------
        ValueError
            If structure validation fails.
        """
        for key in RAG_MODEL_KEYS:
            if key not in normalized:
                if require_all:
                    raise ValueError(f"Missing required parameter '{key}'.")
                continue
            ref = normalized[key]
            if not isinstance(ref, dict):
                raise ValueError(f"'{key}' must be a dict, got {type(ref).__name__}.")
            if "component" not in ref:
                raise ValueError(f"Missing 'component' in '{key}'.")
            if "params" not in ref:
                raise ValueError(f"Missing 'params' in '{key}'.")
            if not isinstance(ref["params"], dict):
                raise ValueError(
                    f"'params' of '{key}' must be a dict, got "
                    f"{type(ref['params']).__name__}."
                )

    def _apply_generation_model_defaults(self, normalized: dict[str, Any]) -> None:
        """Fill the generation model's missing params from its schema.

        The generation model is the one component a user picks *by name*: the
        creation flow asks which model to use, not how to tune it. Its
        parameters are therefore resolved here, from the same schema
        placeholders the parameter form would have shown. Whatever the caller
        does send wins; only omitted keys are filled.

        Scoped deliberately to this one key. Chunking, retrieval and the prompt
        arrive as complete recipes (see
        :mod:`DashAI.back.services.RAG.session_defaults_service`), and a
        partially-specified retriever is a caller bug worth reporting rather
        than silently papering over — one such bug is covered by
        ``test_auto_save_partial_data_rejected``.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict, mutated in place.
        """
        ref = normalized.get(RAG_PARAM_GENERATION_MODEL)
        if not isinstance(ref, dict):
            return
        name = ref.get("component")
        params = ref.get("params")
        if not name or not isinstance(params, dict):
            return
        defaults = resolve_component_defaults(name, self._registry)
        ref["params"] = {**defaults, **params}

    def _validate_retriever_evaluation(self, normalized: dict[str, Any]) -> None:
        """Validate the nested refs of every agentic retriever, when used.

        The retriever does not have to be the top-level ``retriever_model``: it
        can be nested inside another composite, so the walk mirrors
        ``_apply_retriever_evaluation_defaults``. Any other retriever is left to
        the generic component validation.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict, read-only here.

        Raises
        ------
        ValueError
            If an agentic retriever's nested ``prompt``/``llm_model``
            refs are malformed.
        """
        self._retriever_evaluation_validator.validate_recursive(
            normalized.get(RAG_PARAM_RETRIEVER_MODEL)
        )

    def _apply_defaults_and_validate_retrievers(
        self, normalized: dict[str, Any], *, is_new: bool
    ) -> None:
        """Fill the omitted defaults, then check the retriever tree.

        Create and update share this block. The agentic nested refs and the tree are
        checked after the generation model and the agentic retriever's nested
        defaults are applied, so the walks see the configuration that will be built.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict, mutated in place with the defaults.
        is_new : bool
            ``True`` on session creation, ``False`` on update.

        Raises
        ------
        ValueError
            If the retriever tree is malformed or misplaced.
        """
        self._apply_generation_model_defaults(normalized)
        self._transformation_validator.apply_defaults(normalized, is_new=is_new)
        self._apply_retriever_evaluation_defaults(normalized)
        self._validate_retriever_evaluation(normalized)
        self._validate_retriever_tree(normalized)
        self._transformation_validator.validate_reranker_tree(normalized)

    def _validate_retriever_tree(self, normalized: dict[str, Any]) -> None:
        """Validate the retriever tree: every reference and composite child.

        A composite declares the parent each child position needs (for example
        the children of a reranker must be chunk scorers). The check walks the
        whole retriever tree, so a misplaced child is rejected when the session
        is validated instead of when retrieval runs.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict, read-only here.

        Raises
        ------
        ValueError
            If the retriever tree is malformed or misplaced.
        """
        ref = normalized.get(RAG_PARAM_RETRIEVER_MODEL)
        if ref is None:
            # The create path requires the key (step 1 of create), so an absent
            # key only reaches this point on a partial update, which leaves the
            # stored retriever unchanged. There is no tree to walk here.
            return
        if not isinstance(ref, dict):
            raise RAGReferenceValidationError(
                f"'{RAG_PARAM_RETRIEVER_MODEL}' must be a component reference, got "
                f"{type(ref).__name__}."
            )
        BaseRetriever.validate_tree(ref, self._registry)

    def _apply_retriever_evaluation_defaults(self, normalized: dict[str, Any]) -> None:
        """Fill every agentic retriever's omitted nested params.

        The agentic retriever does not have to be the top-level
        ``retriever_model``: it can be nested inside another composite, so the
        defaults pass walks the whole retriever tree.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict, mutated in place when applicable.
        """
        ref = normalized.get(RAG_PARAM_RETRIEVER_MODEL)
        if isinstance(ref, dict):
            self._retriever_evaluation_validator.apply_defaults_recursive(ref)

    def _validate_component_params(self, normalized: dict[str, Any]) -> list[str]:
        """Validate every ``{component, params}`` against its own schema.

        Recursively walks ``normalized`` (via :func:`find_component_refs`) so
        nested sub-components such as the ``BagOfWordsConverter`` inside a
        ``BM25Retriever`` are also validated.

        The only tolerated incomplete payload is a default prompt — the
        generation pair (``DefaultRAGGenerationPrompt`` /
        ``DefaultQARAGGenerationPrompt``), the transformation trio
        (``DefaultQueryRewritingPrompt`` / ``DefaultQueryExpansionPrompt`` /
        ``DefaultQueryDecompositionPrompt``) or an agentic prompt
        (``DefaultAgenticRetrieverPrompt`` / ``DefaultAgenticRerankerPrompt``) —
        with a language-only ``{"language": ...}`` body: the template is
        injected from the component's ``metadata["templates"]`` *before*
        validation and written back into ``normalized`` so the session stores
        the resolved template. No other component may rely on backend-provided
        defaults.

        Parameters
        ----------
        normalized : dict
            Normalised parameters dict (mutated in place when a default
            prompt template is injected).

        Returns
        -------
        list[str]
            Human-readable error messages (empty list means every
            component validated successfully).
        """
        errors: list[str] = []
        # Process nested refs in reverse (children before parents) so the
        # write-back of a child's normalised types survives the parent's
        # ``model_dump`` (which replaces the nested dict).
        for path, name, params in reversed(find_component_refs(normalized)):
            try:
                component = self._registry[name]
            except KeyError:
                continue  # already reported by validate_component_refs
            schema = component["class"].SCHEMA
            if schema is None:
                continue
            candidate = dict(params)
            template = candidate.get("template")
            is_default_prompt = (
                name in DEFAULT_PROMPT_NAMES
                or name in DEFAULT_TRANSFORMATION_PROMPT_NAMES
                or name in DEFAULT_AGENTIC_PROMPT_NAMES
            )
            if is_default_prompt:
                # A default prompt may leave its template blank so the language
                # text is injected below, but a value of the wrong type (a
                # number, a list, a malformed ``templates`` map) is a client
                # error: the schema would coerce or ignore it silently.
                try:
                    self._prompt_service.validate_prompt_params_shape(
                        candidate, allow_missing=True, allow_blank_template=True
                    )
                except RAGPromptValidationError as e:
                    errors.append(f"Invalid parameters for '{name}' at '{path}': {e}")
                    continue
            if is_default_prompt and not (
                isinstance(template, str) and template.strip()
            ):
                # Default prompts are the ONLY tolerated incomplete payload:
                # inject the language template before validating so an empty,
                # whitespace-only or absent template can never be persisted
                # (it would fail at runtime in ``Prompt.format``).
                templates = getattr(component["class"], "metadata", {}).get("templates")
                language = candidate.get("language")
                if templates and language and language in templates:
                    candidate["template"] = templates[language]
                    params["template"] = candidate["template"]
                # A missing/unknown language is left for the schema to reject.
            try:
                validated = schema.model_validate(candidate)
                params.update(validated.model_dump(exclude_unset=True))
            except ValidationError as e:
                errors.append(f"Invalid parameters for '{name}' at '{path}': {e}")
        return errors
