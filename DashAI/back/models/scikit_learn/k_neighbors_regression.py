from sklearn.neighbors import KNeighborsRegressor as _KNeighborsRegressor

from DashAI.back.core.schema_fields import (
    BaseSchema,
    enum_field,
    int_field,
    search_space,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.regression_model import RegressionModel
from DashAI.back.models.scikit_learn.sklearn_like_regressor import SklearnLikeRegressor


class KNeighborsRegressionSchema(BaseSchema):
    """Schema that configures the K-Nearest Neighbours Regressor.

    KNeighborsRegressor predicts the target by averaging the targets of the
    ``n_neighbors`` nearest training samples. The underlying implementation is
    ``sklearn.neighbors.KNeighborsRegressor``.
    """

    n_neighbors: search_space(
        int_field(ge=1),
        fixed=5,
        low=1,
        high=50,
        description=MultilingualString(
            en="Number of neighbours to use for the prediction.",
            es="Número de vecinos a usar para la predicción.",
            pt="Número de vizinhos a usar para a previsão.",
            de="Anzahl der Nachbarn für die Vorhersage.",
            zh="用于预测的邻居数量。",
        ),
        alias=MultilingualString(
            en="Number of neighbors",
            es="Número de vecinos",
            pt="Número de vizinhos",
            de="Anzahl der Nachbarn",
            zh="邻居数",
        ),
    )  # type: ignore

    weights: search_space(
        enum_field(enum=["uniform", "distance"]),
        fixed="uniform",
        description=MultilingualString(
            en=(
                "Weight function used in prediction. “Every neighbour counts the same” "
                "weights all neighbours equally; “Closer neighbours count more” "
                "weights by inverse distance."
            ),
            es=(
                "Función de pesos usada en la predicción. “Todos los vecinos pesan "
                "igual” pondera igual todos los vecinos; “Los vecinos más cercanos "
                "pesan más” pondera por distancia inversa."
            ),
            pt=(
                "Função de pesos usada na previsão. “Todos os vizinhos pesam igual” "
                "pondera igualmente todos os vizinhos; “Vizinhos mais próximos pesam "
                "mais” pondera pela distância inversa."
            ),
            de=(
                "Gewichtungsfunktion für die Vorhersage. “Alle Nachbarn zählen gleich” "
                "gewichtet alle Nachbarn gleich; “Nähere Nachbarn zählen mehr” "
                "gewichtet nach inverser Distanz."
            ),
            zh=(
                "预测中使用的权重函数。“所有邻居权重相同”对所有邻居等权；"
                "“越近的邻居权重越大”按距离倒数加权。"
            ),
        ),
        alias=MultilingualString(
            en="Weights", es="Pesos", pt="Pesos", de="Gewichte", zh="权重"
        ),
    )  # type: ignore

    algorithm: search_space(
        enum_field(enum=["auto", "ball_tree", "kd_tree", "brute"]),
        fixed="auto",
        description=MultilingualString(
            en=(
                "Algorithm used to compute nearest neighbours. “Chosen from the data” "
                "selects the best one based on the training data."
            ),
            es=(
                "Algoritmo para calcular los vecinos más cercanos. “Elegido a partir "
                "de los datos” selecciona el mejor en función de los datos de "
                "entrenamiento."
            ),
            pt=(
                "Algoritmo para calcular os vizinhos mais próximos. “Escolhido a "
                "partir dos dados” seleciona o melhor com base nos dados de "
                "treinamento."
            ),
            de=(
                "Algorithmus zur Berechnung der nächsten Nachbarn. “Anhand der Daten "
                "gewählt” wählt den besten basierend auf den Trainingsdaten."
            ),
            zh="用于计算最近邻的算法。“根据数据自动选择”根据训练数据自动选择最优算法。",
        ),
        alias=MultilingualString(
            en="Algorithm", es="Algoritmo", pt="Algoritmo", de="Algorithmus", zh="算法"
        ),
    )  # type: ignore

    leaf_size: search_space(
        int_field(ge=1),
        fixed=30,
        low=5,
        high=100,
        description=MultilingualString(
            en=(
                "Leaf size passed to BallTree or KDTree. Affects query speed "
                "and memory required to store the tree."
            ),
            es=(
                "Tamaño de hoja pasado a BallTree o KDTree. Afecta la velocidad "
                "de consulta y la memoria requerida para almacenar el árbol."
            ),
            pt=(
                "Tamanho de folha passado ao BallTree ou KDTree. Afeta a velocidade "
                "de consulta e a memória necessária para armazenar a árvore."
            ),
            de=(
                "Blattgröße für BallTree oder KDTree. Beeinflusst die "
                "Abfragegeschwindigkeit "
                "und den Speicherbedarf für den Baum."
            ),
            zh="传递给 BallTree 或 KDTree 的叶子大小，影响查询速度和树的内存占用。",
        ),
        alias=MultilingualString(
            en="Leaf size",
            es="Tamaño de hoja",
            pt="Tamanho de folha",
            de="Blattgröße",
            zh="叶子大小",
        ),
    )  # type: ignore

    metric: search_space(
        enum_field(enum=["minkowski", "euclidean", "manhattan", "chebyshev"]),
        fixed="minkowski",
        description=MultilingualString(
            en="Distance metric to use for the neighbour search.",
            es="Métrica de distancia para la búsqueda de vecinos.",
            pt="Métrica de distância para a busca de vizinhos.",
            de="Distanzmetrik für die Nachbarsuche.",
            zh="用于邻居搜索的距离度量。",
        ),
        alias=MultilingualString(
            en="Metric", es="Métrica", pt="Métrica", de="Metrik", zh="距离度量"
        ),
    )  # type: ignore


class KNeighborsRegression(RegressionModel, SklearnLikeRegressor, _KNeighborsRegressor):
    """K-Nearest Neighbours regressor that averages the targets of nearest samples.

    KNeighborsRegressor predicts the target value by computing the (weighted)
    mean of the ``n_neighbors`` closest training points. It is a non-parametric
    method: no training phase is needed, and predictions can capture nonlinear
    patterns. Performance degrades in high dimensional spaces.

    Key hyperparameters include ``n_neighbors``, ``weights``, ``algorithm``, and
    ``metric``. The implementation wraps scikit-learn's ``KNeighborsRegressor``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.KNeighborsRegressor.html
    """

    SCHEMA = KNeighborsRegressionSchema
    DISPLAY_NAME: str = MultilingualString(
        en="K-Nearest Neighbours Regression",
        es="Regresión K Vecinos Más Cercanos",
        pt="Regressor K-Vizinhos",
        de="K-Nächste-Nachbarn-Regression",
        zh="K 近邻回归",
    )
    DESCRIPTION: str = MultilingualString(
        en="Nonparametric regression that predicts by averaging nearest neighbours.",
        es=(
            "Regresión no paramétrica que predice promediando los vecinos más cercanos."
        ),
        pt=(
            "Regressão não paramétrica que prevê calculando a média dos vizinhos "
            "mais próximos."
        ),
        de=(
            "Nichtparametrische Regression, die durch Mittelung der nächsten "
            "Nachbarn vorhersagt."
        ),
        zh="通过对最近邻样本取平均进行预测的非参数回归方法。",
    )
    COLOR: str = "#FFA726"
    ICON: str = "ScatterPlot"

    def __init__(self, **kwargs) -> None:
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper.
        """
        super().__init__(**kwargs)
