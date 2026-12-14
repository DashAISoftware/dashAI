"""Vector database references and instances shared by the RAG tests."""

from typing import Any, Dict

from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity
from DashAI.back.models.RAG.retrievers.vector_database import InMemoryVectorDatabase


def vector_database_ref(
    component: str = InMemoryVectorDatabase.__name__,
    metric: str = CosineSimilarity.__name__,
    **params: Any,
) -> Dict[str, Any]:
    """Return a ``{component, params}`` reference to a vector database.

    Parameters
    ----------
    component : str
        Registered name of the vector database.
    metric : str
        Registered name of the similarity metric it ranks with.
    **params : Any
        Further parameters of the vector database.

    Returns
    -------
    Dict[str, Any]
        The reference, with the metric as a nested reference.
    """
    return {
        "component": component,
        "params": {
            "similarity_metric": {"component": metric, "params": {}},
            **params,
        },
    }


def in_memory_database(metric: Any = None) -> InMemoryVectorDatabase:
    """Return an in-memory vector database ranking with ``metric``.

    Parameters
    ----------
    metric : Any
        A metric instance; cosine when omitted.

    Returns
    -------
    InMemoryVectorDatabase
        The database, not yet built.
    """
    return InMemoryVectorDatabase(
        similarity_metric=CosineSimilarity() if metric is None else metric
    )
