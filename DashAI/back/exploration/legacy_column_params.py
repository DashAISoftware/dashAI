"""COMPATIBILITY (remove in a future version): LEGACY_EXPLORER_COLUMN_PARAMS.

Some explorers used to take a column as a free text parameter, the name or
the zero-based index of a dataset column, and now take it as a column field,
whose value is the column's name, sometimes under a new key. Explorations
saved before that still carry the old key and value. When one of them runs
again, ``ExplorerJob`` calls :func:`upgrade_legacy_column_params`, which
moves the value to its new key, turns an old index into the column's name and
an empty value into None, and lets the run go on as for any exploration. An
empty value where the explorer requires a column fails with a message that
says so. When an exploration carries both the old key and the new one, the
new one wins and the old one is dropped.

Everything this needs lives in this module and in its one call, tagged
``LEGACY_EXPLORER_COLUMN_PARAMS`` in ``job/explorer_job.py``. To remove it,
delete both and ``tests/back/api/test_legacy_column_params.py``, the only
tests that use an old key or an index: the regression net,
``test_explorer_column_params_net.py``, creates its explorations with the new
keys and does not depend on this module. Explorations not run again by then
keep their old key, which the explorers ignore: an optional column is then
left out, and a required one fails with the message of an exploration created
before its explorer asked for the column.
"""

from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.schema_fields import column_fields, field_title
from DashAI.back.job.base_job import JobError

if TYPE_CHECKING:
    from DashAI.back.dependencies.database.models import Explorer

#: Each explorer whose column parameters became column fields: the key that
#: held each column before, and its key now.
LEGACY_COLUMN_PARAMS: Dict[str, Dict[str, str]] = {
    "ClassOverlapExplorer": {"target_column": "target_column"},
    "ECDFPlotExplorer": {
        "color_column": "color_column",
        "facet_col": "facet_col",
        "facet_row": "facet_row",
    },
    "HistogramPlotExplorer": {
        "color_group": "color_column",
        "pattern_group": "pattern_column",
        "weight_column": "weight_column",
    },
    "MultiColumnBoxPlotExplorer": {"opposite_axis": "group_column"},
    "ParallelCategoriesExplorer": {"color_column": "color_column"},
    "ParallelCordinatesExplorer": {"color_column": "color_column"},
    "ScatterMatrixExplorer": {
        "color_group": "color_column",
        "simbol_group": "symbol_column",
    },
    "ScatterPlotExplorer": {
        "color_group": "color_column",
        "simbol_group": "symbol_column",
        "point_size": "size_column",
    },
}


def _column_name(
    explorer: "Explorer",
    key: str,
    value: Any,
    dataset_columns: List[str],
    title: str = "",
) -> Any:
    """Read an old value as the explorer used to.

    Parameters
    ----------
    explorer : Explorer
        The exploration, named in the error message.
    key : str
        The old key.
    value : Any
        Its value: a column name, a zero-based position in the dataset, or
        empty.
    dataset_columns : List[str]
        The dataset's columns, in order.
    title : str, optional
        What the form calls the parameter now, for the error message. The old
        key is not a name the user ever read.

    Returns
    -------
    Any
        The column's name, None for an empty value, or the value as it was
        when it is not an index. A name the dataset no longer has is checked,
        and reported, before the exploration runs.

    Raises
    ------
    JobError
        If an index points past the dataset's last column.
    """
    if value is None or value == "":
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        if 0 <= value < len(dataset_columns):
            return dataset_columns[value]
        raise JobError(
            f"“{title or key}” of exploration {explorer.exploration_type} "
            f"points at column {value}, and the notebook's dataset has "
            f"{len(dataset_columns)} columns. Create the exploration again to "
            "choose the column."
        )
    return value


def upgrade_legacy_column_params(
    explorer: "Explorer", dataset_columns: List[str], schema_cls: type
) -> bool:
    """Move an exploration's old column parameters to their column fields.

    Nothing happens when the explorer never took one, or when the exploration
    carries none of the old keys. An old key whose new key is also there, under
    another name, is dropped: the new key was written for the column field and
    is the one the API checked.

    Parameters
    ----------
    explorer : Explorer
        The exploration about to run. Changed in place; the caller commits.
    dataset_columns : List[str]
        The columns of the dataset it runs on, in order: an old index is a
        position here, as the explorer read it.
    schema_cls : type
        The explorer's schema, which says which column fields are required.

    Returns
    -------
    bool
        Whether the exploration changed.

    Raises
    ------
    JobError
        If an old index points past the dataset's last column, or an old
        value is empty where the explorer requires a column.
    """
    renames = LEGACY_COLUMN_PARAMS.get(explorer.exploration_type)
    if not renames:
        return False

    fields = column_fields(schema_cls)
    original = dict(explorer.parameters or {})
    parameters = dict(original)
    for old, new in renames.items():
        if old not in parameters:
            continue
        if new != old and new in parameters:
            parameters.pop(old)
            continue
        title = field_title(schema_cls, new)
        column = _column_name(
            explorer, old, parameters.pop(old), dataset_columns, title
        )
        if column is None and new in fields and fields[new].required:
            raise JobError(
                f"“{title}” of exploration {explorer.exploration_type} "
                "names no column, and the explorer requires one. Create the "
                "exploration again to choose it."
            )
        parameters[new] = column

    if parameters == original:
        return False
    explorer.parameters = parameters
    return True
