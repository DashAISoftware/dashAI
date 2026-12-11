"""Copies of the files an entity keeps under its stored path.

A failed upload or parse leaves an entity with an empty ``file_path``, and
``Path("")`` is the current working directory. Every copy made from a stored
path goes through these helpers, so such a path is refused before anything
is written instead of copying the backend's working directory.
"""

import shutil
from pathlib import Path
from typing import Optional, Union

StoredPath = Union[str, Path, None]


class StoredPathError(FileNotFoundError):
    """A stored path that names no files to copy."""


def _stored_path_problem(path: StoredPath, directory: bool) -> Optional[str]:
    """Explain why a stored path cannot be copied from.

    Parameters
    ----------
    path : str, Path or None
        The path read from the entity row.
    directory : bool
        Whether the path must be a directory.

    Returns
    -------
    str or None
        The reason, or None when the path can be copied from.
    """
    if path is None or not str(path).strip():
        return "The stored path is empty."
    source = Path(path)
    if not source.is_absolute():
        return f"The stored path '{path}' is relative to the working directory."
    if not source.exists():
        return f"The stored path '{path}' does not exist."
    if directory and not source.is_dir():
        return f"The stored path '{path}' is not a directory."
    return None


def is_stored_path(path: StoredPath) -> bool:
    """Tell whether a stored file or directory can be copied from.

    Parameters
    ----------
    path : str, Path or None
        The path read from the entity row.

    Returns
    -------
    bool
        True when the path is absolute and exists.
    """
    return _stored_path_problem(path, directory=False) is None


def is_stored_directory(path: StoredPath) -> bool:
    """Tell whether a stored directory can be copied from.

    Parameters
    ----------
    path : str, Path or None
        The path read from the entity row.

    Returns
    -------
    bool
        True when the path is absolute and an existing directory.
    """
    return _stored_path_problem(path, directory=True) is None


def require_stored_path(path: StoredPath, directory: bool = False) -> Path:
    """Return a stored path that can be copied from.

    Parameters
    ----------
    path : str, Path or None
        The path read from the entity row.
    directory : bool
        Whether the path must be a directory.

    Returns
    -------
    Path
        The path.

    Raises
    ------
    StoredPathError
        If the path is empty, relative, missing, or not a directory when one
        is required.
    """
    problem = _stored_path_problem(path, directory)
    if problem is not None:
        raise StoredPathError(problem)
    return Path(str(path))


def copy_stored_tree(
    source: StoredPath, destination: Union[str, Path], dirs_exist_ok: bool = False
) -> Path:
    """Copy a stored directory.

    Parameters
    ----------
    source : str, Path or None
        The stored directory.
    destination : str or Path
        Where the copy goes.
    dirs_exist_ok : bool
        Whether the copy may write into an existing ``destination``.

    Returns
    -------
    Path
        The destination.

    Raises
    ------
    StoredPathError
        If ``source`` is not a stored directory; nothing is written then.
    """
    stored = require_stored_path(source, directory=True)
    return Path(shutil.copytree(stored, destination, dirs_exist_ok=dirs_exist_ok))


def copy_stored_entry(source: StoredPath, destination: Union[str, Path]) -> Path:
    """Copy a stored file or directory.

    Parameters
    ----------
    source : str, Path or None
        The stored file or directory.
    destination : str or Path
        Where the copy goes.

    Returns
    -------
    Path
        The destination.

    Raises
    ------
    StoredPathError
        If ``source`` is not a stored path; nothing is written then.
    """
    stored = require_stored_path(source)
    if stored.is_dir():
        return Path(shutil.copytree(stored, destination))
    return Path(shutil.copy2(stored, destination))
