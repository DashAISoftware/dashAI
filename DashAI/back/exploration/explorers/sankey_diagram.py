from typing import TYPE_CHECKING, Any, Dict, Optional

from DashAI.back.core.schema_fields import bool_field, schema_field
from DashAI.back.core.utils import MultilingualString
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

MOST_NODES = 200
LINK_OPACITY = 0.4


class SankeyDiagramSchema(BaseExplorerSchema):
    """Schema for SankeyDiagramExplorer configuration.

    ``value_column`` sizes the flows by a sum instead of by their rows, and
    ``join_equal_names`` draws a name that is in several columns only once.
    """

    value_column: value_column_field()  # type: ignore
    join_equal_names: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en=(
                "Draws a name that is in several columns only once. Turn it on when "
                "the columns are the origin and the destination of each movement, so "
                "a place can receive and send."
            ),
            es=(
                "Dibuja una sola vez un nombre que está en varias columnas. Actívalo "
                "cuando las columnas son el origen y el destino de cada movimiento, "
                "para que un lugar pueda recibir y enviar."
            ),
            pt=(
                "Desenha uma única vez um nome que está em várias colunas. Ative "
                "quando as colunas são a origem e o destino de cada movimento, para "
                "que um lugar possa receber e enviar."
            ),
            de=(
                "Zeichnet einen Namen, der in mehreren Spalten vorkommt, nur einmal. "
                "Aktivieren Sie dies, wenn die Spalten Herkunft und Ziel jeder "
                "Bewegung sind, damit ein Ort empfangen und senden kann."
            ),
            zh=(
                "出现在多列中的同一名称只绘制一次。当各列是每次流动的起点和终点时"
                "请启用，这样一个地点既可以接收也可以发送。"
            ),
        ),
        alias=MultilingualString(
            en="Join equal names",
            es="Unir nombres iguales",
            pt="Unir nomes iguais",
            de="Gleiche Namen verbinden",
            zh="合并相同名称",
        ),
    )  # type: ignore


class SankeyDiagramExplorer(PlotlyChartMixin, MultidimensionalExplorer):
    """Draw how much goes from each category of a column to the next column.

    The width of each flow is its number of rows, or the sum of a numeric
    column. Unlike a parallel categories plot, the flows can carry an amount
    and the same name can receive and send, as in a table of origins and
    destinations.
    """

    DISPLAY_NAME = MultilingualString(
        en="Sankey Diagram",
        es="Diagrama de Sankey",
        pt="Diagrama de Sankey",
        de="Sankey-Diagramm",
        zh="桑基图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Shows how much goes from the categories of one column to those of the "
            "next, such as from an origin to a destination. The width of each flow is "
            "its number of rows or the sum of a column. Select the columns in the "
            "order of the flow."
        ),
        es=(
            "Muestra cuánto va de las categorías de una columna a las de la siguiente, "
            "como de un origen a un destino. El ancho de cada flujo es su cantidad de "
            "filas o la suma de una columna. Selecciona las columnas en el orden del "
            "flujo."
        ),
        pt=(
            "Mostra quanto vai das categorias de uma coluna para as da seguinte, como "
            "de uma origem para um destino. A largura de cada fluxo é a sua "
            "quantidade de linhas ou a soma de uma coluna. Selecione as colunas na "
            "ordem do fluxo."
        ),
        de=(
            "Zeigt, wie viel von den Kategorien einer Spalte zu denen der nächsten "
            "fließt, etwa von einer Herkunft zu einem Ziel. Die Breite jedes Flusses "
            "ist seine Anzahl an Zeilen oder die Summe einer Spalte. Wählen Sie die "
            "Spalten in der Reihenfolge des Flusses aus."
        ),
        zh=(
            "显示从一列的类别流向下一列类别的数量，例如从起点到终点。"
            "每条流的宽度是其行数或某列的总和。请按流动的顺序选择列。"
        ),
    )
    IMAGE_PREVIEW = "sankey_diagram.png"

    SCHEMA = SankeyDiagramSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Categorical],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 2, "max": 6},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the explorer with the size of its flows.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            value_column (str, optional): Name of the numeric column that is
            added up. Defaults to None, which counts the rows.
            join_equal_names (bool, optional): Whether a name that is in
            several columns is drawn once. Defaults to False.
        """
        self.value_column: Optional[str] = kwargs.get("value_column")
        self.join_equal_names: bool = kwargs.get("join_equal_names", False)
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Draw the flows between each selected column and the next one.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with the selected columns.
        explorer_info : Explorer
            Explorer record with the column names and optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            The Sankey diagram.

        Raises
        ------
        ValueError
            If there is nothing to draw, an amount is negative, or there are
            too many categories.
        """
        import plotly.graph_objects as go
        from plotly.colors import hex_to_rgb, qualitative

        columns = selected_columns(explorer_info)
        frame = dataset.to_pandas()
        amounts = as_amounts(frame, self.value_column)
        stages = [as_categories(frame[column]) for column in columns]

        nodes: Dict[Any, int] = {}
        flows: Dict[Any, float] = {}
        for stage in range(len(columns) - 1):
            pairs = amounts.groupby(
                [stages[stage].to_numpy(), stages[stage + 1].to_numpy()]
            ).sum()
            for names, total in pairs[pairs > 0].items():
                ends = tuple(
                    nodes.setdefault(
                        name if self.join_equal_names else (stage + place, name),
                        len(nodes),
                    )
                    for place, name in enumerate(names)
                )
                flows[ends] = flows.get(ends, 0) + total
            if len(nodes) > MOST_NODES:
                raise ValueError(
                    f"The columns {', '.join(columns)} have more than {MOST_NODES} "
                    "categories, too many to tell apart. Choose columns with fewer "
                    "values."
                )

        labels = list(nodes) if self.join_equal_names else [name for _, name in nodes]
        palette = qualitative.Plotly
        color_of = {
            name: palette[place % len(palette)]
            for place, name in enumerate(dict.fromkeys(labels))
        }
        link_colors = [
            f"rgba{(*hex_to_rgb(color_of[labels[source]]), LINK_OPACITY)}"
            for source, _ in flows
        ]
        amount = amount_name(self.value_column)
        title = f"Sankey Diagram of {', '.join(columns)} by {amount}"
        figure = go.Figure(
            data=go.Sankey(
                node={
                    "label": labels,
                    "color": [color_of[label] for label in labels],
                    "pad": 15,
                    "thickness": 18,
                    "hovertemplate": (
                        f"%{{label}}<br>{amount}=%{{value}}<extra></extra>"
                    ),
                },
                link={
                    "source": [source for source, _ in flows],
                    "target": [target for _, target in flows],
                    "value": list(flows.values()),
                    "color": link_colors,
                    "hovertemplate": (
                        "%{source.label} → %{target.label}"
                        f"<br>{amount}=%{{value}}<extra></extra>"
                    ),
                },
            ),
            layout={"title": {"text": chart_title(explorer_info, title)}},
        )
        if not self.join_equal_names:
            self._name_stages(figure, columns)
        return figure

    @staticmethod
    def _name_stages(figure: Any, columns: Any) -> None:
        last = len(columns) - 1
        for place, column in enumerate(columns):
            figure.add_annotation(
                text=column,
                x=place / last,
                y=1,
                xref="paper",
                yref="paper",
                xanchor={0: "left", last: "right"}.get(place, "center"),
                yanchor="bottom",
                showarrow=False,
            )
