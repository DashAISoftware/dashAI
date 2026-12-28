"""What counts as a missing value, shared across DashAI.

NanRemover drops rows with missing values, and a prediction whose model
cannot handle them explains which rows and columns are missing; both must
agree on what "missing" means.
"""

from contextlib import contextmanager
from typing import TYPE_CHECKING, Dict, Iterator, List, Optional

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

# Strings that stand for a missing value in text or categorical columns.
NULL_VALUES = {
    "none",
    "null",
    "nan",
    "na",
    "n/a",
    "",
    "missing",
    "undefined",
    "<na>",
    "nil",
    ".",
}


def is_null_value(value) -> bool:
    """Whether a single value is missing: None, NaN or a null-like string.

    Parameters
    ----------
    value : object
        The value to test.

    Returns
    -------
    bool
        True for ``None``, a float NaN, or a string in ``NULL_VALUES``
        (case and surrounding spaces ignored).
    """
    import numpy as np

    if value is None:
        return True
    if isinstance(value, float) and np.isnan(value):
        return True
    return str(value).lower().strip() in NULL_VALUES


def missing_columns_by_row(
    dataset: "DashAIDataset", columns: List[str]
) -> Dict[int, List[str]]:
    """Map each row with a missing value to the columns missing in it.

    A value is missing when pandas reports it as NA, or, in an object or
    Categorical column, when it is a null-like string (see NULL_VALUES).

    Parameters
    ----------
    dataset : DashAIDataset
        The rows to inspect.
    columns : list of str
        The columns to inspect.

    Returns
    -------
    dict
        0-based row position to the names of its missing columns, in
        ``columns`` order, sorted by position; rows with nothing missing
        are left out.
    """
    from DashAI.back.types.categorical import Categorical

    frame = dataset.select_columns(columns).to_pandas()
    missing: Dict[int, List[str]] = {}
    for column in columns:
        series = frame[column]
        mask = series.isna()
        if isinstance(dataset.types.get(column), Categorical) or (
            series.dtype == object
        ):
            mask = mask | series.apply(is_null_value)
        for position in mask[mask].index:
            missing.setdefault(int(position), []).append(column)
    return dict(sorted(missing.items()))


def missing_values_message(
    dataset: "DashAIDataset", columns: List[str], limit: int = 10
) -> Optional[str]:
    """Explain which rows have missing values, or None if none do.

    Parameters
    ----------
    dataset : DashAIDataset
        The rows a model was asked to predict.
    columns : list of str
        The model's input columns.
    limit : int, optional
        How many rows to list at most. Defaults to 10.

    Returns
    -------
    str or None
        A message naming each incomplete row (numbered from 1, as the user
        sees it) and its missing columns, or None when nothing is missing.
    """
    missing = missing_columns_by_row(dataset, columns)
    if not missing:
        return None
    parts = [
        f"Row {position + 1}: {', '.join(names)}."
        for position, names in list(missing.items())[:limit]
    ]
    if len(missing) > limit:
        parts.append(f"And {len(missing) - limit} more rows.")
    return "The model cannot predict rows with missing values. " + " ".join(parts)


def missing_target_message(target: "DashAIDataset") -> Optional[str]:
    """Explain that a target has rows with no value, or None if it has none.

    Only values that are really missing count. A null-like string is a class
    like any other here, as it is for the models.

    Parameters
    ----------
    target : DashAIDataset
        The output columns of every row the session uses.

    Returns
    -------
    str or None
        A message naming the first incomplete column, how many rows it misses
        and what to do about them.
    """
    for column, count in target.to_pandas().isna().sum().items():
        if count:
            rows = "1 row" if count == 1 else f"{count} rows"
            return (
                f"The target column '{column}' has {rows} with no value. "
                "Remove them with the NaN Remover tool in a notebook of the "
                "Data module and train with the resulting dataset."
            )
    return None


@contextmanager
def naming_missing_columns(dataset: "DashAIDataset") -> Iterator[None]:
    """Name the incomplete columns if a model refuses the missing values.

    Categories are left out: a model encodes a missing one like any other, so
    they are never the reason a model refuses its data.

    Parameters
    ----------
    dataset : DashAIDataset
        The input columns of the rows that the model is given.

    Yields
    ------
    None
        Control, to train or to predict with those rows.

    Raises
    ------
    ValueError
        If the model fails on NaN and a numeric column has missing values. Any
        other failure keeps its own error.
    """
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
    from DashAI.back.types.categorical import Categorical

    try:
        yield
    except Exception as e:
        if "nan" not in str(e).lower() or not isinstance(dataset, DashAIDataset):
            raise
        columns = [
            column
            for column in dataset.column_names
            if not isinstance(dataset.types.get(column), Categorical)
        ]
        counts = {}
        for names in missing_columns_by_row(dataset, columns).values():
            for name in names:
                counts[name] = counts.get(name, 0) + 1
        if not counts:
            raise
        listed = ", ".join(
            f"{column} ({counts[column]} {'row' if counts[column] == 1 else 'rows'})"
            for column in columns
            if column in counts
        )
        raise ValueError(
            "The model does not accept missing values. Columns with no value "
            f"in some rows: {listed}. Fill them with the Simple Imputer tool or remove "
            "the rows with the NaN Remover tool in a notebook of the Data module, "
            "or choose a model that accepts missing values."
        ) from e
