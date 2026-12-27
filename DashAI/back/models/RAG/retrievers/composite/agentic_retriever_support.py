"""Shared construction helpers for the language-model-judged retrievers.

The agentic retrievers and the agentic reranker retriever validate their
positive-integer budgets and required component references the same way. Keeping
those mechanics in one module removes the duplicated implementation while
preserving each component's error wording through ``component_label``.
"""

from __future__ import annotations

from typing import Any, Dict

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import RAGRetrieverMissingParameterError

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
