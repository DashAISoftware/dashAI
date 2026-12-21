from typing import TYPE_CHECKING, Any, Dict, List

from DashAI.back.core.artifacts import Artifact, PlotlyArtifact
from DashAI.back.core.schema_fields import (
    bool_field,
    column_field,
    enum_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import BaseExplorerSchema
from DashAI.back.exploration.distribution_explorer import DistributionExplorer
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class BoxPlotSchema(BaseExplorerSchema):
    """Schema for BoxPlotExplorer configuration.

    ``value_column`` is the numeric column the boxes summarise and
    ``group_column``, optional, the column that splits it into one box per
    value, each a column field. The rest configures the orientation and
    point-visibility options of the box plot. The ``horizontal`` flag flips
    the plot axis so that the value axis runs left to right instead of bottom
    to top, which can be useful when column names are long.  The ``points``
    option controls whether individual data points are drawn on top of each
    box, letting users inspect the raw distribution alongside the summary
    statistics.
    """

    value_column: schema_field(
        column_field(allowed_types=(Float, Integer), scope="any"),
        None,
        description=MultilingualString(
            en="The numeric column whose distribution the boxes summarise.",
            es="La columna numérica cuya distribución resumen las cajas.",
            pt="A coluna numérica cuja distribuição as caixas resumem.",
            de="Die numerische Spalte, deren Verteilung die Boxen zusammenfassen.",
            zh="箱线图概括其分布的数值列。",
        ),
        alias=MultilingualString(
            en="Values",
            es="Valores",
            pt="Valores",
            de="Werte",
            zh="数值",
        ),
    )  # type: ignore
    group_column: schema_field(
        column_field(allowed_types=(Float, Integer), required=False, scope="any"),
        None,
        description=MultilingualString(
            en=(
                "Optional. The column that splits the values into groups: one box "
                "per value of this column. Without it, one box shows all values."
            ),
            es=(
                "Opcional. La columna que divide los valores en grupos: una caja "
                "por cada valor de esta columna. Sin ella, una caja muestra todos "
                "los valores."
            ),
            pt=(
                "Opcional. A coluna que divide os valores em grupos: uma caixa "
                "por valor desta coluna. Sem ela, uma caixa mostra todos os "
                "valores."
            ),
            de=(
                "Optional. Die Spalte, die die Werte in Gruppen teilt: eine Box "
                "pro Wert dieser Spalte. Ohne sie zeigt eine Box alle Werte."
            ),
            zh="可选。将数值分组的列：该列每个值一个箱体。不选时，一个箱体显示所有数值。",
        ),
        alias=MultilingualString(
            en="Group by",
            es="Agrupar por",
            pt="Agrupar por",
            de="Gruppieren nach",
            zh="分组依据",
        ),
    )  # type: ignore
    horizontal: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en=("If True, the box plot will be horizontal; otherwise vertical."),
            es=(
                "Si es True, el diagrama de caja será horizontal; en caso "
                "contrario, vertical."
            ),
            pt=(
                "Se True, o diagrama de caixa será horizontal; caso contrário, "
                "vertical."
            ),
            de=(
                "Wenn True, wird das Boxdiagramm horizontal dargestellt; sonst "
                "vertikal."
            ),
            zh="如果为True，箱线图将水平显示；否则垂直显示。",
        ),
        alias=MultilingualString(
            en="Horizontal plot",
            es="Gráfico horizontal",
            pt="Gráfico horizontal",
            de="Horizontales Diagramm",
            zh="水平图",
        ),
    )  # type: ignore
    points: schema_field(
        enum_field(["all", "outliers", "False"]),
        "outliers",
        description=MultilingualString(
            en=(
                "One of 'all', 'outliers', or 'False'. Determines which points "
                "are shown."
            ),
            es=(
                "Una de 'all', 'outliers' o 'False'. Determina qué puntos se muestran."
            ),
            pt=(
                "Uma de 'all', 'outliers' ou 'False'. Determina quais pontos "
                "são exibidos."
            ),
            de=(
                "Eines von 'all', 'outliers' oder 'False'. Bestimmt, welche "
                "Punkte angezeigt werden."
            ),
            zh="'all'、'outliers'或'False'之一。确定显示哪些数据点。",
        ),
        alias=MultilingualString(
            en="Points shown",
            es="Puntos mostrados",
            pt="Pontos exibidos",
            de="Angezeigte Punkte",
            zh="显示的点",
        ),
    )  # type: ignore


class BoxPlotExplorer(DistributionExplorer):
    """Explorer that produces an interactive box plot for one or two numeric columns.

    A box plot summarises a numeric distribution through five key statistics: the
    lower quartile (Q1), median (Q2), upper quartile (Q3), and the lower and upper
    whiskers that extend to the most extreme non-outlier values.  Points lying
    beyond the whiskers are drawn individually as outliers.

    Without a ``group_column`` the explorer renders one box for the whole
    ``value_column``.  With one, it produces one box per distinct value of the
    group column, which makes it easy to compare how the distribution of the
    numeric column varies across groups.

    Use this explorer to quickly spot skewness, spread, and outliers in numeric
    data, or to compare distributions across categorical groups (e.g. comparing
    a target variable across different classes).
    """

    DISPLAY_NAME = MultilingualString(
        en="Box Plot",
        es="Diagrama de Caja",
        pt="Diagrama de Caixa",
        de="Boxdiagramm",
        zh="箱线图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Returns a box plot of selected columns in the dataset to visualize "
            "distribution and outliers."
        ),
        es=(
            "Devuelve un diagrama de caja de columnas seleccionadas del dataset "
            "para visualizar distribución y valores atípicos."
        ),
        pt=(
            "Retorna um diagrama de caixa das colunas selecionadas no conjunto "
            "de dados para visualizar a distribuição e os valores atípicos."
        ),
        de=(
            "Gibt ein Boxdiagramm der ausgewählten Spalten im Datensatz zurück, "
            "um Verteilung und Ausreißer zu visualisieren."
        ),
        zh="返回数据集中所选列的箱线图，以可视化分布和异常值。",
    )
    IMAGE_PREVIEW = "box_plot.png"

    SCHEMA = BoxPlotSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
        # No scope: the columns are the column fields value_column and
        # group_column.
        "input_cardinality": {"exact": 0},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the BoxPlotExplorer with orientation and point visibility options.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            value_column (str): Name of the numeric column the boxes
            summarise.
            group_column (str, optional): Name of the column that splits
            the values into one box per value. Defaults to None.
            horizontal (bool, optional): If True, render a horizontal box
            plot. Defaults to False.
            points (str, optional): Which data points to overlay on the
            box. One of ``"all"``, ``"outliers"``, or ``"False"``
            (no points). Defaults to ``"outliers"``.
        """
        self.value_column = kwargs.get("value_column")
        self.group_column = kwargs.get("group_column")
        self.horizontal = kwargs.get("horizontal", False)

        if kwargs.get("points") == "False":
            kwargs["points"] = False
        self.points = kwargs.get("points", "outliers")

        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly box plot of the value column.

        Without a group column, displays a single box. With one, displays one
        box per value of the group column, which runs along the category
        axis. The ``horizontal`` parameter puts the values on the horizontal
        axis instead of the vertical one.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset containing the value column, and the group column if any.
        explorer_info : Explorer
            Explorer record with the optional display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive box plot figure.
        """
        import plotly.express as px

        _df = dataset.to_pandas()
        value, group = self.value_column, self.group_column

        if group is None:
            title = f"Boxplot of {value}"
        else:
            title = f"Boxplot of {group} vs {value}"
        fig = px.box(
            _df,
            x=value if self.horizontal else group,
            y=group if self.horizontal else value,
            title=title,
            points=self.points,
        )

        if explorer_info.name is not None and explorer_info.name != "":
            fig.update_layout(title=f"{explorer_info.name}")

        return fig

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the box plot figure to a JSON file on disk.

        Parameters
        ----------
        __notebook_info__ : Notebook
            The notebook database record (unused).
        explorer_info : Explorer
            The explorer record used for filename generation.
        save_path : Path
            Directory where the file will be saved.
        result : Any
            The Plotly figure returned by `launch_exploration`.

        Returns
        -------
        str
            The path of the saved JSON file as a POSIX string.
        """
        import os
        from pathlib import Path

        filename = f"{explorer_info.id}.json"
        path = Path(os.path.join(save_path, filename))

        result.write_json(path.as_posix())
        return path.as_posix()

    def get_results(
        self, exploration_path: str, options: Dict[str, Any]
    ) -> List[Artifact]:
        """Load and return the saved box plot for the frontend.

        Parameters
        ----------
        exploration_path : str
            Path to the JSON file saved by `save_notebook`.
        options : Dict[str, Any]
            Rendering options from the frontend (unused).

        Returns
        -------
        List[Artifact]
            A single-element list with the plotly artifact of the saved
            figure.
        """
        with open(exploration_path, "r", encoding="utf-8") as f:
            result = f.read()

        return [PlotlyArtifact(payload=result)]
