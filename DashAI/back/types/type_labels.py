"""English names that messages use for column types."""

TYPE_LABELS = {
    "Float": "Decimal",
    "Decimal": "Exact decimal",
    "Timestamp": "Date and time",
}


def type_label(type_name: str) -> str:
    """Return the name a message shows for a column type.

    Parameters
    ----------
    type_name : str
        The internal type name, such as ``"Float"``.

    Returns
    -------
    str
        The visible name, or ``type_name`` when both are the same.
    """
    return TYPE_LABELS.get(type_name, type_name)
