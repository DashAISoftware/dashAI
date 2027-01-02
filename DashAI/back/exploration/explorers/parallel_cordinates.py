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


class ParallelCordinatesSchema(BaseExplorerSchema):
    """Schema for ParallelCordinatesExplorer hyperparameters.

    Configures the optional colour dimension used to colour-code lines in the
    parallel coordinates plot. All numeric columns to be displayed are selected
    via the base schema's column-selection mechanism.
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


class ParallelCordinatesExplorer(MultidimensionalExplorer):
    """Visualise multi-dimensional numeric data as a parallel coordinates plot.

    Each row in the dataset is drawn as a polyline that passes through a series
    of parallel vertical axes, one per selected numeric column. The position of
    each line segment on an axis encodes the value of the corresponding feature
    for that sample. Lines can be coloured by a separate column to reveal class
    separation or clustering structure across all dimensions simultaneously.

    Parallel coordinates are particularly effective for identifying correlated
    features, detecting outliers, and exploring high dimensional datasets where
    a scatter matrix would become too large to interpret.
    """

    DISPLAY_NAME = MultilingualString(
        en="Parallel Coordinates Plot",
        es="Gráfico de Coordenadas Paralelas",
        pt="Coordenadas Paralelas",
        de="Parallele Koordinatendiagramm",
        zh="平行坐标图",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "Common way to visualize high dimensional numeric data. Each line is "
            "a data point crossing axes for each feature."
        ),
        es=(
            "Forma común de visualizar datos numéricos de alta dimensión. Cada "
            "línea es un dato que cruza ejes para cada característica."
        ),
        pt=(
            "Forma comum de visualizar dados numéricos de alta dimensão. Cada "
            "linha é um ponto de dados cruzando eixos para cada característica."
        ),
        de=(
            "Gängige Methode zur Visualisierung hochdimensionaler numerischer Daten. "
            "Jede Linie ist ein Datenpunkt, der die Achsen jedes Merkmals kreuzt."
        ),
        zh="可视化高维数值数据的常用方法。每条线是一个数据点，穿越每个特征的轴。",
    )
    IMAGE_PREVIEW = "parallel_cordinates.png"

    SCHEMA = ParallelCordinatesSchema
    metadata: Dict[str, Any] = {
        "allowed_types": [Float, Integer, Categorical],
        "allowed_dtypes": [],
        "non_allowed_dtypes": NON_NUMERIC_DTYPES,
        "input_cardinality": {"min": 2},
    }

    def __init__(self, **kwargs) -> None:
        """Initialize the ParallelCordinatesExplorer with an optional color column.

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
        """Generate a Plotly parallel coordinates plot for the selected columns.

        Each line in the plot represents one data row, crossing a vertical axis
        for each selected feature. Useful for visualizing patterns across many
        numeric dimensions simultaneously.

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
            An interactive parallel coordinates figure.
        """
        import plotly.express as px

        _df = dataset.to_pandas()
        columns = [col["columnName"] for col in explorer_info.columns]

        fig = px.parallel_coordinates(
            _df,
            dimensions=columns,
            color=self.color_column,
            title=(f"Parallel Coordinates Plot of {len(columns)} columns"),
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
        """Save the parallel coordinates figure to a JSON file on disk.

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
        """Load and return the saved parallel coordinates plot for the frontend.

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
