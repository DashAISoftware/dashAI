"""Shared base of the composite retrievers whose decisions a language model makes.

The agentic retrievers and the agentic reranker retriever all hold a prompt, a
function-calling language model and a retry budget, judge their candidates
through a function call, and release that model when they close. This class
owns that machinery once: the validation of those parameters, the evaluator
construction and the close of the model. Each concrete retriever keeps its own
budget parameters, its retrieval strategy and its function-calling contract.
"""

from __future__ import annotations

from abc import ABC
from typing import Any, ClassVar, Dict

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import RAGRetrieverCompositeValidationError
from DashAI.back.models.RAG.RAG_constants import (
    RAG_LLM_MODEL_KEY,
    RAG_PARAM_PROMPT,
)
from DashAI.back.models.RAG.RAG_defaults import MAX_FUNCTION_CALL_TRIALS
from DashAI.back.models.RAG.retrievers.composite.agentic_retriever_support import (
    LLM_RETRIEVER_CATEGORY,
    pop_positive_int,
    pop_required,
)
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.filter_evaluator import (
    FilterEvaluator,
)
from DashAI.back.models.RAG.retrievers.composite.retrieval_evaluator import (
    RetrievalEvaluator,
)

#: Schema/param key of the retry budget of the function-calling route.
_PARAM_FUNCTION_CALL_MAX_TRIALS = "function_call_max_trials"


class LLMJudgedComposite(CompositeRetriever, ABC):
    """Composite whose candidates are judged by a function-calling language model.

    Attributes:
        prompt: The prompt component that renders the evaluation request.
        llm_model: The text-to-text model that answers the function call. It
            must support function calling.
        function_call_max_trials: Maximum number of evaluation attempts, the
            first call included.
        EVALUATOR_TYPE: The evaluator class built from the prompt, the model, the
            function contract and the retry budget.
        EXPECTED_FUNCTION: The function name the model must call.
        FUNCTION_DESCRIPTION: Human-readable description of that function.
        FUNCTION_PARAMETERS: JSON schema of the function's arguments.

    Concrete subclasses declare their own ``EVALUATION_PROMPT_BASE``, the
    function contract and the evaluator type, and call :meth:`_init_llm_judge`
    after their own budget parameters are popped.
    """

    #: Nested ``{component, params}`` reference parameters the factories must
    #: resolve into live component instances before construction.
    COMPONENT_PARAMS: tuple[str, ...] = (RAG_LLM_MODEL_KEY, RAG_PARAM_PROMPT)

    CATEGORY: MultilingualString = LLM_RETRIEVER_CATEGORY

    #: Evaluator class built from the prompt, the model, the function contract and
    #: the retry budget. Declared by each concrete retriever; there is no default.
    EVALUATOR_TYPE: ClassVar[type[RetrievalEvaluator] | type[FilterEvaluator]]

    #: Function-calling contract declared by each concrete retriever.
    EXPECTED_FUNCTION: ClassVar[str]
    FUNCTION_DESCRIPTION: ClassVar[str]
    FUNCTION_PARAMETERS: ClassVar[Dict[str, Any]]

    #: The prompt, language model and retry budget act at query time; the children
    #: are the only persisted state.
    NON_PERSISTENT_PARAMS = CompositeRetriever.NON_PERSISTENT_PARAMS + (
        _PARAM_FUNCTION_CALL_MAX_TRIALS,
        RAG_PARAM_PROMPT,
        RAG_LLM_MODEL_KEY,
    )

    def _init_llm_judge(self, component_label: str) -> None:
        """Validate and build the language-model judge from the remaining params.

        Pops the retry budget, the prompt and the language model, requires the
        model to support function calling, and builds the evaluator. Every
        parameter is required: the schema supplies the defaults, so an absent
        or malformed parameter raises instead of being defaulted here.

        Parameters
        ----------
        component_label : str
            Human-readable component name used in the parameter error messages.

        Raises
        ------
        RAGRetrieverMissingParameterError
            If ``function_call_max_trials``, ``prompt`` or ``llm_model`` is absent.
        RAGRetrieverCompositeValidationError
            If ``function_call_max_trials`` is not a positive integer within
            :data:`MAX_FUNCTION_CALL_TRIALS`, or if ``llm_model`` does not support
            function calling.
        """
        self.function_call_max_trials = pop_positive_int(
            self.params,
            _PARAM_FUNCTION_CALL_MAX_TRIALS,
            component_label=component_label,
            maximum=MAX_FUNCTION_CALL_TRIALS,
        )
        self.prompt = pop_required(
            self.params,
            RAG_PARAM_PROMPT,
            component_label=component_label,
        )
        self.llm_model = pop_required(
            self.params,
            RAG_LLM_MODEL_KEY,
            component_label=component_label,
        )
        if not self.llm_model.supports_function_calling():
            raise RAGRetrieverCompositeValidationError(
                f"{type(self).__name__} requires an llm_model with function "
                f"calling support; {type(self.llm_model).__name__} does not "
                "support function calling."
            )
        self._evaluator = self.EVALUATOR_TYPE(
            self.prompt,
            self.llm_model,
            self.EXPECTED_FUNCTION,
            self.FUNCTION_DESCRIPTION,
            self.FUNCTION_PARAMETERS,
            self.function_call_max_trials,
        )

    def close(self) -> None:
        """Release the language model and then the composite's children.

        The model is closed through :meth:`BaseRetriever._close_resources`. The
        children are released in a ``finally`` block, so a failure of the model
        is raised only after every child has closed.

        Returns
        -------
        None
            Nothing.
        """
        try:
            self._close_resources([self.llm_model])
        finally:
            super().close()
