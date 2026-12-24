"""move the axes of scatter, density heatmap and box plot explorations to parameters

Revision ID: 7365f6118f6d
Revises: 6ac09b35144b
Create Date: 2026-12-21 12:00:00

ScatterPlotExplorer, DensityHeatmapExplorer and BoxPlotExplorer used to read
their axes from the columns selected in the scope, by position. Each axis is
now a column field of the explorer, and the explorers take no scope:

- scatter plot and density heatmap: the first column becomes ``x_column`` and
  the second ``y_column``;
- box plot: a single column becomes ``value_column`` and ``group_column`` is
  None, as the API stores an optional column left out; with two, the first
  becomes ``group_column`` and the second ``value_column``, the roles they had.

The columns move out of ``Explorer.columns``, which is left empty, so the
saved exploration shows and runs the same plot. An exploration that already
has its new parameters, or whose columns are too few for the roles, is left
as it is. The stored artifacts are not touched.

Downgrade moves the parameters back to the scope, in the same order. A
column descriptor rebuilt that way only has its ``columnName``: the
``valueType`` and ``dataType`` the descriptor carried before the upgrade are
not kept, and the explorers never read them.

The explorer names and roles are copied here, not imported, so this revision
keeps its meaning if an explorer changes later.
"""

import json
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import sqlalchemy as sa
from alembic import op

revision: str = "7365f6118f6d"
down_revision: Union[str, None] = "6ac09b35144b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

#: For each explorer, the parameter each selected column moves to, by
#: position, and how many columns it needs at least. A box plot with one
#: column only has a value; with two, the first is the group.
_ROLES: Dict[str, Dict[int, Tuple[str, ...]]] = {
    "ScatterPlotExplorer": {2: ("x_column", "y_column")},
    "DensityHeatmapExplorer": {2: ("x_column", "y_column")},
    "BoxPlotExplorer": {
        1: ("value_column",),
        2: ("group_column", "value_column"),
    },
}

#: The parameter whose presence says the exploration has its new parameters.
_REQUIRED_ROLE: Dict[str, str] = {
    "ScatterPlotExplorer": "x_column",
    "DensityHeatmapExplorer": "x_column",
    "BoxPlotExplorer": "value_column",
}


def _load_json(raw: Any) -> Any:
    """Return a JSON value stored in a SQLite JSON column."""
    if isinstance(raw, (str, bytes, bytearray)):
        return json.loads(raw)
    return raw


def _column_name(column: Any) -> Optional[str]:
    """Read the name of a selected column descriptor, None when it has none."""
    if isinstance(column, dict):
        name = column.get("columnName")
        return name if isinstance(name, str) and name else None
    return None


def _upgraded(
    exploration_type: str, columns: Any, parameters: Any
) -> Optional[Tuple[List[Any], Dict[str, Any]]]:
    """Move an exploration's selected columns to its axis parameters.

    Parameters
    ----------
    exploration_type : str
        The explorer, one of :data:`_ROLES`.
    columns : Any
        The stored ``Explorer.columns``.
    parameters : Any
        The stored ``Explorer.parameters``.

    Returns
    -------
    Optional[Tuple[List[Any], Dict[str, Any]]]
        The new columns, empty, and parameters, or None when the exploration
        is left as it is.
    """
    if not isinstance(columns, list) or not isinstance(parameters, dict):
        return None
    if parameters.get(_REQUIRED_ROLE[exploration_type]) not in (None, ""):
        return None
    names = [_column_name(column) for column in columns]
    if any(name is None for name in names):
        return None
    roles = _ROLES[exploration_type]
    # The roles for the most columns the explorer took, and no more columns
    # than that: the scatter plot and the heatmap read the first two.
    count = max((n for n in roles if n <= len(names)), default=None)
    if count is None:
        return None
    moved = dict(parameters)
    for role, name in zip(roles[count], names[:count], strict=True):
        moved[role] = name
    # A role these columns do not fill, the box plot's group when it had one
    # column, is stored as None, the way the API stores an optional column
    # left out.
    for order in roles.values():
        for role in order:
            moved.setdefault(role, None)
    return [], moved


def _downgraded(
    exploration_type: str, columns: Any, parameters: Any
) -> Optional[Tuple[List[Any], Dict[str, Any]]]:
    """Move an exploration's axis parameters back to its selected columns.

    Parameters
    ----------
    exploration_type : str
        The explorer, one of :data:`_ROLES`.
    columns : Any
        The stored ``Explorer.columns``.
    parameters : Any
        The stored ``Explorer.parameters``.

    Returns
    -------
    Optional[Tuple[List[Any], Dict[str, Any]]]
        The columns and the parameters without the axis keys, or None when
        the exploration is left as it is.
    """
    if not isinstance(parameters, dict) or columns not in (None, []):
        return None
    if parameters.get(_REQUIRED_ROLE[exploration_type]) in (None, ""):
        return None
    roles = _ROLES[exploration_type]
    role_keys = {role for order in roles.values() for role in order}
    # The longest order whose parameters are all set: a box plot with a
    # group goes back as two columns, one without it as one.
    for count in sorted(roles, reverse=True):
        names = [parameters.get(role) for role in roles[count]]
        if all(isinstance(name, str) and name for name in names):
            break
    else:
        return None
    restored = {k: v for k, v in parameters.items() if k not in role_keys}
    return [{"columnName": name} for name in names], restored


def _rewrite(change) -> None:
    """Apply ``change`` to every exploration of the three explorers."""
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, exploration_type, columns, parameters FROM explorer "
            "WHERE exploration_type IN "
            "('ScatterPlotExplorer', 'DensityHeatmapExplorer', 'BoxPlotExplorer')"
        )
    ).all()
    for row_id, exploration_type, raw_columns, raw_parameters in rows:
        result = change(
            exploration_type, _load_json(raw_columns), _load_json(raw_parameters)
        )
        if result is None:
            continue
        columns, parameters = result
        bind.execute(
            sa.text(
                "UPDATE explorer SET columns = :columns, parameters = :parameters "
                "WHERE id = :id"
            ),
            {
                "columns": json.dumps(columns),
                "parameters": json.dumps(parameters),
                "id": row_id,
            },
        )


def upgrade() -> None:
    _rewrite(_upgraded)


def downgrade() -> None:
    _rewrite(_downgraded)
