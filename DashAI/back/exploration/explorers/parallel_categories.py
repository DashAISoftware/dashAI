from typing import TYPE_CHECKING, Any, Dict, List, Optional

from DashAI.back.core.artifacts import Artifact, PlotlyArtifact
from DashAI.back.core.schema_fields import (
    column_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.base_explorer import (
    NON_NUMERIC_DTYPES,
    BaseExplorerSchema,
)
from DashAI.back.exploration.multidimensional_explorer import MultidimensionalExplorer
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class ParallelCategoriesSchema(BaseExplorerSchema):
    """Schema for ParallelCategoriesExplorer hyperparameters.

    Configures the optional colour dimension used to differentiate flows in the
    parallel categories diagram. All other columns are selected via the base
    schema's column-selection mechanism.
    """

    color_column: schema_field(
        column_field(
            allowed_types=(Float, Integer, Categorical),
            non_allowed_dtypes=NON_NUMERIC_DTYPES,
            required=False,
            scope="any",
        ),
        None,
        description=MultilingualString(
            en=(
                "Optional. A column of numbers, numeric or categorical, that colors "
                "each line with its value on a color scale. Without it, every line "
                "has the same color."
            ),
            es=(
                "Opcional. Una columna de números, numérica o categórica, que colorea "
                "cada línea con su valor en una escala de color. Sin ella, todas las "
                "líneas tienen el mismo color."
            ),
            pt=(
                "Opcional. Uma coluna de números, numérica ou categórica, que colore "
                "cada linha com o seu valor numa escala de cor. Sem ela, todas as "
                "linhas têm a mesma cor."
            ),
            de=(
                "Optional. Eine Spalte mit Zahlen, numerisch oder kategorisch, die "
                "jede Linie mit ihrem Wert auf einer Farbskala einfärbt. Ohne sie "
                "haben alle Linien dieselbe Farbe."
            ),
            zh=(
                "可选。取值为数字的列（数值或类别），按其数值在色阶上为每条线着色。"
                "不设置时，所有线条颜色相同。"
            ),
        ),
        alias=MultilingualString(
            en="Line color",
            es="Color de las líneas",
            pt="Cor das linhas",
            de="Linienfarbe",
            zh="线条颜色",
        ),
    )  # type: ignore


class ParallelCategoriesExplorer(MultidimensionalExplorer):
    """Visualise categorical data flows across multiple dimensions simultaneously.

    A parallel categories diagram represents each row of the dataset as a ribbon
    flowing through a series of vertical axes, one per selected column. The width
    of each ribbon is proportional to the number of samples that share that
    combination of categories. An optional colour axis further segments the flows
    by a continuous or categorical variable, making patterns of cooccurrence and
    class distribution immediately visible.

    Best suited for exploring relationships between three or more categorical
    columns, such as demographic cross tabulations or multilabel feature analysis.
    """

    DISPLAY_NAME = MultilingualString(
        en="Parallel Categories Plot",
        es="Gráfico de Categorías Paralelas",
        pt="Categorias Paralelas",
        de="Parallele Kategoriendiagramm",
        zh="平行坐标类别图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Visualizes high dimensional categorical data. Each vertical line is "
            "a column, its blocks are the categories, and connections show "
            "combinations across columns."
        ),
        es=(
            "Visualiza datos categóricos de alta dimensión. Cada línea vertical "
            "es una columna, sus bloques son las categorías y las conexiones "
            "muestran combinaciones entre columnas."
        ),
        pt=(
            "Visualiza dados categóricos de alta dimensão. Cada linha vertical "
            "é uma coluna, seus blocos são as categorias e as conexões mostram "
            "combinações entre colunas."
        ),
        de=(
            "Visualisiert hochdimensionale kategorische Daten. Jede vertikale "
            "Linie ist eine Spalte, ihre Blöcke sind die Kategorien, und "
            "Verbindungen zeigen Kombinationen über Spalten hinweg."
        ),
        zh=(
            "可视化高维类别数据。每条垂直线是一列，其方块是类别，连接线显示列间的组合关系。"
        ),
    )
    IMAGE_PREVIEW = "parallel_categories.png"

    SCHEMA = ParallelCategoriesSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Categorical],
        "allowed_dtypes": [],
        "input_cardinality": {"min": 2},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ParallelCategoriesExplorer with an optional color column.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments. Recognized keys:
            color_column (str, optional): Name of the numeric column that
            colors each line. Defaults to None.
        """
        self.color_column: Optional[str] = kwargs.get("color_column")
        super().__init__(**kwargs)

    def launch_exploration(self, dataset: "DashAIDataset", explorer_info: Explorer):
        """Generate a Plotly parallel categories plot for the selected columns.

        Each line represents a flow between category values across multiple
        categorical axes, making it easy to visualize cooccurrence patterns
        in high dimensional categorical data.

        Parameters
        ----------
        dataset : DashAIDataset
            The prepared dataset with at least two columns.
        explorer_info : Explorer
            Explorer record with column names and optional
            display name.

        Returns
        -------
        plotly.graph_objects.Figure
            An interactive parallel categories figure.
        """
        import plotly.express as px

        _df = dataset.to_pandas()
        columns = [col["columnName"] for col in explorer_info.columns]

        fig = px.parallel_categories(
            _df,
            dimensions=columns,
            color=self.color_column,
            title=(f"Parallel Categories Plot of {len(columns)} columns"),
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
        """Save the parallel categories figure to a JSON file on disk.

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
        """Load and return the saved parallel categories plot for the frontend.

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
