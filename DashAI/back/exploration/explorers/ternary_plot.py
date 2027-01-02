from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import point_color_field
from DashAI.back.exploration.plotly_chart import (
    PlotlyChartMixin,
    chart_title,
    complete_points,
    in_lines,
    selected_columns,
)
from DashAI.back.exploration.relationship_explorer import RelationshipExplorer
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class TernaryPlotSchema(BaseExplorerSchema):
    """Schema for TernaryPlotExplorer configuration.

    ``color_column`` colors the points.
    """

    color_column: point_color_field()  # type: ignore


class TernaryPlotExplorer(PlotlyChartMixin, RelationshipExplorer):
    """Draw how each row splits a whole into three parts.

    Each corner of the triangle is one column, and a point is closer to the
    corners with a larger share. Only the proportions count, so the parts do
    not need to add up to 1 or to 100.
    """

    DISPLAY_NAME = MultilingualString(
        en="Ternary Plot",
        es="Gráfico Ternario",
        pt="Gráfico Ternário",
        de="Dreiecksdiagramm",
        zh="三元图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Shows how each row splits a whole into three parts, such as sand, silt "
            "and clay. The closer a point is to a corner, the larger the share of that "
            "column. The three columns cannot have negative values."
        ),
        es=(
            "Muestra cómo cada fila reparte un todo en tres partes, como arena, limo y "
            "arcilla. Cuanto más cerca está un punto de una esquina, mayor es la parte "
            "de esa columna. Las tres columnas no pueden tener valores negativos."
        ),
        pt=(
            "Mostra como cada linha divide um todo em três partes, como areia, silte e "
            "argila. Quanto mais perto um ponto está de um canto, maior é a parte "
            "dessa coluna. As três colunas não podem ter valores negativos."
        ),
        de=(
            "Zeigt, wie jede Zeile ein Ganzes in drei Teile aufteilt, etwa Sand, "
            "Schluff und Ton. Je näher ein Punkt an einer Ecke liegt, desto größer ist "
            "der Anteil dieser Spalte. Die drei Spalten dürfen keine negativen Werte "
            "enthalten."
        ),
        zh=(
            "显示每一行如何将整体分为三个部分，例如沙、粉土和黏土。"
            "点越靠近某个角，该列所占份额越大。三列都不能包含负值。"
        ),
    )
    IMAGE_PREVIEW = "ternary_plot.png"

    SCHEMA = TernaryPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 3},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with the color of its points.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            color_column (str, optional): Name of the column that colors the
            points. Defaults to None.
        """
        self.color_column: Optional[str] = kwargs.get("color_column")
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw the rows that have a value in the three columns.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected columns.
        explorer_info : Explorer
            Explorer record with the column names and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The ternary plot.

        Raises
        ------
        ValueError
            If no row can be drawn, a part is negative, or the color column
            has too many categories.
        """
        import plotly.express as px

        columns = selected_columns(explorer_info)
        a, b, c = columns
        frame, color = complete_points(dataset, columns, self.color_column)
        negative = [column for column in columns if (frame[column] < 0).any()]
        if negative:
            raise ValueError(
                "The parts of a whole cannot be negative, and these columns have "
                f"negative values: {', '.join(negative)}."
            )
        frame = frame[frame[columns].sum(axis=1) > 0]
        if frame.empty:
            raise ValueError(
                "There is nothing to draw: the three columns are 0 in every row."
            )
        figure = px.scatter_ternary(
            frame,
            a=a,
            b=b,
            c=c,
            color=color,
            title=chart_title(explorer_info, f"Ternary Plot of {a}, {b} and {c}"),
        )
        figure.for_each_trace(lambda trace: trace.update(name=in_lines(trace.name)))
        corners = {
            axis: {"title": {"text": in_lines(column)}}
            for axis, column in zip(("aaxis", "baxis", "caxis"), columns, strict=True)
        }
        figure.update_layout(ternary=corners)
        return figure
