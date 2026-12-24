from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import bool_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import cells_field
from DashAI.back.exploration.plotly_chart import (
    SCENE_MARGIN,
    WHOLE_SCENE,
    PlotlyChartMixin,
    chart_title,
    complete_points,
    default_color_scale,
    grid_of,
    in_lines,
    selected_columns,
)
from DashAI.back.exploration.relationship_explorer import RelationshipExplorer
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class SurfacePlotSchema(BaseExplorerSchema):
    """Schema for SurfacePlotExplorer configuration.

    ``cells`` sets how fine the grid is, and ``fill_gaps`` estimates the cells
    without rows from their neighbors.
    """

    cells: cells_field()  # type: ignore
    fill_gaps: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en=(
                "Estimates the height of the cells without rows from the cells around "
                "them. Without it, the surface has holes where there is no data."
            ),
            es=(
                "Estima la altura de las celdas sin filas a partir de las celdas "
                "vecinas. Si no, la superficie tiene huecos donde no hay datos."
            ),
            pt=(
                "Estima a altura das células sem linhas a partir das células vizinhas. "
                "Caso contrário, a superfície tem buracos onde não há dados."
            ),
            de=(
                "Schätzt die Höhe der Zellen ohne Zeilen aus den Zellen um sie herum. "
                "Sonst hat die Fläche Löcher, wo keine Daten vorliegen."
            ),
            zh="根据周围的单元格估算没有行的单元格的高度。否则，没有数据的地方曲面会有空洞。",
        ),
        alias=MultilingualString(
            en="Fill gaps",
            es="Rellenar huecos",
            pt="Preencher lacunas",
            de="Lücken füllen",
            zh="填补空缺",
        ),
    )  # type: ignore


class SurfacePlotExplorer(PlotlyChartMixin, RelationshipExplorer):
    """Draw the average of a column as a surface over two others.

    The first two columns are divided into a grid, and the height of each cell
    is the average of the third column in its rows. It shows peaks and valleys
    that a pair of flat charts would hide.
    """

    DISPLAY_NAME = MultilingualString(
        en="3D Surface Plot",
        es="Gráfico de Superficie 3D",
        pt="Gráfico de Superfície 3D",
        de="3D-Oberflächendiagramm",
        zh="三维曲面图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Shows how a numeric column changes with two others. The first two "
            "selected columns are the floor, divided into cells, and the height is the "
            "average of the third in each cell. Drag the chart to turn it."
        ),
        es=(
            "Muestra cómo cambia una columna numérica según otras dos. Las dos "
            "primeras columnas seleccionadas son el piso, dividido en celdas, y la "
            "altura es el promedio de la tercera en cada celda. Arrastra el gráfico "
            "para girarlo."
        ),
        pt=(
            "Mostra como uma coluna numérica muda conforme outras duas. As duas "
            "primeiras colunas selecionadas são o piso, dividido em células, e a "
            "altura é a média da terceira em cada célula. Arraste o gráfico para "
            "girá-lo."
        ),
        de=(
            "Zeigt, wie sich eine numerische Spalte mit zwei anderen ändert. Die "
            "ersten beiden ausgewählten Spalten bilden den in Zellen aufgeteilten "
            "Boden, und die Höhe ist der Durchschnitt der dritten in jeder Zelle. "
            "Ziehen Sie das Diagramm, um es zu drehen."
        ),
        zh=(
            "显示一个数值列如何随另外两列变化。所选的前两列构成划分为单元格的底面，"
            "高度是第三列在每个单元格中的平均值。拖动图表可旋转。"
        ),
    )
    IMAGE_PREVIEW = "surface_plot.png"

    SCHEMA = SurfacePlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 3},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with its grid.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            cells (int, optional): Cells per axis. Defaults to None, which
            chooses them from the number of rows.
            fill_gaps (bool, optional): Whether to estimate the cells without
            rows. Defaults to False.
        """
        self.cells: Optional[int] = kwargs.get("cells")
        self.fill_gaps: bool = kwargs.get("fill_gaps", False)
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw the average of the third column over the first two.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected columns.
        explorer_info : Explorer
            Explorer record with the column names and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The surface.

        Raises
        ------
        ValueError
            If no row is complete, or if one of the first two columns has a
            single value.
        """
        import plotly.graph_objects as go

        columns = selected_columns(explorer_info)
        x, y, z = columns
        frame, _ = complete_points(dataset, columns, None)
        across, along, heights = grid_of(frame, x, y, z, self.cells)
        title = f"3D Surface Plot of {z} over {x} and {y}"
        return go.Figure(
            data=go.Surface(
                x=across,
                y=along,
                z=heights,
                connectgaps=self.fill_gaps,
                coloraxis="coloraxis",
                hovertemplate=(
                    f"{x}=%{{x}}<br>{y}=%{{y}}<br>average of {z}=%{{z}}<extra></extra>"
                ),
            ),
            layout={
                "title": {"text": chart_title(explorer_info, title)},
                "scene": {
                    **WHOLE_SCENE,
                    "xaxis": {"title": {"text": in_lines(x)}},
                    "yaxis": {"title": {"text": in_lines(y)}},
                    "zaxis": {"title": {"text": in_lines(z)}},
                },
                "margin": SCENE_MARGIN,
                "coloraxis": {
                    "colorscale": default_color_scale(heights),
                    "colorbar": {
                        "title": {"text": in_lines(f"average of {z}"), "side": "right"}
                    },
                },
            },
        )
