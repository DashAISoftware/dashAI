from typing import Any, Literal, Type


def literal_field(value: Any) -> Type:
    """A type that admits exactly one value.

    Meant for a member of a ``union_type`` where a library takes one fixed
    value next to other shapes, such as ``whiten=False`` in scikit-learn's
    ``FastICA``, which rejects ``True``. The form offers it as a single option,
    so wrap it in ``labeled`` to name it.

    Parameters
    ----------
    value : bool, int or str
        The only value accepted.

    Returns
    -------
    type
        ``Literal[value]``, emitted in the JSON Schema as ``const``.
    """
    return Literal[value]
