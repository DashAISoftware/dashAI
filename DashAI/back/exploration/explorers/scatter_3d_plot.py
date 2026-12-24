from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import column_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import point_color_field
from DashAI.back.exploration.plotly_chart import (
    SCENE_MARGIN,
    WHOLE_SCENE,
    PlotlyChartMixin,
    as_numbers,
    chart_title,
    complete_points,
    in_lines,
    selected_columns,
)
from DashAI.back.exploration.relationship_explorer import RelationshipExplorer
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

POINT_SIZE = 4
MOST_POINT_SIZE = 14


class Scatter3DPlotSchema(BaseExplorerSchema):
    """Schema for Scatter3DPlotExplorer configuration.

    ``color_column`` colors the points and ``size_column`` sets their size.
    """

    color_column: point_color_field()  # type: ignore
    size_column: schema_field(
        column_field(allowed_types=(Float, Integer), required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. A numeric column, without negative values, that sets the "
                "size of each point. It may also be one of the selected columns."
            ),
            es=(
                "Opcional. Una columna numérica, sin valores negativos, que define el "
                "tamaño de cada punto. Puede ser también una de las columnas "
                "seleccionadas."
            ),
            pt=(
                "Opcional. Uma coluna numérica, sem valores negativos, que define o "
                "tamanho de cada ponto. Também pode ser uma das colunas selecionadas."
            ),
            de=(
                "Optional. Eine numerische Spalte ohne negative Werte, die die Größe "
                "jedes Punkts festlegt. Sie kann auch eine der ausgewählten Spalten "
                "sein."
            ),
            zh="可选。设置每个数据点大小的数值列，不能包含负值。它也可以是所选列之一。",
        ),
        alias=MultilingualString(
            en="Point size",
            es="Tamaño de los puntos",
            pt="Tamanho dos pontos",
            de="Punktgröße",
            zh="点大小",
        ),
    )  # type: ignore


class Scatter3DPlotExplorer(PlotlyChartMixin, RelationshipExplorer):
    """Draw each row as a point in a space of three numeric columns.

    The view can be turned with the mouse. A third axis can separate groups
    that overlap in every pair of columns.
    """

    DISPLAY_NAME = MultilingualString(
        en="3D Scatter Plot",
        es="Gráfico de Dispersión 3D",
        pt="Gráfico de Dispersão 3D",
        de="3D-Streudiagramm",
        zh="三维散点图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Draws each row as a point placed by three numeric columns. Drag the chart "
            "to turn it and find groups that overlap in a flat scatter plot."
        ),
        es=(
            "Dibuja cada fila como un punto ubicado por tres columnas numéricas. "
            "Arrastra el gráfico para girarlo y encontrar grupos que se superponen en "
            "un gráfico de dispersión plano."
        ),
        pt=(
            "Desenha cada linha como um ponto posicionado por três colunas numéricas. "
            "Arraste o gráfico para girá-lo e encontrar grupos que se sobrepõem em um "
            "gráfico de dispersão plano."
        ),
        de=(
            "Zeichnet jede Zeile als Punkt, dessen Lage drei numerische Spalten "
            "bestimmen. Ziehen Sie das Diagramm, um es zu drehen und Gruppen zu "
            "finden, die sich in einem flachen Streudiagramm überlagern."
        ),
        zh=(
            "将每一行绘制为由三个数值列定位的点。拖动图表可旋转，"
            "从而发现在平面散点图中重叠的分组。"
        ),
    )
    IMAGE_PREVIEW = "scatter_3d_plot.png"

    SCHEMA = Scatter3DPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 3},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with the color and the size of its points.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            color_column (str, optional): Name of the column that colors the
            points. Defaults to None.
            size_column (str, optional): Name of the numeric column that sets
            the size of each point. Defaults to None.
        """
        self.color_column: Optional[str] = kwargs.get("color_column")
        self.size_column: Optional[str] = kwargs.get("size_column")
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
            The scatter plot in three dimensions.

        Raises
        ------
        ValueError
            If no row is complete, a size is negative, or the color column has
            too many categories.
        """
        import plotly.express as px

        columns = selected_columns(explorer_info)
        x, y, z = columns
        frame, color = complete_points(dataset, columns, self.color_column)
        size = self.size_column
        if size is not None:
            frame[size] = as_numbers(frame[size]).fillna(0)
            if (frame[size] < 0).any():
                raise ValueError(
                    f"The column '{size}' has negative values, and a point cannot have "
                    "a negative size. Choose another column or leave it empty."
                )
            if not frame[size].any():
                raise ValueError(
                    f"Every value of the column '{size}' is 0 or missing, so no point "
                    "would be seen. Choose another column or leave it empty."
                )
        figure = px.scatter_3d(
            frame,
            x=x,
            y=y,
            z=z,
            color=color,
            size=size,
            size_max=MOST_POINT_SIZE,
            title=chart_title(explorer_info, f"3D Scatter Plot of {x}, {y} and {z}"),
        )
        axes = {
            axis: {"title": {"text": in_lines(column)}}
            for axis, column in zip(("xaxis", "yaxis", "zaxis"), columns, strict=True)
        }
        figure.update_layout(scene={**WHOLE_SCENE, **axes}, margin=SCENE_MARGIN)
        figure.update_traces(marker_line_width=0)
        figure.for_each_trace(lambda trace: trace.update(name=in_lines(trace.name)))
        if size is None:
            figure.update_traces(marker_size=POINT_SIZE)
        return figure
