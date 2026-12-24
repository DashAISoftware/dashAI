"""The axes of scatter, density heatmap and box plot move to their parameters."""

import json

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

_BASE_REVISION = "6ac09b35144b"
_REVISION = "7365f6118f6d"


def _config(db_path):
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return alembic_cfg


def _column(name, value_type="Float", data_type="float64"):
    return {"columnName": name, "valueType": value_type, "dataType": data_type}


#: id -> (exploration_type, columns, parameters), as an older version saved
#: them.
_ROWS = {
    1: (
        "ScatterPlotExplorer",
        [_column("petal"), _column("sepal")],
        {"color_column": "species", "symbol_column": None, "size_column": None},
    ),
    2: ("DensityHeatmapExplorer", [_column("a"), _column("b")], {"nbinsx": 10}),
    3: ("BoxPlotExplorer", [_column("value")], {"horizontal": True}),
    4: (
        "BoxPlotExplorer",
        [_column("group", "Integer", "int64"), _column("value")],
        {"horizontal": False, "points": "all"},
    ),
    # Not one of the three: untouched.
    5: ("HistogramPlotExplorer", [_column("a")], {"nbins": None}),
    # Already has its axes: untouched.
    6: ("ScatterPlotExplorer", [], {"x_column": "a", "y_column": "b"}),
    # Too few columns for the axes: untouched, and fails when it runs again.
    7: ("ScatterPlotExplorer", [_column("a")], {}),
    # A descriptor without a column name: untouched.
    8: (
        "BoxPlotExplorer",
        [{"valueType": "Float", "dataType": "float64"}],
        {"horizontal": False},
    ),
    # Created with its value column and no group, as the API stores it:
    # untouched by the upgrade.
    9: (
        "BoxPlotExplorer",
        [],
        {
            "horizontal": False,
            "points": "outliers",
            "value_column": "value",
            "group_column": None,
        },
    ),
}


def _seed(engine):
    # SQLite does not enforce the notebook foreign key here, so the
    # explorations need no notebook row.
    with engine.begin() as connection:
        for row_id, (kind, columns, parameters) in _ROWS.items():
            connection.execute(
                sa.text(
                    "INSERT INTO explorer (id, notebook_id, created, "
                    "last_modified, columns, exploration_type, parameters, "
                    "status) VALUES (:id, 1, CURRENT_TIMESTAMP, "
                    "CURRENT_TIMESTAMP, :columns, :kind, :parameters, "
                    "'FINISHED')"
                ),
                {
                    "id": row_id,
                    "columns": json.dumps(columns),
                    "kind": kind,
                    "parameters": json.dumps(parameters),
                },
            )


def _rows(engine):
    with engine.connect() as connection:
        return {
            row_id: (json.loads(columns), json.loads(parameters))
            for row_id, columns, parameters in connection.execute(
                sa.text("SELECT id, columns, parameters FROM explorer")
            ).all()
        }


def test_upgrade_moves_the_selected_columns_to_the_axes(tmp_path):
    db_path = tmp_path / "test.db"
    alembic_cfg = _config(db_path)
    command.upgrade(alembic_cfg, _BASE_REVISION)
    engine = sa.create_engine(f"sqlite:///{db_path}")
    _seed(engine)

    command.upgrade(alembic_cfg, _REVISION)
    rows = _rows(engine)
    engine.dispose()

    assert rows[1] == (
        [],
        {
            "color_column": "species",
            "symbol_column": None,
            "size_column": None,
            "x_column": "petal",
            "y_column": "sepal",
        },
    )
    assert rows[2] == ([], {"nbinsx": 10, "x_column": "a", "y_column": "b"})
    assert rows[3] == (
        [],
        {"horizontal": True, "value_column": "value", "group_column": None},
    )
    assert rows[4] == (
        [],
        {
            "horizontal": False,
            "points": "all",
            "group_column": "group",
            "value_column": "value",
        },
    )
    for untouched in (5, 6, 7, 8, 9):
        columns, parameters = _ROWS[untouched][1:]
        assert rows[untouched] == (columns, parameters)


def test_downgrade_puts_the_axes_back_in_the_scope_in_their_order(tmp_path):
    db_path = tmp_path / "test.db"
    alembic_cfg = _config(db_path)
    command.upgrade(alembic_cfg, _BASE_REVISION)
    engine = sa.create_engine(f"sqlite:///{db_path}")
    _seed(engine)

    command.upgrade(alembic_cfg, _REVISION)
    command.downgrade(alembic_cfg, _BASE_REVISION)
    rows = _rows(engine)
    engine.dispose()

    def names(columns):
        return [column["columnName"] for column in columns]

    for row_id in (1, 2, 3, 4):
        columns, parameters = _ROWS[row_id][1:]
        assert names(rows[row_id][0]) == names(columns)
        assert rows[row_id][1] == parameters
    # Created with its axes, it goes back to the scope too.
    assert rows[6] == ([{"columnName": "a"}, {"columnName": "b"}], {})
    # Without a group it goes back as one column, and the None group goes too.
    assert rows[9] == (
        [{"columnName": "value"}],
        {"horizontal": False, "points": "outliers"},
    )
    for untouched in (5, 7, 8):
        columns, parameters = _ROWS[untouched][1:]
        assert rows[untouched] == (columns, parameters)
