from types import SimpleNamespace

import pyarrow as pa
import pytest

from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
from DashAI.back.exploration.explorers.histogram_plot import HistogramPlotExplorer
from DashAI.back.types.value_types import Float

INFO = SimpleNamespace(columns=[{"columnName": "value"}], name=None, id=1)
NORMALIZATIONS = ["", "percent", "probability", "density", "probability density"]


def _dataset():
    table = pa.table({"value": pa.array([1.0, 2.0, 2.0, 3.0, 5.0])})
    return DashAIDataset(table, types={"value": Float(arrow_type=pa.float64())})


def _figure(histfunc, histnorm):
    explorer = HistogramPlotExplorer(histfunc=histfunc, histnorm=histnorm)
    return explorer.launch_exploration(_dataset(), INFO)


def _y_title(histfunc, histnorm):
    return _figure(histfunc, histnorm).layout.yaxis.title.text


def _hovertemplates(histfunc, histnorm):
    return [trace.hovertemplate for trace in _figure(histfunc, histnorm).data]


@pytest.mark.parametrize("histnorm", NORMALIZATIONS)
@pytest.mark.parametrize("histfunc", ["sum", "avg"])
def test_histogram_without_weight_column_has_no_none_label(histfunc, histnorm):
    title = _y_title(histfunc, histnorm)
    assert "weighted by" not in title
    assert "None" not in title
    assert title == _y_title("count", histnorm)


@pytest.mark.parametrize("histnorm", NORMALIZATIONS)
@pytest.mark.parametrize("histfunc", ["sum", "avg"])
def test_histogram_without_weight_column_has_no_none_hover(histfunc, histnorm):
    hovertemplates = _hovertemplates(histfunc, histnorm)
    for hovertemplate in hovertemplates:
        assert "weighted by" not in hovertemplate
        assert "None" not in hovertemplate
    assert hovertemplates == _hovertemplates("count", histnorm)


@pytest.mark.parametrize("histnorm", NORMALIZATIONS[1:])
def test_count_histogram_label_is_unchanged(histnorm):
    assert _y_title("count", histnorm) == histnorm
    assert _hovertemplates("count", histnorm) == [
        f"value=%{{x}}<br>{histnorm}=%{{y}}<extra></extra>"
    ]


@pytest.mark.parametrize("histfunc", ["count", "sum", "avg", "min", "max"])
def test_count_normalization_labels_read_count(histfunc):
    assert _y_title(histfunc, "") == "count"
    assert _hovertemplates(histfunc, "") == ["value=%{x}<br>count=%{y}<extra></extra>"]
