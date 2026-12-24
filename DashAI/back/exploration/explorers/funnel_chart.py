from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import enum_field, schema_field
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
    check_group_count,
    selected_columns,
)
from DashAI.back.types.categorical import Categorical

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

BY_SIZE = "size"
BY_APPEARANCE = "appearance"


class FunnelChartSchema(BaseExplorerSchema):
    """Schema for FunnelChartExplorer configuration.

    ``value_column`` sizes the stages by a sum instead of by their rows, and
    ``stage_order`` sorts them by size or keeps the order of the data.
    """

    value_column: value_column_field()  # type: ignore
    stage_order: schema_field(
        enum_field(
            [BY_SIZE, BY_APPEARANCE],
            labels={
                BY_SIZE: MultilingualString(
                    en="Largest first",
                    es="De mayor a menor",
                    pt="Do maior para o menor",
                    de="Größte zuerst",
                    zh="从大到小",
                ),
                BY_APPEARANCE: MultilingualString(
                    en="As in the data",
                    es="Como en los datos",
                    pt="Como nos dados",
                    de="Wie in den Daten",
                    zh="按数据中的顺序",
                ),
            },
        ),
        BY_SIZE,
        description=MultilingualString(
            en=(
                "Order of the stages from top to bottom: by size, or as each stage "
                "first appears in the rows."
            ),
            es=(
                "Orden de las etapas de arriba abajo: por tamaño, o según aparece cada "
                "etapa por primera vez en las filas."
            ),
            pt=(
                "Ordem das etapas de cima para baixo: por tamanho, ou conforme cada "
                "etapa aparece pela primeira vez nas linhas."
            ),
            de=(
                "Reihenfolge der Stufen von oben nach unten: nach Größe oder so, wie "
                "jede Stufe zum ersten Mal in den Zeilen vorkommt."
            ),
            zh="阶段从上到下的顺序：按大小，或按每个阶段在行中首次出现的顺序。",
        ),
        alias=MultilingualString(
            en="Stage order",
            es="Orden de las etapas",
            pt="Ordem das etapas",
            de="Reihenfolge der Stufen",
            zh="阶段顺序",
        ),
    )  # type: ignore


class FunnelChartExplorer(PlotlyChartMixin, DistributionExplorer):
    """Draw how much is left at each stage of a process.

    Each category is a stage, drawn as a centered bar with its amount and its
    percentage of the first stage. It suits steps that lose cases on the way,
    such as visits, carts and purchases.
    """

    DISPLAY_NAME = MultilingualString(
        en="Funnel Chart",
        es="Gráfico de Embudo",
        pt="Gráfico de Funil",
        de="Trichterdiagramm",
        zh="漏斗图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Shows how much is left at each stage of a process, such as visits, carts "
            "and purchases. Select the column with the stages. Each one shows its "
            "number of rows or the sum of a column, and its percentage of the first."
        ),
        es=(
            "Muestra cuánto queda en cada etapa de un proceso, como visitas, carritos "
            "y compras. Selecciona la columna con las etapas. Cada una muestra su "
            "cantidad de filas o la suma de una columna, y su porcentaje de la primera."
        ),
        pt=(
            "Mostra quanto resta em cada etapa de um processo, como visitas, carrinhos "
            "e compras. Selecione a coluna com as etapas. Cada uma mostra a sua "
            "quantidade de linhas ou a soma de uma coluna, e a sua porcentagem da "
            "primeira."
        ),
        de=(
            "Zeigt, wie viel in jeder Stufe eines Ablaufs übrig bleibt, etwa Besuche, "
            "Warenkörbe und Käufe. Wählen Sie die Spalte mit den Stufen aus. Jede "
            "zeigt ihre Anzahl an Zeilen oder die Summe einer Spalte und ihren Anteil "
            "an der ersten."
        ),
        zh=(
            "显示流程每个阶段剩余多少，例如访问、加入购物车和购买。请选择包含阶段的列。"
            "每个阶段显示其行数或某列的总和，以及占第一阶段的百分比。"
        ),
    )
    IMAGE_PREVIEW = "funnel_chart.png"

    SCHEMA = FunnelChartSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Categorical],
        "allowed_dtypes": [],
        "input_cardinality": {"exact": 1},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with the size and the order of its stages.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            value_column (str, optional): Name of the numeric column that is
            added up. Defaults to None, which counts the rows.
            stage_order (str, optional): ``"size"`` or ``"appearance"``.
            Defaults to ``"size"``.
        """
        self.value_column: Optional[str] = kwargs.get("value_column")
        self.stage_order: str = kwargs.get("stage_order", BY_SIZE)
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw one centered bar per stage.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected column.
        explorer_info : Explorer
            Explorer record with the column name and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The funnel chart.

        Raises
        ------
        ValueError
            If there is nothing to draw, an amount is negative, or there are
            too many stages.
        """
        import plotly.graph_objects as go

        column = selected_columns(explorer_info)[0]
        frame = dataset.to_pandas()
        amounts = as_amounts(frame, self.value_column)
        totals = amounts.groupby(as_categories(frame[column]), sort=False).sum()
        check_group_count(len(totals), column)
        if self.stage_order == BY_SIZE:
            totals = totals.sort_values(ascending=False, kind="stable")

        amount = amount_name(self.value_column)
        title = f"Funnel Chart of {column} by {amount}"
        first_is_empty = totals.iloc[0] == 0
        return go.Figure(
            data=go.Funnel(
                x=list(totals),
                y=list(totals.index),
                textinfo="value" if first_is_empty else "value+percent initial",
                hovertemplate=f"%{{y}}<br>{amount}=%{{x}}<extra></extra>",
            ),
            layout={
                "title": {"text": chart_title(explorer_info, title)},
                "yaxis": {
                    "title": {"text": column},
                    "type": "category",
                    "automargin": True,
                },
            },
        )
