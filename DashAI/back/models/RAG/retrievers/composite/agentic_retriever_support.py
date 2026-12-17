"""Shared construction helpers for the language-model-judged retrievers.

The agentic retrievers and the agentic reranker retriever validate their
positive-integer budgets and required component references the same way. Keeping
those mechanics in one module removes the duplicated implementation while
preserving each component's error wording through ``component_label``.
"""

from __future__ import annotations

from typing import Any, Dict

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import (
    RAGRetrieverCompositeValidationError,
    RAGRetrieverMissingParameterError,
)

#: Category that groups the retrievers whose behaviour is decided by a language
#: model. :class:`LLMJudgedComposite` declares it as ``CATEGORY`` so the
#: retriever pickers show the LLM family as one group instead of the generic
#: "Other retrievers".
LLM_RETRIEVER_CATEGORY = MultilingualString(
    en="LLM retrievers",
    es="Recuperadores LLM",
    pt="Recuperadores LLM",
    de="LLM-Retriever",
    zh="LLM 检索器",
)


def pop_positive_int(
    params: Dict[str, Any],
    key: str,
    *,
    component_label: str,
    maximum: int | None = None,
) -> int:
    """Pop a validated positive integer parameter from a params mapping.

    Parameters
    ----------
    params : Dict[str, Any]
        Construction parameters; the key is removed when present.
    key : str
        Parameter name.
    component_label : str
        Human-readable component label used in the error messages.
    maximum : int | None, optional
        Optional inclusive upper bound.

    Returns
    -------
    int
        The validated positive integer.

    Raises
    ------
    RAGRetrieverMissingParameterError
        If the parameter is absent.
    RAGRetrieverCompositeValidationError
        If the value is a boolean, a non-integer, below 1 or above ``maximum``.
    """
    if key not in params:
        raise RAGRetrieverMissingParameterError(
            f"'{key}' is required to build an {component_label}."
        )
    value = params.pop(key)
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < 1
        or (maximum is not None and value > maximum)
    ):
        if maximum is None:  # noqa: SIM108 - explicit block required by review
            bounds = ">= 1"
        else:
            bounds = f"between 1 and {maximum}"
        raise RAGRetrieverCompositeValidationError(
            f"'{key}' must be an integer {bounds}, got {value!r}."
        )
    return value


def pop_required(
    params: Dict[str, Any],
    key: str,
    *,
    component_label: str,
) -> Any:
    """Pop a required parameter from a params mapping without defaulting.

    Parameters
    ----------
    params : Dict[str, Any]
        Construction parameters; the key is removed when present.
    key : str
        Parameter name.
    component_label : str
        Human-readable component label used in the error message.

    Returns
    -------
    Any
        The parameter value.

    Raises
    ------
    RAGRetrieverMissingParameterError
        If the parameter is absent or ``None``.
    """
    if params.get(key) is None:
        raise RAGRetrieverMissingParameterError(
            f"'{key}' is required to build an {component_label}; no default is assumed."
        )
    return params.pop(key)
