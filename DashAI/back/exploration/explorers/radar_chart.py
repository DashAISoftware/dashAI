from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import bool_field, enum_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import group_column_field
from DashAI.back.exploration.multidimensional_explorer import MultidimensionalExplorer
from DashAI.back.exploration.plotly_chart import (
    PlotlyChartMixin,
    as_categories,
    as_numbers,
    chart_title,
    check_group_count,
    in_lines,
    selected_columns,
)
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

MOST_OUTLINES = 20
LEAST_SIDE = 80
LETTER_WIDTH = 7


class RadarChartSchema(BaseExplorerSchema):
    """Schema for RadarChartExplorer configuration.

    ``group_column`` draws one outline per category, ``statistic`` chooses the
    value that sums up each column and ``same_scale`` puts every column
    between its own minimum and maximum.
    """

    group_column: group_column_field()  # type: ignore
    statistic: schema_field(
        enum_field(
            ["mean", "median"],
            labels={
                "mean": MultilingualString(
                    en="Average",
                    es="Promedio",
                    pt="Média",
                    de="Durchschnitt",
                    zh="平均值",
                ),
                "median": MultilingualString(
                    en="Median", es="Mediana", pt="Mediana", de="Median", zh="中位数"
                ),
            },
        ),
        "mean",
        description=MultilingualString(
            en="The value that sums up each column in each group.",
            es="El valor que resume cada columna en cada grupo.",
            pt="O valor que resume cada coluna em cada grupo.",
            de="Der Wert, der jede Spalte in jeder Gruppe zusammenfasst.",
            zh="在每个组中概括每一列的数值。",
        ),
        alias=MultilingualString(
            en="Statistic",
            es="Estadístico",
            pt="Estatística",
            de="Kennzahl",
            zh="统计量",
        ),
    )  # type: ignore
    same_scale: schema_field(
        bool_field(),
        True,
        description=MultilingualString(
            en=(
                "Places each column between 0, its lowest value, and 1, its highest, "
                "so columns with different units can be compared. The real value is "
                "shown when you hover over a point."
            ),
            es=(
                "Ubica cada columna entre 0, su valor más bajo, y 1, el más alto, para "
                "poder comparar columnas con unidades distintas. El valor real se "
                "muestra al pasar el cursor sobre un punto."
            ),
            pt=(
                "Coloca cada coluna entre 0, o seu valor mais baixo, e 1, o mais alto, "
                "para comparar colunas com unidades diferentes. O valor real aparece "
                "ao passar o cursor sobre um ponto."
            ),
            de=(
                "Setzt jede Spalte zwischen 0, ihren niedrigsten Wert, und 1, ihren "
                "höchsten, damit Spalten mit verschiedenen Einheiten vergleichbar "
                "sind. Der echte Wert erscheint, wenn Sie auf einen Punkt zeigen."
            ),
            zh=(
                "将每一列放在0（最低值）和1（最高值）之间，以便比较单位不同的列。"
                "将鼠标悬停在点上可查看实际数值。"
            ),
        ),
        alias=MultilingualString(
            en="Same scale",
            es="Misma escala",
            pt="Mesma escala",
            de="Gleiche Skala",
            zh="统一刻度",
        ),
    )  # type: ignore


class RadarChartExplorer(PlotlyChartMixin, MultidimensionalExplorer):
    """Compare several numeric columns at once, with one outline per group.

    Each selected column is a spoke, and each outline joins the average or the
    median of a group in every column. It gives the profile of each group at
    a glance.
    """

    DISPLAY_NAME = MultilingualString(
        en="Radar Chart",
        es="Gráfico de Radar",
        pt="Gráfico de Radar",
        de="Netzdiagramm",
        zh="雷达图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Compares three or more numeric columns at once around a circle. Choose a "
            "group column to draw one outline per category and see how their profiles "
            "differ."
        ),
        es=(
            "Compara tres o más columnas numéricas a la vez alrededor de un círculo. "
            "Elige una columna de grupo para dibujar un contorno por categoría y ver "
            "en qué se diferencian sus perfiles."
        ),
        pt=(
            "Compara três ou mais colunas numéricas ao mesmo tempo em volta de um "
            "círculo. Escolha uma coluna de grupo para desenhar um contorno por "
            "categoria e ver em que os seus perfis diferem."
        ),
        de=(
            "Vergleicht drei oder mehr numerische Spalten gleichzeitig rund um einen "
            "Kreis. Wählen Sie eine Gruppenspalte, um einen Umriss pro Kategorie zu "
            "zeichnen und die Unterschiede ihrer Profile zu sehen."
        ),
        zh=(
            "围绕一个圆同时比较三个或更多数值列。选择分组列可为每个类别绘制一个轮廓，"
            "查看它们的差异。"
        ),
    )
    IMAGE_PREVIEW = "radar_chart.png"

    SCHEMA = RadarChartSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 3, "max": 20},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with its groups and its scale.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            group_column (str, optional): Name of the categorical column with
            the groups. Defaults to None.
            statistic (str, optional): ``"mean"`` or ``"median"``. Defaults to
            ``"mean"``.
            same_scale (bool, optional): Whether each column goes from its
            minimum to its maximum. Defaults to True.
        """
        self.group_column: Optional[str] = kwargs.get("group_column")
        self.statistic: str = kwargs.get("statistic", "mean")
        self.same_scale: bool = kwargs.get("same_scale", True)
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw one outline for all the rows, or one per group.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected columns.
        explorer_info : Explorer
            Explorer record with the column names and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The radar chart.

        Raises
        ------
        ValueError
            If a column has no numbers, or if there are too many groups.
        """
        import plotly.graph_objects as go

        columns = selected_columns(explorer_info)
        frame = dataset.to_pandas()
        numbers = frame[columns].apply(as_numbers)
        empty = [column for column in columns if numbers[column].isna().all()]
        if empty:
            raise ValueError(
                f"These columns have no numbers to draw: {', '.join(empty)}."
            )
        if self.group_column is None:
            summary = numbers.agg([self.statistic])
        else:
            groups = as_categories(frame[self.group_column])
            check_group_count(groups.nunique(), self.group_column, MOST_OUTLINES)
            summary = numbers.groupby(groups.to_numpy()).agg(self.statistic)

        drawn = summary
        if self.same_scale:
            low, high = numbers.min(), numbers.max()
            drawn = (summary - low) / (high - low).where(high > low, 1)
            single = low.index[low == high]
            drawn[single] = drawn[single] + 0.5

        has_groups = self.group_column is not None
        figure = go.Figure()
        for name in summary.index:
            around = [*columns, columns[0]]
            figure.add_scatterpolar(
                r=[None if v != v else v for v in drawn.loc[name, around]],
                theta=[in_lines(column) for column in around],
                customdata=[None if v != v else v for v in summary.loc[name, around]],
                name=in_lines(str(name)),
                fill="toself",
                opacity=0.7,
                mode="lines+markers",
                hovertemplate=(
                    f"%{{theta}}<br>{self.statistic}=%{{customdata}}<extra>"
                    f"{name if has_groups else ''}</extra>"
                ),
            )
        title = f"Radar Chart of {len(columns)} columns"
        if has_groups:
            title += f" by {self.group_column}"
        names = "<br>".join(map(in_lines, columns)).split("<br>")
        side = max(LEAST_SIDE, LETTER_WIDTH * max(map(len, names)) + LETTER_WIDTH)
        radial = {"visible": True}
        if self.same_scale:
            radial["range"] = [0, 1]
        figure.update_layout(
            title=chart_title(explorer_info, title),
            margin={"l": side, "r": side},
            legend_x=1.15,
            showlegend=has_groups,
            legend_title_text=self.group_column,
            polar={"radialaxis": radial, "angularaxis": {"type": "category"}},
        )
        return figure
