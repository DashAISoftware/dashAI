from types import SimpleNamespace

import pandas as pd
import pytest

from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset
from DashAI.back.exploration.explorers.multibox_plot import MultiColumnBoxPlotExplorer
from DashAI.back.exploration.explorers.parallel_cordinates import (
    ParallelCordinatesExplorer,
)
from DashAI.back.exploration.explorers.scatter_matrix import ScatterMatrixExplorer

COLUMNS = ["flipper_length_mm", "body mass", "sex"]


def _figure(explorer, columns):
    frame = pd.DataFrame({name: [1.0, 2.0, 3.0] for name in columns})
    info = SimpleNamespace(
        columns=[{"columnName": name} for name in columns], name=None, id=1
    )
    return explorer.launch_exploration(to_dashai_dataset(frame), info)


@pytest.mark.parametrize(
    ("columns", "title"),
    [
        (COLUMNS[:1], "Boxplot of flipper_length_mm"),
        (COLUMNS, "Boxplot of 3 columns"),
    ],
)
def test_the_box_plot_names_its_only_column(columns, title):
    assert _figure(MultiColumnBoxPlotExplorer(), columns).layout.title.text == title


def test_the_parallel_coordinates_title_is_spelled_right():
    figure = _figure(ParallelCordinatesExplorer(), COLUMNS)

    assert figure.layout.title.text == "Parallel Coordinates Plot of 3 columns"


def test_the_scatter_matrix_breaks_long_names_on_its_vertical_axes():
    figure = _figure(ScatterMatrixExplorer(), COLUMNS)

    assert figure.layout.yaxis.title.text == "flipper_<br>length_mm"
    assert figure.layout.yaxis2.title.text == "body mass"
    assert figure.layout.yaxis3.title.text == "sex"
    assert [item.label for item in figure.data[0].dimensions] == COLUMNS
