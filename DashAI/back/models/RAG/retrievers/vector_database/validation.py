"""Checks shared by the vector database implementations."""

from typing import Dict, List, Tuple

import numpy as np


def held_rows(
    row_by_id: Dict[int, int], chunk_ids: List[int]
) -> Tuple[List[int], List[int]]:
    """Split ``chunk_ids`` into the ones a database holds and their rows.

    Parameters
    ----------
    row_by_id : Dict[int, int]
        Row of every chunk id the database holds.
    chunk_ids : List[int]
        Chunk ids asked for, in the order the caller wants.

    Returns
    -------
    Tuple[List[int], List[int]]
        The held chunk ids and their rows, aligned and in the order given.
        Ids the database does not hold are omitted.
    """
    held: List[int] = []
    rows: List[int] = []
    for chunk_id in chunk_ids:
        row = row_by_id.get(chunk_id)
        if row is not None:
            held.append(chunk_id)
            rows.append(row)
    return held, rows


def require_query_dimension(query: np.ndarray, dimension: int) -> None:
    """Check that a query vector has the dimension of the stored vectors.

    Parameters
    ----------
    query : np.ndarray
        Query vector, ``(dim,)`` or ``(1, dim)``.
    dimension : int
        Dimension of the stored vectors.

    Raises
    ------
    ValueError
        If the query's dimension differs, which means it was embedded with
        another model than the stored vectors.
    """
    if query.shape[-1] != dimension:
        raise ValueError(
            f"The query has {query.shape[-1]} dimensions but the stored vectors "
            f"have {dimension}."
        )


def require_matching_rows(ids: np.ndarray, vectors: np.ndarray) -> None:
    """Check that there is exactly one id per vector and at least one vector.

    Parameters
    ----------
    ids : np.ndarray
        ``(n,)`` chunk ids.
    vectors : np.ndarray
        ``(n, dim)`` matrix.

    Raises
    ------
    ValueError
        If ``vectors`` is not two-dimensional, is empty, or its row count
        differs from the number of ids.
    """
    if vectors.ndim != 2 or vectors.shape[0] == 0:
        raise ValueError(
            f"Expected a non-empty (n, dim) matrix, got shape {vectors.shape}."
        )
    if len(ids) != vectors.shape[0]:
        raise ValueError(
            f"Got {len(ids)} chunk ids for {vectors.shape[0]} vectors; the "
            "embeddings do not line up with the chunks."
        )


def require_distinct_ids(ids: np.ndarray) -> None:
    """Check that no chunk id appears twice.

    Parameters
    ----------
    ids : np.ndarray
        ``(n,)`` chunk ids.

    Raises
    ------
    ValueError
        If an id is repeated.
    """
    if len(np.unique(ids)) != len(ids):
        raise ValueError("Chunk ids must be distinct.")
