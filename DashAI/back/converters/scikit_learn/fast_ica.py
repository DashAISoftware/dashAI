from sklearn.decomposition import FastICA as FastICAOperation

from DashAI.back.api.utils import (
    create_random_state,
    parse_string_to_dict,
    parse_string_to_list,
)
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
    string_field,
    union_type,
)
from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.schema_fields.union_labels import SEED
from DashAI.back.core.utils import MultilingualString
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.value_types import Float, Integer

WHITEN_SWITCH = MultilingualString(
    en="Whiten (older setting)",
    es="Blanquear (opción antigua)",
    pt="Branquear (opção antiga)",
    de="Weißen (ältere Einstellung)",
    zh="白化（旧选项）",
)


class FastICASchema(BaseSchema):
    """Configuration schema for the FastICA converter.

    Defines and validates the hyperparameters passed to
    ``sklearn.decomposition.FastICA``.
    """

    n_components: schema_field(
        none_type(int_field(ge=1)),
        None,
        description=MultilingualString(
            en="Number of components to extract.",
            es="Número de componentes a extraer.",
            pt="Número de componentes a extrair.",
            de="Anzahl der zu extrahierenden Komponenten.",
            zh="要提取的成分数量。",
        ),
        alias=MultilingualString(
            en="Number of components",
            es="Número de componentes",
            pt="Número de componentes",
            de="Anzahl der Komponenten",
            zh="成分数",
        ),
    )  # type: ignore
    algorithm: schema_field(
        enum_field(["parallel", "deflation"]),
        "parallel",
        description=MultilingualString(
            en="Apply parallel or deflational algorithm for FastICA.",
            es="Aplica el algoritmo paralelo o deflacional para FastICA.",
            pt="Aplicar algoritmo paralelo ou deflacional para FastICA.",
            de="Parallelen oder deflationären Algorithmus für FastICA anwenden.",
            zh="为 FastICA 应用并行或紧缩算法。",
        ),
        alias=MultilingualString(
            en="Algorithm",
            es="Algoritmo",
            pt="Algoritmo",
            de="Algorithmus",
            zh="算法",
        ),
    )  # type: ignore
    # Deprecated since version 1.1
    whiten: schema_field(
        none_type(
            union_type(
                enum_field(
                    ["arbitrary-variance", "unit-variance"],
                    labels={
                        "arbitrary-variance": MultilingualString(
                            en="Arbitrary variance",
                            es="Varianza arbitraria",
                            pt="Variância arbitrária",
                            de="Beliebige Varianz",
                            zh="任意方差",
                        ),
                        "unit-variance": MultilingualString(
                            en="Unit variance",
                            es="Varianza unitaria",
                            pt="Variância unitária",
                            de="Einheitsvarianz",
                            zh="单位方差",
                        ),
                    },
                ),
                labeled(bool_field(), WHITEN_SWITCH),
            )
        ),
        "unit-variance",
        description=MultilingualString(
            en=(
                "How the data is whitened: “Arbitrary variance” or “Unit variance”. "
                "When “Whiten (older setting)” is enabled, the data is whitened."
            ),
            es=(
                "Cómo se blanquean los datos: “Varianza arbitraria” o “Varianza "
                "unitaria”. Cuando “Blanquear (opción antigua)” está activado, los "
                "datos se blanquean."
            ),
            pt=(
                "Como os dados são branqueados: “Variância arbitrária” ou "
                "“Variância unitária”. Quando “Branquear (opção antiga)” está "
                "ativado, os dados são branqueados."
            ),
            de=(
                "Wie die Daten geweißt werden: “Beliebige Varianz” oder "
                "“Einheitsvarianz”. Wenn “Weißen (ältere Einstellung)” aktiviert "
                "ist, werden die Daten geweißt."
            ),
            zh="数据的白化方式：“任意方差”或“单位方差”。启用“白化（旧选项）”时对数据进行白化处理。",
        ),
        alias=MultilingualString(
            en="Whiten",
            es="Blanquear",
            pt="Branquear",
            de="Whitening anwenden",
            zh="白化",
        ),
    )  # type: ignore
    fun: schema_field(
        enum_field(["logcosh", "exp", "cube"]),
        "logcosh",
        description=MultilingualString(
            en=(
                "Functional form of the G function used in the approximation "
                "to neg-entropy."
            ),
            es=(
                "Forma funcional de la función G utilizada en la aproximación "
                "a la neguentropía."
            ),
            pt=("Forma funcional da função G usada na aproximação da negentropia."),
            de=(
                "Funktionale Form der G-Funktion, die bei der Annäherung an "
                "Negentropie verwendet wird."
            ),
            zh="用于近似负熵的 G 函数的函数形式。",
        ),
        alias=MultilingualString(
            en="Function",
            es="Función",
            pt="Função",
            de="Funktion",
            zh="函数",
        ),
    )  # type: ignore
    fun_args: schema_field(
        none_type(string_field()),
        None,
        description=MultilingualString(
            en="Arguments to the G function.",
            es="Argumentos de la función G.",
            pt="Argumentos da função G.",
            de="Argumente für die G-Funktion.",
            zh="G 函数的参数。",
        ),
        alias=MultilingualString(
            en="Function arguments",
            es="Argumentos de la función",
            pt="Argumentos da função",
            de="Funktionsargumente",
            zh="函数参数",
        ),
    )  # type: ignore
    max_iter: schema_field(
        int_field(ge=1),
        200,
        description=MultilingualString(
            en="Maximum number of iterations to perform.",
            es="Número máximo de iteraciones a realizar.",
            pt="Número máximo de iterações a realizar.",
            de="Maximale Anzahl der durchzuführenden Iterationen.",
            zh="执行的最大迭代次数。",
        ),
        alias=MultilingualString(
            en="Max iterations",
            es="Iteraciones máximas",
            pt="Iterações máximas",
            de="Maximale Iterationen",
            zh="最大迭代次数",
        ),
    )  # type: ignore
    tol: schema_field(
        float_field(ge=0.0),
        1e-04,
        description=MultilingualString(
            en="Tolerance on update at each iteration.",
            es="Tolerancia en la actualización en cada iteración.",
            pt="Tolerância na atualização em cada iteração.",
            de="Toleranz bei der Aktualisierung in jeder Iteration.",
            zh="每次迭代更新的容差。",
        ),
        alias=MultilingualString(
            en="Tolerance",
            es="Tolerancia",
            pt="Tolerância",
            de="Toleranz",
            zh="容差",
        ),
    )  # type: ignore
    w_init: schema_field(
        none_type(string_field()),
        None,
        description=MultilingualString(
            en="Initial guess for the unmixing matrix.",
            es="Estimación inicial de la matriz de separación.",
            pt="Estimativa inicial para a matriz de separação.",
            de="Anfangsschätzung für die Trennungsmatrix.",
            zh="分离矩阵的初始猜测值。",
        ),
        alias=MultilingualString(
            en="Initial unmixing matrix",
            es="Matriz de separación inicial",
            pt="Matriz de separação inicial",
            de="Anfängliche Entmischungsmatrix",
            zh="初始解混矩阵",
        ),
    )  # type: ignore
    whiten_solver: schema_field(
        enum_field(["eigh", "svd"]),
        "svd",
        description=MultilingualString(
            en="The solver to use for whitening.",
            es="Método a utilizar para el blanqueo.",
            pt="O solucionador a usar para o branqueamento.",
            de="Der zu verwendende Löser für die Weißung.",
            zh="用于白化的求解器。",
        ),
        alias=MultilingualString(
            en="Whitening solver",
            es="Solucionador de blanqueo",
            pt="Solucionador de branqueamento",
            de="Löser für das Whitening",
            zh="白化求解器",
        ),
    )  # type: ignore
    random_state: schema_field(
        none_type(union_type(labeled(int_field(), SEED), enum_field(["RandomState"]))),
        None,
        description=MultilingualString(
            en=(
                "Used to initialize the “Initial unmixing matrix” with a normal "
                "distribution when it is not specified. A “Fixed seed” gives "
                "reproducible results."
            ),
            es=(
                "Se usa para inicializar la “Matriz de separación inicial” con "
                "una distribución normal si no se indica. Una “Semilla fija” da "
                "resultados reproducibles."
            ),
            pt=(
                "Usado para inicializar a “Matriz de separação inicial” com uma "
                "distribuição normal se não for indicada. Uma “Semente fixa” dá "
                "resultados reproduzíveis."
            ),
            de=(
                "Initialisiert die “Anfängliche Entmischungsmatrix” mit einer "
                "Normalverteilung, wenn sie nicht angegeben ist. Ein “Fester "
                "Startwert” liefert reproduzierbare Ergebnisse."
            ),
            zh="未指定“初始解混矩阵”时用正态分布对其初始化。“固定种子”可获得可重现的结果。",
        ),
        alias=MultilingualString(
            en="Random state",
            es="Estado aleatorio",
            pt="Estado aleatório",
            de="Zufallszustand",
            zh="随机状态",
        ),
    )  # type: ignore


class FastICA(
    ComponentsOutputMixin,
    DimensionalityReductionConverter,
    SklearnWrapper,
    FastICAOperation,
):
    """Decompose features into statistically independent components using FastICA.

    Independent Component Analysis (ICA) models the observed data X as a linear
    mixture X = A S of latent source signals S that are assumed to be mutually
    statistically independent and non-Gaussian. FastICA recovers the unmixing
    matrix W = A^{-1} by maximising the non-Gaussianity of the projected
    components, using the fixed-point iteration algorithm of Hyvärinen & Oja.

    Typical applications include blind source separation (e.g. recovering
    individual audio signals from a mixture of microphone recordings), removal
    of artefacts from EEG/fMRI signals, and feature extraction for image
    processing where latent factors are expected to be non-Gaussian.

    Key properties:

    - Unsupervised: does not require labels.
    - The ``algorithm`` parameter selects between a fully parallel update
      (faster) and a sequential deflation strategy (more stable for some data).
    - The contrast function ``fun`` (logcosh, exp, or cube) controls the
      approximation to negentropy used as the independence criterion.
    - Data are whitened before ICA unless ``whiten=False``; the ``whiten_solver``
      parameter selects between an eigenvalue decomposition and SVD.
    - Component signs and ordering are arbitrary and may differ between runs.

    Wraps scikit-learn's ``FastICA``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.FastICA.html
    - [2] Hyvärinen, A. & Oja, E. (2000). "Independent Component Analysis:
        Algorithms and Applications." Neural Networks, 13(4-5), 411-430.
    """

    SCHEMA = FastICASchema
    N_COMPONENTS_FEATURES_BOUNDED: bool = False
    DESCRIPTION = MultilingualString(
        en="FastICA: a fast algorithm for Independent Component Analysis.",
        es=(
            "FastICA: un algoritmo rápido para "
            "el Análisis de Componentes Independientes."
        ),
        pt=(
            "FastICA: um algoritmo rápido para a Análise de Componentes Independentes."
        ),
        de="FastICA: ein schneller Algorithmus für die Unabhängige Komponentenanalyse.",
        zh="FastICA：一种快速的独立成分分析算法。",
    )
    DISPLAY_NAME = MultilingualString(
        en="Fast ICA", es="Fast ICA", pt="Fast ICA", de="Fast ICA", zh="Fast ICA"
    )
    IMAGE_PREVIEW = "fast_ica.png"

    metadata = {
        "allowed_types": [Float, Integer],
        "allowed_dtypes": [],
    }

    def __init__(self, **kwargs):
        """Initialize the FastICA converter.

        Parameters
        ----------
        **kwargs
            Configuration keyword arguments matching the converter's
            schema fields. Forwarded to the underlying scikit-learn class.
        """
        self.fun_args = kwargs.pop("fun_args", None)
        if self.fun_args is not None:
            self.fun_args = parse_string_to_dict(self.fun_args)
        kwargs["fun_args"] = self.fun_args

        self.w_init = kwargs.pop("w_init", None)
        if self.w_init is not None:
            self.w_init = [parse_string_to_list(self.w_init)]
        kwargs["w_init"] = self.w_init

        self.random_state = kwargs.pop("random_state", None)
        if self.random_state == "RandomState":
            self.random_state = create_random_state()
        kwargs["random_state"] = self.random_state

        super().__init__(**kwargs)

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
