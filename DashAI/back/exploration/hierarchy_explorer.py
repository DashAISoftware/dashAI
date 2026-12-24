"""Explorers that draw nested categories, each one inside the previous."""

from typing import TYPE_CHECKING, Any, ClassVar, Dict, Optional

from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import value_column_field
from DashAI.back.exploration.multidimensional_explorer import MultidimensionalExplorer
from DashAI.back.exploration.plotly_chart import (
    PlotlyChartMixin,
    amount_name,
    as_amounts,
    as_categories,
    chart_title,
    selected_columns,
)
from DashAI.back.types.categorical import Categorical

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

MOST_PARTS = 2000


class HierarchySchema(BaseExplorerSchema):
    """Schema of the explorers that draw nested categories.

    The levels are the selected columns, from the outer to the inner one.
    ``value_column`` sizes each part by a sum instead of by its rows.
    """

    value_column: value_column_field()  # type: ignore


class HierarchyExplorer(PlotlyChartMixin, MultidimensionalExplorer):
    """Base class for explorers that draw nested categories.

    Each selected column is a level inside the previous one. A subclass sets
    ``TRACE``, the name of the Plotly trace that draws the parts, and
    ``CHART_NAME``, which starts the title. It can also set ``part_name``,
    which writes the name of a part.
    """

    TRACE: ClassVar[str]
    CHART_NAME: ClassVar[str]
    part_name = staticmethod(str)
    SCHEMA = HierarchySchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Categorical],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 1, "max": 6},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with the column that sizes the parts.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            value_column (str, optional): Name of the numeric column that is
            added up. Defaults to None, which counts the rows.
        """
        self.value_column: Optional[str] = kwargs.get("value_column")
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw the nested categories of the selected columns.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected columns.
        explorer_info : Explorer
            Explorer record with the column names and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The figure, with one part per combination of categories.

        Raises
        ------
        ValueError
            If there is nothing to draw, an amount is negative, or there are
            too many combinations.
        """
        import json

        import plotly.graph_objects as go

        columns = selected_columns(explorer_info)
        frame = dataset.to_pandas()
        amounts = as_amounts(frame, self.value_column)
        levels = [as_categories(frame[column]) for column in columns]

        ids, labels, parents, values = [], [], [], []
        for depth in range(1, len(columns) + 1):
            totals = amounts.groupby([level.to_numpy() for level in levels[:depth]])
            totals = totals.sum()
            totals = totals[totals > 0].sort_values(ascending=False, kind="stable")
            if len(ids) + len(totals) > MOST_PARTS:
                raise ValueError(
                    f"The columns {', '.join(columns[:depth])} make more than "
                    f"{MOST_PARTS} combinations, too many to tell apart. Choose fewer "
                    "columns or columns with fewer values."
                )
            for key, total in totals.items():
                path = [key] if depth == 1 else list(key)
                ids.append(json.dumps(path, ensure_ascii=False))
                labels.append(self.part_name(path[-1]))
                parents.append(
                    json.dumps(path[:-1], ensure_ascii=False) if depth > 1 else ""
                )
                values.append(total)

        amount = amount_name(self.value_column)
        trace = {
            "type": self.TRACE,
            "ids": ids,
            "labels": labels,
            "parents": parents,
            "values": values,
            "branchvalues": "total",
            "textinfo": "label+percent root",
            "hovertemplate": (
                f"%{{label}}<br>{amount}=%{{value}}"
                "<br>%{percentRoot:.1%}<extra></extra>"
            ),
        }
        title = f"{self.CHART_NAME} of {', '.join(columns)} by {amount}"
        return go.Figure(
            data=[trace],
            layout={"title": {"text": chart_title(explorer_info, title)}},
        )
