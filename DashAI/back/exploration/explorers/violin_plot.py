from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import bool_field, enum_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import group_column_field, horizontal_field
from DashAI.back.exploration.distribution_explorer import DistributionExplorer
from DashAI.back.exploration.plotly_chart import (
    PlotlyChartMixin,
    as_categories,
    as_numbers,
    chart_title,
    check_group_count,
    selected_columns,
)
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class ViolinPlotSchema(BaseExplorerSchema):
    """Schema for ViolinPlotExplorer configuration.

    ``group_column`` draws one violin per category, ``box`` draws a small box
    plot inside each one, ``points`` chooses the single values that are shown
    and ``horizontal`` lays the chart on its side.
    """

    group_column: group_column_field()  # type: ignore
    box: schema_field(
        bool_field(),
        True,
        description=MultilingualString(
            en=(
                "Draws a small box plot inside each violin, with the median and the "
                "quartiles."
            ),
            es=(
                "Dibuja un pequeño diagrama de caja dentro de cada violín, con la "
                "mediana y los cuartiles."
            ),
            pt=(
                "Desenha um pequeno diagrama de caixa dentro de cada violino, com a "
                "mediana e os quartis."
            ),
            de=(
                "Zeichnet in jede Violine ein kleines Boxdiagramm mit dem Median und "
                "den Quartilen."
            ),
            zh="在每个小提琴内绘制一个小箱线图，显示中位数和四分位数。",
        ),
        alias=MultilingualString(
            en="Inner box",
            es="Caja interior",
            pt="Caixa interior",
            de="Innere Box",
            zh="内部箱线图",
        ),
    )  # type: ignore
    points: schema_field(
        enum_field(
            ["outliers", "all", "none"],
            labels={
                "outliers": MultilingualString(
                    en="Outliers",
                    es="Valores atípicos",
                    pt="Valores atípicos",
                    de="Ausreißer",
                    zh="异常值",
                ),
                "all": MultilingualString(
                    en="All", es="Todos", pt="Todos", de="Alle", zh="全部"
                ),
                "none": MultilingualString(
                    en="None", es="Ninguno", pt="Nenhum", de="Keine", zh="无"
                ),
            },
        ),
        "outliers",
        description=MultilingualString(
            en="Which single values are drawn as points.",
            es="Qué valores individuales se dibujan como puntos.",
            pt="Quais valores individuais são desenhados como pontos.",
            de="Welche Einzelwerte als Punkte gezeichnet werden.",
            zh="哪些单个数值绘制为点。",
        ),
        alias=MultilingualString(
            en="Points shown",
            es="Puntos mostrados",
            pt="Pontos exibidos",
            de="Angezeigte Punkte",
            zh="显示的点",
        ),
    )  # type: ignore
    horizontal: horizontal_field()  # type: ignore


class ViolinPlotExplorer(PlotlyChartMixin, DistributionExplorer):
    """Draw the shape of a numeric column, whole or per category.

    The width of a violin at each value is the estimated density of the rows
    around it. Unlike a box plot, it shows whether the values gather around
    more than one point.
    """

    DISPLAY_NAME = MultilingualString(
        en="Violin Plot",
        es="Gráfico de Violín",
        pt="Gráfico de Violino",
        de="Violindiagramm",
        zh="小提琴图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Shows the shape of the distribution of a numeric column: the violin is "
            "wider where there are more rows. Choose a group column to compare one "
            "violin per category."
        ),
        es=(
            "Muestra la forma de la distribución de una columna numérica: el violín es "
            "más ancho donde hay más filas. Elige una columna de grupo para comparar "
            "un violín por categoría."
        ),
        pt=(
            "Mostra a forma da distribuição de uma coluna numérica: o violino é mais "
            "largo onde há mais linhas. Escolha uma coluna de grupo para comparar um "
            "violino por categoria."
        ),
        de=(
            "Zeigt die Form der Verteilung einer numerischen Spalte: Die Violine ist "
            "dort breiter, wo es mehr Zeilen gibt. Wählen Sie eine Gruppenspalte, um "
            "eine Violine pro Kategorie zu vergleichen."
        ),
        zh=(
            "显示数值列的分布形状：行数越多的地方，小提琴越宽。"
            "选择分组列可按类别比较各个小提琴。"
        ),
    )
    IMAGE_PREVIEW = "violin_plot.png"

    SCHEMA = ViolinPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with its groups and what each violin shows.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            group_column (str, optional): Name of the categorical column with
            the groups. Defaults to None.
            box (bool, optional): Whether to draw the inner box plot.
            Defaults to True.
            points (str, optional): One of ``"outliers"``, ``"all"`` or
            ``"none"``. Defaults to ``"outliers"``.
            horizontal (bool, optional): Whether the values run from left to
            right. Defaults to False.
        """
        self.group_column: Optional[str] = kwargs.get("group_column")
        self.box: bool = kwargs.get("box", True)
        self.points: str = kwargs.get("points", "outliers")
        self.horizontal: bool = kwargs.get("horizontal", False)
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw one violin for the column, or one per group.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected column.
        explorer_info : Explorer
            Explorer record with the column name and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The violin plot.

        Raises
        ------
        ValueError
            If the column has no numbers, or if there are too many groups.
        """
        import pandas as pd
        import plotly.express as px

        column = selected_columns(explorer_info)[0]
        frame = dataset.to_pandas()
        drawn = pd.DataFrame({column: as_numbers(frame[column])})
        group = self.group_column
        if group is not None:
            drawn[group] = as_categories(frame[group])
        drawn = drawn.dropna(subset=[column])
        if drawn.empty:
            raise ValueError(
                f"There is nothing to draw: the column '{column}' has no numbers."
            )
        if group is not None:
            check_group_count(drawn[group].nunique(), group)

        title = f"Violin Plot of {column}"
        if group is not None:
            title += f" by {group}"
        figure = px.violin(
            drawn,
            x=column if self.horizontal else group,
            y=group if self.horizontal else column,
            color=group,
            box=self.box,
            points=False if self.points == "none" else self.points,
            orientation="h" if self.horizontal else "v",
            title=chart_title(explorer_info, title),
        )
        if group is not None:
            figure.update_layout(showlegend=False)
        return figure
