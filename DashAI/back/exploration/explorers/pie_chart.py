from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import bool_field, int_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.chart_fields import value_column_field
from DashAI.back.exploration.distribution_explorer import DistributionExplorer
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

DEFAULT_SLICES = 10


class PieChartSchema(BaseExplorerSchema):
    """Schema for PieChartExplorer configuration.

    ``value_column`` sizes the slices by a sum instead of by their rows,
    ``max_slices`` gathers the smallest categories in one slice and ``donut``
    leaves a hole in the center.
    """

    value_column: value_column_field()  # type: ignore
    max_slices: schema_field(
        int_field(ge=2, le=50),
        DEFAULT_SLICES,
        description=MultilingualString(
            en=(
                "Largest number of slices, from 2 to 50. When there are more "
                "categories, the smallest ones are joined in a single slice."
            ),
            es=(
                "Cantidad máxima de trozos, de 2 a 50. Cuando hay más categorías, las "
                "más pequeñas se unen en un solo trozo."
            ),
            pt=(
                "Quantidade máxima de fatias, de 2 a 50. Quando há mais categorias, as "
                "menores são unidas em uma única fatia."
            ),
            de=(
                "Höchste Anzahl an Stücken, von 2 bis 50. Bei mehr Kategorien werden "
                "die kleinsten in einem einzigen Stück zusammengefasst."
            ),
            zh="扇区的最大数量，从2到50。类别更多时，最小的类别会合并为一个扇区。",
        ),
        alias=MultilingualString(
            en="Maximum slices",
            es="Máximo de trozos",
            pt="Máximo de fatias",
            de="Höchstzahl der Stücke",
            zh="最大扇区数",
        ),
    )  # type: ignore
    donut: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en="Leaves a hole in the center, which turns the pie into a donut.",
            es="Deja un agujero en el centro, lo que convierte la torta en una dona.",
            pt="Deixa um furo no centro, o que transforma a pizza em uma rosca.",
            de="Lässt in der Mitte ein Loch, sodass aus dem Kreis ein Ring wird.",
            zh="在中心留出空洞，使饼图变为环形图。",
        ),
        alias=MultilingualString(
            en="Hole in the center",
            es="Agujero en el centro",
            pt="Furo no centro",
            de="Loch in der Mitte",
            zh="中心空洞",
        ),
    )  # type: ignore


class PieChartExplorer(PlotlyChartMixin, DistributionExplorer):
    """Draw the share of each category as a slice of a circle.

    Slices are sized by the rows of each category, or by the sum of a numeric
    column. It works best with few categories, so the smallest ones are
    joined when there are too many.
    """

    DISPLAY_NAME = MultilingualString(
        en="Pie Chart",
        es="Gráfico de Torta",
        pt="Gráfico de Pizza",
        de="Kreisdiagramm",
        zh="饼图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Shows what share of the total each category has, by its number of rows or "
            "by the sum of a column. It is easiest to read with few categories."
        ),
        es=(
            "Muestra qué parte del total tiene cada categoría, según su cantidad de "
            "filas o la suma de una columna. Se lee mejor con pocas categorías."
        ),
        pt=(
            "Mostra que parte do total cada categoria tem, pela sua quantidade de "
            "linhas ou pela soma de uma coluna. É mais fácil de ler com poucas "
            "categorias."
        ),
        de=(
            "Zeigt, welchen Anteil jede Kategorie am Ganzen hat, nach ihrer Anzahl an "
            "Zeilen oder nach der Summe einer Spalte. Mit wenigen Kategorien ist es am "
            "besten lesbar."
        ),
        zh=(
            "显示每个类别在总量中所占的份额，按行数或某列的总和计算。"
            "类别较少时最易阅读。"
        ),
    )
    IMAGE_PREVIEW = "pie_chart.png"

    SCHEMA = PieChartSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Categorical],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with the size of its slices and its look.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            value_column (str, optional): Name of the numeric column that is
            added up. Defaults to None, which counts the rows.
            max_slices (int, optional): Largest number of slices.
            Defaults to 10.
            donut (bool, optional): Whether to leave a hole in the center.
            Defaults to False.
        """
        self.value_column: Optional[str] = kwargs.get("value_column")
        self.max_slices: int = kwargs.get("max_slices", DEFAULT_SLICES)
        self.donut: bool = kwargs.get("donut", False)
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw one slice per category, from the largest to the smallest.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected column.
        explorer_info : Explorer
            Explorer record with the column name and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The pie chart.

        Raises
        ------
        ValueError
            If there is nothing to draw or an amount is negative.
        """
        import plotly.graph_objects as go

        column = selected_columns(explorer_info)[0]
        frame = dataset.to_pandas()
        amounts = as_amounts(frame, self.value_column)
        totals = amounts.groupby(as_categories(frame[column])).sum()
        totals = totals[totals > 0].sort_values(ascending=False, kind="stable")
        labels, values = list(totals.index), list(totals)
        if len(labels) > self.max_slices:
            kept = self.max_slices - 1
            labels = [*labels[:kept], f"Other ({len(labels) - kept} categories)"]
            values = [*values[:kept], sum(values[kept:])]

        amount = amount_name(self.value_column)
        title = f"Pie Chart of {column} by {amount}"
        return go.Figure(
            data=go.Pie(
                labels=labels,
                values=values,
                hole=0.45 if self.donut else 0,
                sort=False,
                direction="clockwise",
                hovertemplate=(
                    f"%{{label}}<br>{amount}=%{{value}}<br>%{{percent}}<extra></extra>"
                ),
            ),
            layout={"title": {"text": chart_title(explorer_info, title)}},
        )
