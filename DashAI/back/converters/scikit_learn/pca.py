from sklearn.decomposition import PCA as PCAOPERATION

from DashAI.back.api.utils import create_random_state
from DashAI.back.converters.category.dimensionality_reduction import (
    DimensionalityReductionConverter,
)
from DashAI.back.converters.sklearn_wrapper import SklearnWrapper
from DashAI.back.converters.structure_mixins import ComponentsOutputMixin
from DashAI.back.core.schema_fields import (
    bool_field,
    enum_field,
    float_field,
    int_field,
    labeled,
    none_type,
    schema_field,
    union_type,
)
from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.schema_fields.union_labels import SEED
from DashAI.back.core.utils import MultilingualString
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.value_types import Float, Integer

SVD_SOLVER_LABELS = {
    "auto": MultilingualString(
        en="Automatic",
        es="Automático",
        pt="Automático",
        de="Automatisch",
        zh="自动",
    ),
    "full": MultilingualString(
        en="Full (exact SVD)",
        es="Completo (SVD exacta)",
        pt="Completo (SVD exata)",
        de="Vollständig (exakte SVD)",
        zh="完整（精确 SVD）",
    ),
    "covariance_eigh": MultilingualString(
        en="Covariance eigendecomposition",
        es="Autodescomposición de la covarianza",
        pt="Autodecomposição da covariância",
        de="Eigenzerlegung der Kovarianz",
        zh="协方差特征分解",
    ),
    "arpack": MultilingualString(
        en="ARPACK (truncated)",
        es="ARPACK (truncado)",
        pt="ARPACK (truncado)",
        de="ARPACK (abgeschnitten)",
        zh="ARPACK（截断）",
    ),
    "randomized": MultilingualString(
        en="Randomized",
        es="Aleatorizado",
        pt="Aleatorizado",
        de="Randomisiert",
        zh="随机化",
    ),
}

#: Power iteration normalizers, shared with TruncatedSVD.
POWER_ITERATION_NORMALIZER_LABELS = {
    "auto": MultilingualString(
        en="Automatic",
        es="Automático",
        pt="Automático",
        de="Automatisch",
        zh="自动",
    ),
    "QR": MultilingualString(
        en="QR decomposition",
        es="Descomposición QR",
        pt="Decomposição QR",
        de="QR-Zerlegung",
        zh="QR 分解",
    ),
    "LU": MultilingualString(
        en="LU decomposition",
        es="Descomposición LU",
        pt="Decomposição LU",
        de="LU-Zerlegung",
        zh="LU 分解",
    ),
}


N_COMPONENTS_COUNT = MultilingualString(
    en="Number of components",
    es="Número de componentes",
    pt="Número de componentes",
    de="Anzahl der Komponenten",
    zh="成分数量",
)
N_COMPONENTS_VARIANCE = MultilingualString(
    en="Fraction of the variance to keep",
    es="Fracción de la varianza a conservar",
    pt="Fração da variância a manter",
    de="Anteil der zu erhaltenden Varianz",
    zh="要保留的方差比例",
)
ALL_COMPONENTS = MultilingualString(
    en="All the components",
    es="Todas las componentes",
    pt="Todos os componentes",
    de="Alle Komponenten",
    zh="全部成分",
)
ITERATIONS_COUNT = MultilingualString(
    en="Number of iterations",
    es="Número de iteraciones",
    pt="Número de iterações",
    de="Anzahl der Iterationen",
    zh="迭代次数",
)
AUTOMATIC = MultilingualString(
    en="Chosen by the solver",
    es="Elegido por el solucionador",
    pt="Escolhido pelo solucionador",
    de="Vom Löser gewählt",
    zh="由求解器选择",
)


class PCASchema(BaseSchema):
    """Configuration schema for the PCA converter.

    Defines and validates the hyperparameters passed to
    ``sklearn.decomposition.PCA``.
    """

    n_components: schema_field(
        none_type(
            union_type(
                labeled(int_field(ge=1), N_COMPONENTS_COUNT),
                labeled(float_field(gt=0.0, lt=1.0), N_COMPONENTS_VARIANCE),
                enum_field(["mle"]),
            ),
            none_label=ALL_COMPONENTS,
        ),
        2,
        description=MultilingualString(
            en=(
                "Number of components to keep. “All the components” keeps every "
                "component."
            ),
            es=(
                "Número de componentes a conservar. “Todas las componentes” las "
                "conserva todas."
            ),
            pt=(
                "Número de componentes a manter. “Todos os componentes” mantém "
                "todos eles."
            ),
            de=(
                "Anzahl der beizubehaltenden Komponenten. “Alle Komponenten” "
                "behält sämtliche Komponenten."
            ),
            zh="要保留的成分数量。“全部成分”会保留所有成分。",
        ),
        alias=MultilingualString(
            en="Number of components",
            es="Número de componentes",
            pt="Número de componentes",
            de="Anzahl der Komponenten",
            zh="成分数",
        ),
    )  # type: ignore
    whiten: schema_field(
        bool_field(),
        False,
        description=MultilingualString(
            en=(
                "When enabled, the components are scaled to ensure uncorrelated "
                "outputs with unit variances. May improve downstream estimators."
            ),
            es=(
                "Cuando está activado, las componentes se escalan para asegurar "
                "salidas no correlacionadas con varianzas unitarias. Puede mejorar "
                "estimadores posteriores."
            ),
            pt=(
                "Quando ativado, os componentes são escalonados para garantir saídas "
                "não correlacionadas com variâncias unitárias. Pode melhorar "
                "estimadores posteriores."
            ),
            de=(
                "Wenn aktiviert, werden die Komponenten skaliert, um unkorrelierte "
                "Ausgaben mit Einheitsvarianz zu gewährleisten. Kann nachgelagerte "
                "Schätzer verbessern."
            ),
            zh="启用时，缩放成分以确保输出不相关且方差为 1，可提升后续估计器性能。",
        ),
        alias=MultilingualString(
            en="Whiten",
            es="Blanquear",
            pt="Branquear",
            de="Whitening anwenden",
            zh="白化",
        ),
    )  # type: ignore
    svd_solver: schema_field(
        enum_field(
            ["auto", "full", "covariance_eigh", "arpack", "randomized"],
            labels=SVD_SOLVER_LABELS,
        ),
        "auto",
        description=MultilingualString(
            en=(
                "Solver to use for eigendecomposition. “Automatic” picks the most "
                "suitable one for the data."
            ),
            es=(
                "Solucionador para la descomposición en valores propios. “Automático” "
                "elige el más apropiado según los datos."
            ),
            pt=(
                "Solucionador para a decomposição espectral. “Automático” escolhe o "
                "mais adequado para os dados."
            ),
            de=(
                "Löser für die Eigenzerlegung. “Automatisch” wählt den am besten "
                "geeigneten entsprechend der Daten."
            ),
            zh="用于特征分解的求解器。“自动”根据数据选择最合适的求解器。",
        ),
        alias=MultilingualString(
            en="SVD solver",
            es="Solucionador SVD",
            pt="Solucionador SVD",
            de="Löser für die SVD",
            zh="SVD 求解器",
        ),
    )  # type: ignore
    tol: schema_field(
        float_field(ge=0.0),
        0.0,
        description=MultilingualString(
            en=(
                "Tolerance for singular values when the SVD solver is "
                "“ARPACK (truncated)”."
            ),
            es=(
                "Tolerancia para valores singulares cuando el solucionador SVD es "
                "“ARPACK (truncado)”."
            ),
            pt=(
                "Tolerância para valores singulares quando o solucionador SVD é "
                "“ARPACK (truncado)”."
            ),
            de=(
                "Toleranz für Singulärwerte, wenn der Löser für die SVD "
                "“ARPACK (abgeschnitten)” ist."
            ),
            zh="SVD 求解器为“ARPACK（截断）”时奇异值的容差。",
        ),
        alias=MultilingualString(
            en="Tolerance",
            es="Tolerancia",
            pt="Tolerância",
            de="Toleranz",
            zh="容差",
        ),
    )  # type: ignore
    iterated_power: schema_field(
        union_type(
            labeled(int_field(ge=1), ITERATIONS_COUNT),
            enum_field(["auto"], labels={"auto": AUTOMATIC}),
        ),
        "auto",
        description=MultilingualString(
            en=(
                "Number of iterations for the power method when the SVD solver is "
                "“Randomized”."
            ),
            es=(
                "Número de iteraciones para el método de potencia cuando el "
                "solucionador SVD es “Aleatorizado”."
            ),
            pt=(
                "Número de iterações para o método de potência quando o "
                "solucionador SVD é “Aleatorizado”."
            ),
            de=(
                "Anzahl der Iterationen für die Potenzmethode, wenn der Löser für "
                "die SVD “Randomisiert” ist."
            ),
            zh="SVD 求解器为“随机化”时幂方法的迭代次数。",
        ),
        alias=MultilingualString(
            en="Power iterations",
            es="Iteraciones de potencia",
            pt="Iterações de potência",
            de="Potenziterationen",
            zh="幂迭代次数",
        ),
    )  # type: ignore
    n_oversamples: schema_field(
        int_field(ge=1),
        10,
        description=MultilingualString(
            en=(
                "Number of extra random vectors sampled to keep the problem well "
                "conditioned when the SVD solver is “Randomized”."
            ),
            es=(
                "Número de vectores aleatorios adicionales que se muestrean para "
                "mantener un buen condicionamiento cuando el solucionador SVD es "
                "“Aleatorizado”."
            ),
            pt=(
                "Número de vetores aleatórios adicionais amostrados para manter um "
                "bom condicionamento quando o solucionador SVD é “Aleatorizado”."
            ),
            de=(
                "Anzahl zusätzlicher Zufallsvektoren, die für eine gute "
                "Konditionierung gezogen werden, wenn der Löser für die SVD "
                "“Randomisiert” ist."
            ),
            zh=("SVD 求解器为“随机化”时，为保持良好条件数而额外采样的随机向量数量。"),
        ),
        alias=MultilingualString(
            en="Number of oversamples",
            es="Número de sobremuestras",
            pt="Número de sobreamostras",
            de="Anzahl zusätzlicher Stichproben",
            zh="过采样数量",
        ),
    )  # type: ignore
    power_iteration_normalizer: schema_field(
        none_type(
            enum_field(["auto", "QR", "LU"], labels=POWER_ITERATION_NORMALIZER_LABELS)
        ),
        "auto",
        description=MultilingualString(
            en=(
                "How the power iteration normalizer is computed: “Automatic”, "
                "“QR decomposition” or “LU decomposition”. Not used by the "
                "“ARPACK (truncated)” solver."
            ),
            es=(
                "Cómo se calcula el normalizador de iteración de potencia: "
                "“Automático”, “Descomposición QR” o “Descomposición LU”. No se usa "
                "con el solucionador “ARPACK (truncado)”."
            ),
            pt=(
                "Como o normalizador de iteração de potência deve ser calculado: "
                "“Automático”, “Decomposição QR” ou “Decomposição LU”. Não usado com "
                "o solucionador “ARPACK (truncado)”."
            ),
            de=(
                "Wie die Normalisierung der Potenziteration berechnet wird: "
                "“Automatisch”, “QR-Zerlegung” oder “LU-Zerlegung”. Wird vom Löser "
                "“ARPACK (abgeschnitten)” nicht verwendet."
            ),
            zh=(
                "幂迭代归一化器的计算方式：“自动”、“QR 分解”或“LU 分解”。"
                "“ARPACK（截断）”求解器不使用此参数。"
            ),
        ),
        alias=MultilingualString(
            en="Power iteration normalizer",
            es="Normalizador de la iteración de potencia",
            pt="Normalizador da iteração de potência",
            de="Normalisierung der Potenziteration",
            zh="幂迭代归一化方式",
        ),
    )  # type: ignore
    random_state: schema_field(
        none_type(union_type(labeled(int_field(), SEED), enum_field(["RandomState"]))),
        None,
        description=MultilingualString(
            en=(
                "Used by the “ARPACK (truncated)” and “Randomized” solvers. A "
                "“Fixed seed” gives reproducible results."
            ),
            es=(
                "Usado con los solucionadores “ARPACK (truncado)” y “Aleatorizado”. "
                "Una “Semilla fija” da resultados reproducibles."
            ),
            pt=(
                "Usado com os solucionadores “ARPACK (truncado)” e “Aleatorizado”. "
                "Uma “Semente fixa” dá resultados reproduzíveis."
            ),
            de=(
                "Wird von den Lösern “ARPACK (abgeschnitten)” und “Randomisiert” "
                "verwendet. Ein “Fester Startwert” liefert reproduzierbare Ergebnisse."
            ),
            zh=(
                "使用“ARPACK（截断）”或“随机化”求解器时使用。"
                "“固定种子”可获得可重现的结果。"
            ),
        ),
        alias=MultilingualString(
            en="Random state",
            es="Estado aleatorio",
            pt="Estado aleatório",
            de="Zufallszustand",
            zh="随机状态",
        ),
    )  # type: ignore


class PCA(
    ComponentsOutputMixin,
    DimensionalityReductionConverter,
    SklearnWrapper,
    PCAOPERATION,
):
    """Reduce dimensionality using Principal Component Analysis (PCA).

    PCA finds a set of orthogonal axes (principal components) that successively
    capture the greatest amount of variance in the data. Given a centered data
    matrix X of shape (n_samples, n_features), the method computes the
    eigen-decomposition of the covariance matrix X^T X / (n-1), retaining only
    the top ``n_components`` eigenvectors. The data are then projected onto this
    lower dimensional subspace.

    PCA is well suited for preprocessing high dimensional continuous data before
    applying machine learning models, for visualisation of multivariate datasets,
    and for noise reduction. The ``whiten`` option rescales each component to
    unit variance, which can improve the performance of downstream estimators that
    assume spherical features (e.g. RBF-kernel SVMs).

    Key properties:

    - Linear, unsupervised transformation.
    - Components are ordered by descending explained variance.
    - Setting ``n_components`` to a float in (0, 1) automatically selects the
      number of components needed to explain that fraction of total variance.
    - ``n_components='mle'`` uses Minka's MLE to estimate the intrinsic
      dimensionality of the data.
    - Supports full, randomized, and ARPACK solvers for scalability.

    Wraps scikit-learn's ``PCA``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.PCA.html
    - [2] Pearson, K. (1901). "On lines and planes of closest fit to systems of
        points in space." Philosophical Magazine, 2(11), 559-572.
    - [3] Hotelling, H. (1933). "Analysis of a complex of statistical variables
        into principal components." Journal of Educational Psychology, 24(6),
        417-441.
    """

    SCHEMA = PCASchema
    DESCRIPTION = MultilingualString(
        en=(
            "Principal Component Analysis (PCA) is a dimensionality reduction "
            "technique used to simplify complex datasets while retaining as much "
            "variability as possible."
        ),
        es=(
            "El Análisis de Componentes Principales (PCA) es una técnica de "
            "reducción de dimensionalidad usada para simplificar conjuntos de "
            "datos complejos conservando tanta variabilidad como sea posible."
        ),
        pt=(
            "A Análise de Componentes Principais (PCA) é uma técnica de "
            "redução de dimensionalidade usada para simplificar conjuntos de "
            "dados complexos conservando o máximo de variabilidade possível."
        ),
        de=(
            "Hauptkomponentenanalyse (PCA) ist eine Dimensionsreduktionstechnik, "
            "die zur Vereinfachung komplexer Datensätze verwendet wird, "
            "während so viel Variabilität wie möglich erhalten bleibt."
        ),
        zh=(
            "主成分分析（PCA）是一种降维技术，用于简化复杂数据集，"
            "同时尽可能保留最多的变异性。"
        ),
    )
    SHORT_DESCRIPTION = MultilingualString(
        en="Dimensionality reduction using PCA.",
        es="Reducción de dimensionalidad usando PCA.",
        pt="Redução de dimensionalidade usando PCA.",
        de="Dimensionsreduktion mittels PCA.",
        zh="使用 PCA（主成分分析）进行降维。",
    )
    DISPLAY_NAME = MultilingualString(
        en="Principal Component Analysis (PCA)",
        es="Análisis de Componentes Principales (PCA)",
        pt="Análise de Componentes Principais (PCA)",
        de="Hauptkomponentenanalyse (PCA)",
        zh="PCA（主成分分析）",
    )
    IMAGE_PREVIEW = "pca.png"

    metadata = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
    }

    def __init__(self, **kwargs):
        """Initialize the PCA converter.

        Handles the ``"RandomState"`` sentinel for ``random_state`` by converting
        it to a new ``numpy.RandomState`` instance at initialization time.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments matching ``PCASchema`` fields.
            If ``random_state`` is ``"RandomState"``, a fresh ``numpy.RandomState``
            instance is created automatically.
        """
        self.random_state = kwargs.pop("random_state", None)
        if self.random_state == "RandomState":
            self.random_state = create_random_state()
        kwargs["random_state"] = self.random_state

        super().__init__(**kwargs)

    def fit(self, x, y=None):
        x_pandas = x.to_pandas() if hasattr(x, "to_pandas") else x
        n_samples, n_features = x_pandas.shape
        max_components = min(n_samples, n_features)
        if isinstance(self.n_components, int) and self.n_components > max_components:
            raise ValueError(
                f"'Number of components' is {self.n_components}, more than "
                f"the {max_components} the data allows (the smaller of its "
                f"rows and selected columns). Lower it to at most "
                f"{max_components}, or select more columns in the converter "
                "scope."
            )
        return super().fit(x, y)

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
