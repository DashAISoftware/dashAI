"""Centralized RAG backend defaults.

This module is the single source of truth for the backend defaults shared by
the retriever presets, the RAG session defaults and the placeholders of the
agentic composite retrievers:

* the default keyword, semantic and hybrid retrievers (and the converters they
  nest: the bag-of-words word counter and the multilingual embedding model),
* the default query transformation reranker (the semantic retriever, used to
  order the merged retrieval pool of the query-transformation stage),
* the default semantic embedding checkpoint,
* the default RAG function-calling LLM (the registered Qwen3 8B, with the
  generation defaults of its own schema, the same as in plain inference),
* the sampling temperature of the RAG helper LLMs (query transformation and
  the agentic retrievers) and the merge rule that applies it.

The recipes are expressed as plain ``{component, params}`` dictionaries with
component names as strings, so this module never imports component classes and
cannot introduce import cycles. Every factory returns a fresh dictionary:
callers can mutate the result without affecting a later call or another
caller.
"""

import copy
import math
from collections.abc import Mapping
from typing import Any, Dict, Optional

from DashAI.back.models import utils as device_enums

#: Number of chunks the default retrievers select.
DEFAULT_TOP_K = 10

#: Small multilingual Sentence Transformer wrapped by the default semantic
#: embedding converter. The converter itself names the checkpoint it loads, so
#: this constant is only used for display and documentation.
DEFAULT_SEMANTIC_MODEL_NAME = (
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

DEFAULT_RAG_HELPER_LLM_TEMPERATURE = 0.1

#: Number of texts the default embedding converter encodes together.
DEFAULT_EMBEDDING_BATCH_SIZE = 32

#: Strategy the default embedding converter applies to an over-long text:
#: keep its first tokens instead of averaging windows.
DEFAULT_EMBEDDING_OVERFLOW_STRATEGY = "truncate"

#: Default pool and round budgets for the agentic retrievers.
DEFAULT_MAX_CHUNKS = 10
DEFAULT_MAX_ITERS = 3

#: Default candidate and final budgets for the agentic reranker retriever.
DEFAULT_RERANKER_K1 = 10
DEFAULT_RERANKER_TOP_K = 5

#: Default maximum number of function-call attempts (first call included).
DEFAULT_FUNCTION_CALL_MAX_TRIALS = 3

#: Upper bound for the configurable function-call attempts, so a typo cannot
#: turn a single RAG turn into an effectively unbounded LLM retry loop.
MAX_FUNCTION_CALL_TRIALS = 10

#: Default agentic retriever prompt component.
DEFAULT_AGENTIC_RETRIEVER_PROMPT_COMPONENT = "DefaultAgenticRetrieverPrompt"

#: Default agentic reranker prompt component.
DEFAULT_AGENTIC_RERANKER_PROMPT_COMPONENT = "DefaultAgenticRerankerPrompt"

#: Component names used by the recipes.
KEYWORD_RETRIEVER_COMPONENT = "BM25Retriever"
SEMANTIC_RETRIEVER_COMPONENT = "DenseEmbeddingRetriever"
HYBRID_RETRIEVER_COMPONENT = "ParallelRetriever"
FUNCTION_CALLING_LLM_COMPONENT = "Qwen3_8B"
BAG_OF_WORDS_CONVERTER_COMPONENT = "BagOfWordsConverter"
PARAPHRASE_MULTILINGUAL_EMBEDDING_COMPONENT = (
    "ParaphraseMultilingualMiniLML12V2Embedding"
)
#: Distance metric component the default retrievers rank chunks with.
COSINE_SIMILARITY_COMPONENT = "CosineSimilarity"
#: Vector database component the default semantic retriever stores vectors in.
IN_MEMORY_VECTOR_DATABASE_COMPONENT = "InMemoryVectorDatabase"

#: Complete bag-of-words parameters (the schema fills no missing values).
#: ``max_features`` stays unset so BM25 weights the whole vocabulary.
_BAG_OF_WORDS_PARAMS: Dict[str, Any] = {
    "max_features": None,
    "lowercase": True,
    "strip_accents": None,
    "analyzer": "word",
    "stop_words": None,
    "custom_stop_words": None,
    "lower_bound_ngrams": 1,
    "upper_bound_ngrams": 1,
    "min_df": 0.0,
    "max_df": 1.0,
    # The retriever only fits the converter and never applies it to a dataset,
    # so this flag of every column-adding converter has nothing to drop here.
    "drop_source_columns": False,
}

#: Complete keyword retriever parameters, before applying ``top_k``.
_KEYWORD_PARAMS: Dict[str, Any] = {
    "vectorizer": {
        "component": BAG_OF_WORDS_CONVERTER_COMPONENT,
        "params": _BAG_OF_WORDS_PARAMS,
    },
    "k1": 1.5,
    "b": 0.75,
    "delta": 0.0,
    "similarity_function": {"component": COSINE_SIMILARITY_COMPONENT, "params": {}},
    "top_k": DEFAULT_TOP_K,
}

_FUNCTION_CALLING_LLM_PARAMS: Dict[str, Any] = {
    "temperature": DEFAULT_RAG_HELPER_LLM_TEMPERATURE,
    "enable_thinking": False,
}


def _semantic_params() -> Dict[str, Any]:
    """Return the complete semantic retriever parameters, before ``top_k``.

    The embedding converter's schema fills no missing value, so the recipe
    names every parameter. Its device is the default of the shared torch
    device enum (``DEVICE_PLACEHOLDER`` in ``DashAI.back.models.utils``): the
    first GPU when one is available, otherwise ``"CPU"``.

    Returns
    -------
    Dict[str, Any]
        A fresh semantic retriever params dict.
    """
    return {
        "embedding_model": {
            "component": PARAPHRASE_MULTILINGUAL_EMBEDDING_COMPONENT,
            "params": {
                "device": device_enums.DEVICE_PLACEHOLDER,
                "batch_size": DEFAULT_EMBEDDING_BATCH_SIZE,
                "normalize": True,
                "overflow_strategy": DEFAULT_EMBEDDING_OVERFLOW_STRATEGY,
            },
        },
        "vector_database": {
            "component": IN_MEMORY_VECTOR_DATABASE_COMPONENT,
            "params": {
                "similarity_metric": {
                    "component": COSINE_SIMILARITY_COMPONENT,
                    "params": {},
                }
            },
        },
        "top_k": DEFAULT_TOP_K,
    }


def default_keyword_retriever(top_k: int = DEFAULT_TOP_K) -> Dict[str, Any]:
    """Return the default keyword (BM25) retriever recipe.

    Parameters
    ----------
    top_k : int, optional
        Number of chunks the retriever selects. Defaults to
        :data:`DEFAULT_TOP_K`.

    Returns
    -------
    Dict[str, Any]
        A fresh ``{"component": "BM25Retriever", "params": {...}}`` reference
        whose ``vectorizer`` is the bag-of-words converter and every parameter
        that shapes the fitted matrix is populated (the retrieve-then-expand
        options keep their schema defaults).
    """
    params = copy.deepcopy(_KEYWORD_PARAMS)
    params["top_k"] = top_k
    return {"component": KEYWORD_RETRIEVER_COMPONENT, "params": params}


def default_semantic_retriever(top_k: int = DEFAULT_TOP_K) -> Dict[str, Any]:
    """Return the default semantic (dense embedding) retriever recipe.

    Parameters
    ----------
    top_k : int, optional
        Number of chunks the retriever selects. Defaults to
        :data:`DEFAULT_TOP_K`.

    Returns
    -------
    Dict[str, Any]
        A fresh ``{"component": "DenseEmbeddingRetriever", "params": {...}}``
        reference using the paraphrase-multilingual MiniLM embedding converter
        (:data:`DEFAULT_SEMANTIC_MODEL_NAME`).
    """
    params = _semantic_params()
    params["top_k"] = top_k
    return {"component": SEMANTIC_RETRIEVER_COMPONENT, "params": params}


def default_hybrid_retriever(top_k: int = DEFAULT_TOP_K) -> Dict[str, Any]:
    """Return the default hybrid retriever recipe.

    The hybrid is a ``ParallelRetriever`` that round-robins the keyword and
    semantic defaults. The budget is split with ``ceil`` for keyword retrieval
    and ``floor`` for semantic retrieval, so the children add up to ``top_k``.

    Parameters
    ----------
    top_k : int, optional
        Total number of chunks the hybrid retriever returns. Defaults to
        :data:`DEFAULT_TOP_K`.

    Returns
    -------
    Dict[str, Any]
        A fresh ``{"component": "ParallelRetriever", "params": {...}}``
        reference with fully configured children.
    """
    # Each child must keep a valid positive top_k. With top_k=1 the raw split
    # would give the semantic child 0, which its schema rejects; the endpoint
    # accepts top_k>=1, so clamp both branches.
    keyword_top_k = max(1, math.ceil(top_k / 2))
    semantic_top_k = max(1, math.floor(top_k / 2))
    return {
        "component": HYBRID_RETRIEVER_COMPONENT,
        "params": {
            "merge_strategy": "round_robin",
            "children": [
                default_keyword_retriever(keyword_top_k),
                default_semantic_retriever(semantic_top_k),
            ],
        },
    }


def default_query_reranker(top_k: int = DEFAULT_TOP_K) -> Dict[str, Any]:
    """Return the default query transformation reranker recipe.

    The reranker is any retriever, and the default is the semantic retriever:
    it scores the merged pool with the multilingual paraphrase embedding the
    default semantic retriever uses, so a pool reranked by default is ordered
    the same way the semantic search orders it.

    Parameters
    ----------
    top_k : int, optional
        Number of chunks kept after reranking. Defaults to
        :data:`DEFAULT_TOP_K`.

    Returns
    -------
    Dict[str, Any]
        A fresh ``{"component": ..., "params": {...}}`` reference to the default
        semantic retriever with the requested ``top_k``.
    """
    return default_semantic_retriever(top_k=top_k)


def default_agentic_retriever_prompt() -> Dict[str, Any]:
    """Return the default agentic retriever prompt reference.

    Returns
    -------
    Dict[str, Any]
        A fresh
        ``{"component": "DefaultAgenticRetrieverPrompt", "params": {}}``
        reference. The backend injects the language template.
    """
    return {
        "component": DEFAULT_AGENTIC_RETRIEVER_PROMPT_COMPONENT,
        "params": {},
    }


def default_agentic_reranker_prompt() -> Dict[str, Any]:
    """Return the default agentic reranker prompt reference.

    Returns
    -------
    Dict[str, Any]
        A fresh ``{"component": "DefaultAgenticRerankerPrompt", "params": {}}``
        reference. The backend injects the language template.
    """
    return {
        "component": DEFAULT_AGENTIC_RERANKER_PROMPT_COMPONENT,
        "params": {},
    }


def default_function_calling_llm() -> Dict[str, Any]:
    """Return the default RAG function-calling LLM reference.

    The default is the registered Qwen3 8B component, sampling at the helper
    temperature :data:`DEFAULT_RAG_HELPER_LLM_TEMPERATURE`. Its other
    parameters are left out so they resolve to the placeholders of its own
    schema: the context window and token budget are the same as in plain
    inference, and the device is the default of the shared llama.cpp device
    enum (``LLAMA_DEVICE_PLACEHOLDER``) unless the user selects another.

    Returns
    -------
    Dict[str, Any]
        A fresh ``{"component": "Qwen3_8B", "params": {...}}`` reference.
    """
    return {
        "component": FUNCTION_CALLING_LLM_COMPONENT,
        "params": copy.deepcopy(_FUNCTION_CALLING_LLM_PARAMS),
    }


def merge_rag_helper_llm_params(
    schema_defaults: Mapping[str, Any],
    caller_params: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolve the parameters of a RAG helper LLM.

    The query transformation stage and the agentic retrievers call an LLM to
    emit a structured function call, whose output must not vary between runs.
    They sample at :data:`DEFAULT_RAG_HELPER_LLM_TEMPERATURE` instead of the
    model's chat temperature; every other parameter keeps the model's schema
    default. A value the caller sent always wins, and a model that declares no
    ``temperature`` field is never handed one.

    Parameters
    ----------
    schema_defaults : Mapping[str, Any]
        The helper LLM's resolved schema placeholders.
    caller_params : Mapping[str, Any], optional
        The parameters the caller sent. Never mutated.

    Returns
    -------
    Dict[str, Any]
        ``{**schema_defaults, temperature, **caller_params}``.
    """
    helper_params = (
        {"temperature": DEFAULT_RAG_HELPER_LLM_TEMPERATURE}
        if "temperature" in schema_defaults
        else {}
    )
    return {**schema_defaults, **helper_params, **(caller_params or {})}
