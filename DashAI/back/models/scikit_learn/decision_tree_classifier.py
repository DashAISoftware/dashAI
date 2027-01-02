from sklearn.tree import DecisionTreeClassifier as _DecisionTreeClassifier

from DashAI.back.core.schema_fields import (
    BaseSchema,
    enum_field,
    float_field,
    int_field,
    none_type,
    schema_field,
    search_space,
    union_type,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.scikit_learn.sklearn_like_classifier import (
    SklearnLikeClassifier,
)
from DashAI.back.models.tabular_classification_model import TabularClassificationModel


class DecisionTreeClassifierSchema(BaseSchema):
    """Schema that configures the Decision Tree Classifier.

    Decision Trees are a nonparametric supervised classification method that
    recursively partitions the feature space by learning axis-aligned decision rules
    inferred from training data. The tree structure is built using the CART algorithm.
    The underlying implementation is ``sklearn.tree.DecisionTreeClassifier``.
    """

    criterion: search_space(
        enum_field(enum=["entropy", "gini", "log_loss"]),
        fixed="gini",
        description=MultilingualString(
            en=(
                "The function to measure the quality of a split. Supported criteria "
                'are "gini" for the Gini impurity and "log_loss" and "entropy" both '
                "for the Shannon information gain."
            ),
            es=(
                "La función para medir la calidad de una división. Los criterios "
                'soportados son "gini" para la impureza de Gini y "log_loss" y '
                '"entropy" para la ganancia de información de Shannon.'
            ),
            pt=(
                "A função para medir a qualidade de uma divisão. Os critérios "
                'suportados são "gini" para a impureza de Gini e "log_loss" e '
                '"entropy" para o ganho de informação de Shannon.'
            ),
            de=(
                "Die Funktion zur Messung der Qualität einer Aufteilung. Unterstützte "
                "Kriterien sind 'gini' für die Gini-Unreinheit sowie 'log_loss' und "
                "'entropy' für den Shannon-Informationsgewinn."
            ),
            zh=(
                "衡量分裂质量的函数。支持的准则有：'gini'（基尼不纯度）、"
                "'log_loss' 和 'entropy'（香农信息增益）。"
            ),
        ),
        alias=MultilingualString(
            en="Criterion", es="Criterio", pt="Critério", de="Kriterium", zh="准则"
        ),
    )  # type: ignore
    max_depth: search_space(
        none_type(int_field(ge=1)),
        fixed=None,
        low=1,
        high=10,
        description=MultilingualString(
            en=(
                "The maximum depth of the tree. Nodes are expanded until they "
                "reach this depth, until all leaves are pure or until all leaves "
                "contain fewer than 'Min samples split' samples."
            ),
            es=(
                "La profundidad máxima del árbol. Los nodos se expanden hasta "
                "alcanzar esta profundidad, hasta que todas las hojas sean puras o "
                "hasta que todas las hojas contengan menos muestras que "
                "'Mínimas muestras de división'."
            ),
            pt=(
                "A profundidade máxima da árvore. Os nós são expandidos até "
                "atingir essa profundidade, até que todas as folhas sejam puras ou "
                "até que todas as folhas contenham menos amostras que "
                "'Mín. amostras de divisão'."
            ),
            de=(
                "Die maximale Tiefe des Baums. Knoten werden erweitert, bis sie "
                "diese Tiefe erreichen, bis alle Blätter rein sind oder bis alle "
                "Blätter weniger Stichproben als 'Minimale Aufteilungsstichproben' "
                "enthalten."
            ),
            zh=(
                "树的最大深度。节点持续扩展，直至达到此深度、所有叶节点纯净，"
                "或叶节点包含的样本数少于“最小分裂样本数”。"
            ),
        ),
        alias=MultilingualString(
            en="Max depth",
            es="Profundidad máxima",
            pt="Profundidade máxima",
            de="Maximale Tiefe",
            zh="最大深度",
        ),
    )  # type: ignore
    min_samples_split: search_space(
        int_field(ge=2),
        fixed=2,
        low=2,
        high=5,
        description=MultilingualString(
            en="The minimum number of samples required to split an internal node.",
            es="El número mínimo de muestras requeridas para dividir un nodo interno.",
            pt="O número mínimo de amostras necessárias para dividir um nó interno.",
            de="Mindestanzahl von Stichproben zum Aufteilen eines internen Knotens.",
            zh="分裂内部节点所需的最少样本数。",
        ),
        alias=MultilingualString(
            en="Min samples split",
            es="Mínimas muestras de división",
            pt="Mín. amostras de divisão",
            de="Minimale Aufteilungsstichproben",
            zh="最小分裂样本数",
        ),
    )  # type: ignore
    min_samples_leaf: search_space(
        int_field(ge=1),
        fixed=1,
        low=1,
        high=5,
        description=MultilingualString(
            en="The minimum number of samples required to be at a leaf node.",
            es="El número mínimo de muestras requeridas para estar en una hoja.",
            pt="O número mínimo de amostras necessárias para estar em uma folha.",
            de="Mindestanzahl von Stichproben an einem Blattknoten.",
            zh="叶节点所需的最少样本数。",
        ),
        alias=MultilingualString(
            en="Min samples leaf",
            es="Mínimas muestras para hoja",
            pt="Mín. amostras para folha",
            de="Minimale Stichproben für Blatt",
            zh="最小叶节点样本数",
        ),
    )  # type: ignore
    max_features: search_space(
        none_type(
            union_type(enum_field(enum=["sqrt", "log2"]), float_field(gt=0.0, le=1.0))
        ),
        fixed=None,
        description=MultilingualString(
            en=(
                "The number of features to consider when looking for the best split. "
                "If it is a decimal, it is a fraction of the total number of features."
            ),
            es=(
                "El número de características a considerar al buscar la mejor "
                "división. Si es decimal, es una fracción del total de características."
            ),
            pt=(
                "O número de características a considerar ao buscar a melhor divisão. "
                "Se for decimal, é uma fração do total de características."
            ),
            de=(
                "Die Anzahl der Merkmale, die bei der Suche nach der besten Aufteilung "
                "berücksichtigt werden. Als Dezimalzahl ist es ein Anteil an der "
                "Gesamtzahl der Merkmale."
            ),
            zh=("寻找最佳分裂时考虑的特征数量。若为小数，则表示占特征总数的比例。"),
        ),
        alias=MultilingualString(
            en="Max features",
            es="Máximas características",
            pt="Máx. características",
            de="Maximale Merkmale",
            zh="最大特征数",
        ),
    )  # type: ignore
    class_weight: search_space(
        none_type(enum_field(enum=["balanced"])),
        fixed=None,
        description=MultilingualString(
            en=(
                "Weights associated with classes, used to correct for class "
                "imbalance. 'balanced' automatically adjusts weights inversely "
                "proportional to class frequencies. Use None for no weighting."
            ),
            es=(
                "Pesos asociados a las clases, usados para corregir el desbalance "
                "de clases. 'balanced' ajusta automáticamente los pesos de forma "
                "inversamente proporcional a la frecuencia de cada clase. Use None "
                "para no aplicar ponderación."
            ),
            pt=(
                "Pesos associados às classes, usados para corrigir o "
                "desbalanceamento de classes. 'balanced' ajusta automaticamente os "
                "pesos de forma inversamente proporcional à frequência de cada "
                "classe. Use None para não aplicar ponderação."
            ),
            de=(
                "Gewichte, die den Klassen zugeordnet sind, um "
                "Klassenungleichgewichte auszugleichen. 'balanced' passt die "
                "Gewichte automatisch umgekehrt proportional zur "
                "Klassenhäufigkeit an. Verwenden Sie None für keine Gewichtung."
            ),
            zh=(
                "与类别关联的权重，用于纠正类别不平衡。'balanced'会根据类别频率的"
                "反比自动调整权重。使用None表示不加权。"
            ),
        ),
        alias=MultilingualString(
            en="Class weight",
            es="Peso de clase",
            pt="Peso da classe",
            de="Klassengewicht",
            zh="类别权重",
        ),
    )  # type: ignore
    random_state: schema_field(
        none_type(int_field(ge=0)),
        placeholder=None,
        description=MultilingualString(
            en=(
                "The seed of the pseudorandom number generator. Pass an int for "
                "reproducible output, or None to not set a specific seed."
            ),
            es=(
                "La semilla del generador de números pseudoaleatorios. Pase un int "
                "para salida reproducible, o None para no fijar una semilla."
            ),
            pt=(
                "A semente do gerador de números pseudoaleatórios. Passe um int para "
                "saída reproduzível, ou None para não definir uma semente específica."
            ),
            de=(
                "Der Startwert des Pseudozufallszahlengenerators. Übergeben Sie eine "
                "ganze Zahl für reproduzierbare Ausgaben oder None für keinen "
                "bestimmten Startwert."
            ),
            zh=(
                "伪随机数生成器的种子。传入整数可获得可复现的输出，"
                "传入 None 则不设置特定种子。"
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


class DecisionTreeClassifier(
    TabularClassificationModel, SklearnLikeClassifier, _DecisionTreeClassifier
):
    """Decision tree classifier that learns axis-aligned decision rules from data.

    A decision tree recursively partitions the feature space into rectangular regions
    by choosing splits that maximise a purity criterion (Gini impurity, entropy, or
    log-loss). At prediction time the tree routes each sample to a leaf node whose
    majority class is returned as the prediction.

    The tree complexity is primarily controlled by ``max_depth``, ``min_samples_split``,
    ``min_samples_leaf``, and ``max_features``. Shallow trees are more interpretable
    but may underfit; very deep trees tend to overfit. The implementation wraps
    scikit-learn's ``DecisionTreeClassifier``, which uses the CART algorithm.

    References
    ----------
    - [1] Breiman, L., Friedman, J., Olshen, R., & Stone, C. (1984).
           "Classification and Regression Trees." Wadsworth.
    - [2] https://scikit-learn.org/stable/modules/generated/sklearn.tree.DecisionTreeClassifier.html
    """

    SCHEMA = DecisionTreeClassifierSchema
    DISPLAY_NAME: str = MultilingualString(
        en="Decision Tree",
        es="Árbol de Decisión",
        pt="Árvore de Decisão",
        de="Entscheidungsbaum",
        zh="决策树",
    )
    DESCRIPTION: str = MultilingualString(
        en="Decision tree classifier using CART algorithm.",
        es=("Clasificador de árbol de decisión usando el algoritmo CART."),
        pt="Classificador de árvore de decisão usando o algoritmo CART.",
        de="Entscheidungsbaum-Klassifikator mit dem CART-Algorithmus.",
        zh="使用 CART 算法的决策树分类器。",
    )
    COLOR: str = "#4CAF50"
    ICON: str = "AccountTree"

    def __init__(self, **kwargs) -> None:
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper.  See
            the associated schema class for available keys and their defaults.
        """
        super().__init__(**kwargs)
