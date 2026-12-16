"""Saving and loading a vector database's index together with its row keys.

A vector index addresses its vectors by chunk id, and a chunk id is an ordinal of
the current chunk set that is never written to disk. What identifies a stored row
for good is the pair ``(document id, position in the document)``. The index folder
therefore holds, next to the database's own files, a ``keys`` array with that pair
for every row, and a load only goes ahead when the keys equal those of the chunk
set being indexed: an index built over other chunks would answer with the wrong
text, and must never be used silently.
"""

import os
from typing import Final

import numpy as np

from DashAI.back.core.atomic import atomic_open
from DashAI.back.models.RAG.exceptions import RAGVectorIndexLoadError
from DashAI.back.models.RAG.retrievers.vector_database.base_vector_database import (
    BaseVectorDatabase,
)

#: Name of the file holding the ``(document id, position)`` key of every row.
KEYS_FILENAME: Final[str] = "keys.npy"


def save_vector_index(
    database: BaseVectorDatabase, directory: str, keys: np.ndarray
) -> None:
    """Save a built index and the keys of its rows into ``directory``.

    The keys are written last and atomically, and their presence is what marks
    the index as complete: a job killed while the index was being written leaves
    a folder that :func:`load_vector_index` treats as absent.

    Parameters
    ----------
    database : BaseVectorDatabase
        A database that persists its index and has been built.
    directory : str
        Folder that will hold the index.
    keys : np.ndarray
        ``(n, 2)`` array with the ``(document id, position)`` of every row, in
        the order the database was built.
    """
    database.save(directory)
    with atomic_open(os.path.join(directory, KEYS_FILENAME), "wb") as handle:
        np.save(handle, keys)


def load_vector_index(
    database: BaseVectorDatabase, directory: str, keys: np.ndarray, ids: np.ndarray
) -> bool:
    """Load the index saved in ``directory`` when it matches the chunk set.

    Parameters
    ----------
    database : BaseVectorDatabase
        A database that persists its index.
    directory : str
        Folder :func:`save_vector_index` wrote.
    keys : np.ndarray
        ``(n, 2)`` array with the ``(document id, position)`` of every row of the
        chunk set being indexed.
    ids : np.ndarray
        ``(n,)`` chunk ids of the same rows.

    Returns
    -------
    bool
        ``True`` when the index was loaded, ``False`` when the folder holds no
        completed index and the caller has to build one.

    Raises
    ------
    RAGVectorIndexLoadError
        If the saved keys are unreadable or differ from ``keys``, or the
        database cannot read its files.
    """
    keys_path = os.path.join(directory, KEYS_FILENAME)
    if not os.path.isfile(keys_path):
        return False
    try:
        stored = np.load(keys_path)
    except (OSError, ValueError) as exc:
        raise RAGVectorIndexLoadError(
            f"Failed to load the vector index keys from {keys_path}: {exc}"
        ) from exc
    if stored.shape != keys.shape or not np.array_equal(stored, keys):
        raise RAGVectorIndexLoadError(
            f"The vector index in {directory} was built over different chunks "
            "than the chunk set being indexed; remove the folder to rebuild it."
        )
    database.load(directory, ids)
    return True
