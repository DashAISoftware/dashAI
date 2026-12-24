from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import bool_field, column_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import cells_field
from DashAI.back.exploration.plotly_chart import (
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


class ContourPlotSchema(BaseExplorerSchema):
    """Schema for ContourPlotExplorer configuration.

    ``value_column`` draws the average of a third column instead of the number
    of rows, ``cells`` sets how fine the grid is and ``filled`` colors the
    space between the lines.
    """

    value_column: schema_field(
        column_field(allowed_types=(Float, Integer), required=False, scope="outside"),
        None,
        description=MultilingualString(
            en=(
                "Optional. A third numeric column whose average is drawn. Leave it "
                "empty to draw where there are more rows. It cannot be one of the "
                "selected columns."
            ),
            es=(
                "Opcional. Una tercera columna numérica cuyo promedio se dibuja. "
                "Déjala vacía para dibujar dónde hay más filas. No puede ser una de "
                "las columnas seleccionadas."
            ),
            pt=(
                "Opcional. Uma terceira coluna numérica cuja média é desenhada. Deixe "
                "vazia para desenhar onde há mais linhas. Não pode ser uma das colunas "
                "selecionadas."
            ),
            de=(
                "Optional. Eine dritte numerische Spalte, deren Durchschnitt "
                "gezeichnet wird. Leer lassen, um zu zeichnen, wo es mehr Zeilen gibt. "
                "Sie darf keine der ausgewählten Spalten sein."
            ),
            zh=(
                "可选。绘制其平均值的第三个数值列。留空则绘制行数较多的区域。"
                "它不能是所选列之一。"
            ),
        ),
        alias=MultilingualString(
            en="Value column",
            es="Columna de valor",
            pt="Coluna de valor",
            de="Wertspalte",
            zh="数值列",
        ),
    )  # type: ignore
    cells: cells_field()  # type: ignore
    filled: schema_field(
        bool_field(),
        True,
        description=MultilingualString(
            en="Colors the space between the lines. Without it, only the lines appear.",
            es="Colorea el espacio entre las líneas. Si no, solo aparecen las líneas.",
            pt="Colore o espaço entre as linhas. Sem isso, só aparecem as linhas.",
            de="Färbt den Raum zwischen den Linien. Sonst erscheinen nur die Linien.",
            zh="为线条之间的区域着色。否则只显示线条。",
        ),
        alias=MultilingualString(
            en="Fill with color",
            es="Rellenar con color",
            pt="Preencher com cor",
            de="Mit Farbe füllen",
            zh="填充颜色",
        ),
    )  # type: ignore


class ContourPlotExplorer(PlotlyChartMixin, RelationshipExplorer):
    """Draw two numeric columns as a map with lines of equal level.

    The lines join the places with the same number of rows, or with the same
    average of a third column, like the heights of a map. It reads better than
    a scatter plot when the points cover each other.
    """

    DISPLAY_NAME = MultilingualString(
        en="Contour Plot",
        es="Gráfico de Contornos",
        pt="Gráfico de Contornos",
        de="Konturdiagramm",
        zh="等高线图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Draws two numeric columns like the heights of a map, with lines that join "
            "the places of equal level. The level is the number of rows, or the "
            "average of a third column if you choose one."
        ),
        es=(
            "Dibuja dos columnas numéricas como las alturas de un mapa, con líneas que "
            "unen los lugares de igual nivel. El nivel es la cantidad de filas, o el "
            "promedio de una tercera columna si eliges una."
        ),
        pt=(
            "Desenha duas colunas numéricas como as alturas de um mapa, com linhas que "
            "unem os lugares de mesmo nível. O nível é a quantidade de linhas, ou a "
            "média de uma terceira coluna se você escolher uma."
        ),
        de=(
            "Zeichnet zwei numerische Spalten wie die Höhen einer Landkarte, mit "
            "Linien, die Stellen gleicher Höhe verbinden. Die Höhe ist die Anzahl der "
            "Zeilen oder der Durchschnitt einer dritten Spalte, wenn Sie eine wählen."
        ),
        zh=(
            "像地图的高度一样绘制两个数值列，用线条连接等级相同的位置。"
            "等级是行数，如果选择了第三列，则是该列的平均值。"
        ),
    )
    IMAGE_PREVIEW = "contour_plot.png"

    SCHEMA = ContourPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 2},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with what it draws and its grid.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            value_column (str, optional): Name of the numeric column that is
            averaged. Defaults to None, which counts the rows.
            cells (int, optional): Cells per axis. Defaults to None, which
            chooses them from the number of rows.
            filled (bool, optional): Whether to color the space between the
            lines. Defaults to True.
        """
        self.value_column: Optional[str] = kwargs.get("value_column")
        self.cells: Optional[int] = kwargs.get("cells")
        self.filled: bool = kwargs.get("filled", True)
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw the level lines of the two selected columns.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected columns.
        explorer_info : Explorer
            Explorer record with the column names and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The contour plot.

        Raises
        ------
        ValueError
            If no row is complete, or if one of the columns has a single value.
        """
        import plotly.graph_objects as go

        x, y = selected_columns(explorer_info)
        value = self.value_column
        needed = [x, y] if value is None else [x, y, value]
        frame, _ = complete_points(dataset, needed, None)
        across, along, levels = grid_of(frame, x, y, value, self.cells)
        level = "count" if value is None else f"average of {value}"
        return go.Figure(
            data=go.Contour(
                x=across,
                y=along,
                z=levels,
                coloraxis="coloraxis",
                contours_coloring="fill" if self.filled else "lines",
                line_smoothing=0.85,
                hovertemplate=(
                    f"{x}=%{{x}}<br>{y}=%{{y}}<br>{level}=%{{z}}<extra></extra>"
                ),
            ),
            layout={
                "title": {
                    "text": chart_title(explorer_info, f"Contour Plot of {x} and {y}")
                },
                "xaxis": {"title": {"text": x}},
                "yaxis": {"title": {"text": y}},
                "coloraxis": {
                    "colorscale": default_color_scale(levels),
                    "colorbar": {"title": {"text": in_lines(level), "side": "right"}},
                },
            },
        )
