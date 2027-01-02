from typing import List

from sklearn.impute import KNNImputer as KNNImputerOperation

from DashAI.back.converters.category.basic_preprocessing import (
    BasicPreprocessingConverter,
)
from DashAI.back.converters.sklearn_wrapper import SklearnWrapper
from DashAI.back.core.schema_fields import (
    bool_field,
    enum_field,
    int_field,
    schema_field,
)
from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.preprocessing.structure_types import (
    StateItem,
    StructureDelta,
)
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.value_types import Float, Integer


class KNNImputerSchema(BaseSchema):
    """Schema for configuring the KNNImputer converter.

    Wraps ``sklearn.impute.KNNImputer`` and exposes the number of neighbours,
    distance weighting, distance metric, copy behaviour, indicator stacking,
    and empty-feature handling as schema fields validated before being
    forwarded to the underlying scikit-learn estimator.
    """

    n_neighbors: schema_field(
        int_field(ge=1),
        5,
        description=MultilingualString(
            en="The number of nearest neighbors to use for imputation.",
            es="Número de vecinos más cercanos a usar para la imputación.",
            pt="O número de vizinhos mais próximos a usar para imputação.",
            de="Die Anzahl der nächsten Nachbarn für die Imputation.",
            zh="用于插补的最近邻数量。",
        ),
        alias=MultilingualString(
            en="Number of neighbors",
            es="Número de vecinos",
            pt="Número de vizinhos",
            de="Anzahl der Nachbarn",
            zh="邻居数量",
        ),
    )  # type: ignore
    weights: schema_field(
        enum_field(["uniform", "distance"]),
        "uniform",
        description=MultilingualString(
            en="The weight function to use for imputation.",
            es="La función de peso a usar para la imputación.",
            pt="A função de peso a usar para imputação.",
            de="Die Gewichtungsfunktion für die Imputation.",
            zh="用于插补的权重函数。",
        ),
        alias=MultilingualString(
            en="Weights",
            es="Pesos",
            pt="Pesos",
            de="Gewichte",
            zh="权重",
        ),
    )  # type: ignore
    metric: schema_field(
        enum_field(["nan_euclidean"]),
        "nan_euclidean",
        description=MultilingualString(
            en="The metric to use for imputation.",
            es="La métrica a usar para la imputación.",
            pt="A métrica a usar para imputação.",
            de="Die Metrik für die Imputation.",
            zh="用于插补的距离度量。",
        ),
        alias=MultilingualString(
            en="Metric",
            es="Métrica",
            pt="Métrica",
            de="Metrik",
            zh="距离度量",
        ),
    )  # type: ignore
    add_indicator: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en="When enabled, a MissingIndicator transform is stacked onto the output.",
            es="Cuando está activado, se apila un MissingIndicator sobre la salida.",
            pt="Quando ativado, um MissingIndicator é adicionado à saída.",
            de=(
                "Wenn aktiviert, wird eine MissingIndicator-Transformation auf die "
                "Ausgabe gestapelt."
            ),
            zh="启用时，将 MissingIndicator 变换叠加到输出上。",
        ),
        alias=MultilingualString(
            en="Add missing indicator",
            es="Agregar indicador de faltantes",
            pt="Adicionar indicador de valores ausentes",
            de="Indikator für fehlende Werte hinzufügen",
            zh="添加缺失值指示器",
        ),
    )  # type: ignore
    keep_empty_features: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en="When enabled, empty features are kept.",
            es="Cuando está activado, se conservan las características vacías.",
            pt="Quando ativado, as características vazias são mantidas.",
            de="Wenn aktiviert, werden leere Merkmale beibehalten.",
            zh="启用时保留空特征。",
        ),
        alias=MultilingualString(
            en="Keep empty features",
            es="Conservar características vacías",
            pt="Manter características vazias",
            de="Leere Merkmale behalten",
            zh="保留空特征",
        ),
    )  # type: ignore


class KNNImputer(BasicPreprocessingConverter, SklearnWrapper, KNNImputerOperation):
    """Fill missing values by averaging over the K nearest complete neighbours.

    For each sample that contains missing entries, the ``n_neighbors`` nearest
    complete samples (those without any missing value in the imputed feature)
    are located using the ``nan_euclidean`` distance, which handles partially
    observed vectors by ignoring the missing dimensions during distance
    computation. The imputed value is then either the uniform mean or the
    distance-weighted mean of those neighbours, depending on the ``weights``
    parameter.

    Unlike ``SimpleImputer``, which computes a single global statistic per
    column, KNN imputation is instance-based and preserves the local
    correlation structure of the data. All output columns are typed as
    ``Float64`` in DashAI.

    Wraps ``sklearn.impute.KNNImputer``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.impute.KNNImputer.html
    """

    SCHEMA = KNNImputerSchema
    DESCRIPTION = MultilingualString(
        en=("Imputation for completing missing values using k-Nearest Neighbors."),
        es=(
            "Imputación para completar valores faltantes utilizando "
            "k Vecinos Más Cercanos."
        ),
        pt=(
            "Imputação para completar valores ausentes utilizando "
            "k-Vizinhos Mais Próximos."
        ),
        de=(
            "Imputation zum Vervollständigen fehlender Werte mithilfe von k nächsten "
            "Nachbarn."
        ),
        zh="使用 k 近邻算法完成缺失值插补。",
    )
    DISPLAY_NAME = MultilingualString(
        en="KNN Imputer",
        es="Imputador KNN",
        pt="Imputador KNN",
        de="KNN-Imputierer",
        zh="KNN 插补器",
    )
    IMAGE_PREVIEW = "knn_imputer.png"

    metadata = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
    }

    def __init__(self, **kwargs):
        """Initialize the KNNImputer converter.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments matching the converter's
            schema fields. Forwarded to the underlying scikit-learn class.
        """
        super().__init__(**kwargs)

    def infer_output_columns(self, inputs: List[StateItem]) -> StructureDelta:
        """Estimate the output: the scope imputed in place as Float.

        With ``add_indicator``, one Float indicator column is added per
        column that had missing values during fit, a count only known after
        fit.

        Parameters
        ----------
        inputs : list of ColumnItem | BlockItem
            The dataset state items in this converter's scope.

        Returns
        -------
        StructureDelta
            The imputed inputs, plus an indicator block if requested.
        """
        delta = super().infer_output_columns(inputs)
        if self.add_indicator:
            delta.added = self._default_blocks()
        return delta

    def get_output_type(self, column_name: str = None) -> DashAIDataType:
        """Return the DashAI data type produced by this converter for a column.

        Parameters
        ----------
        column_name : str, optional
            Not used; all output columns share the
            same type. Defaults to None.

        Returns
        -------
        DashAIDataType
            A Float type backed by ``pyarrow.float64()``.
        """
        import pyarrow as pa

        return Float(arrow_type=pa.float64())
