"""Keep a path built from outside input inside the folder it belongs to."""

from pathlib import Path
from typing import Optional, Union


def resolve_inside(
    base: Union[str, Path], relative: Union[str, Path]
) -> Optional[Path]:
    """Resolve ``relative`` under ``base``, or ``None`` if it leaves ``base``.

    ``resolve()`` collapses ``..`` and follows symlinks, so the check sees the
    real target. An absolute path, a drive letter or, on Windows, a backslash
    that climbs out of ``base`` all resolve outside it and are refused.

    Parameters
    ----------
    base : str or Path
        The folder the result must stay in.
    relative : str or Path
        The path taken from a request, a file or a component.

    Returns
    -------
    Path or None
        The resolved path inside ``base``, or ``None`` when it is outside.
    """
    root = Path(base).resolve()
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root):
        return None
    return candidate
