from sklearn.ensemble import ExtraTreesClassifier as _ExtraTreesClassifier

from DashAI.back.core.schema_fields import (
    BaseSchema,
    bool_field,
    enum_field,
    int_field,
    none_type,
    schema_field,
    search_space,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.scikit_learn.sklearn_like_classifier import (
    SklearnLikeClassifier,
)
from DashAI.back.models.tabular_classification_model import TabularClassificationModel


class ExtraTreesClassifierSchema(BaseSchema):
    """Schema that configures the Extra-Trees Classifier.

    Extra-Trees (Extremely Randomised Trees) builds an ensemble of decision trees
    with fully random feature thresholds, which further reduces variance at the
    cost of a slightly higher bias compared to Random Forests. The underlying
    implementation is ``sklearn.ensemble.ExtraTreesClassifier``.
    """

    n_estimators: search_space(
        int_field(ge=1),
        fixed=100,
        low=50,
        high=500,
        description=MultilingualString(
            en="The number of trees in the forest.",
            es="El número de árboles en el bosque.",
            pt="O número de árvores na floresta.",
            de="Die Anzahl der Bäume im Wald.",
            zh="森林中的树木数量。",
        ),
        alias=MultilingualString(
            en="Number of estimators",
            es="Número de estimadores",
            pt="Número de estimadores",
            de="Anzahl der Schätzer",
            zh="估计器数量",
        ),
    )  # type: ignore

    max_depth: search_space(
        none_type(int_field(ge=1)),
        fixed=None,
        low=1,
        high=32,
        description=MultilingualString(
            en=(
                "The maximum depth of the tree. When not specified, nodes are expanded "
                "until all leaves are pure or contain fewer samples than “Min samples "
                "split”."
            ),
            es=(
                "La profundidad máxima del árbol. Si no se indica, los nodos se "
                "expanden hasta que todas las hojas sean puras o contengan menos "
                "muestras que “Mínimas muestras de división”."
            ),
            pt=(
                "A profundidade máxima da árvore. Se não for indicado, os nós são "
                "expandidos até que todas as folhas sejam puras ou contenham menos "
                "amostras que “Mínimas amostras de divisão”."
            ),
            de=(
                "Die maximale Tiefe des Baums. Wenn nicht angegeben, werden Knoten "
                "erweitert, bis alle Blätter rein sind oder weniger Stichproben als "
                "“Minimale Aufteilungsstichproben” enthalten."
            ),
            zh=(
                "树的最大深度。未指定时，节点持续扩展，"
                "直到所有叶节点纯净或样本数少于“最小分裂样本数”。"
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
        high=10,
        description=MultilingualString(
            en="The minimum number of samples required to split an internal node.",
            es="El número mínimo de muestras requeridas para dividir un nodo interno.",
            pt="O número mínimo de amostras necessárias para dividir um nó interno.",
            de="Mindestanzahl von Stichproben zum Aufteilen eines internen Knotens.",
            zh="拆分内部节点所需的最少样本数。",
        ),
        alias=MultilingualString(
            en="Min samples split",
            es="Mínimas muestras de división",
            pt="Mínimas amostras de divisão",
            de="Minimale Aufteilungsstichproben",
            zh="最小分裂样本数",
        ),
    )  # type: ignore

    min_samples_leaf: search_space(
        int_field(ge=1),
        fixed=1,
        low=1,
        high=10,
        description=MultilingualString(
            en="The minimum number of samples required to be at a leaf node.",
            es="El número mínimo de muestras requeridas para estar en una hoja.",
            pt="O número mínimo de amostras necessárias para estar em um nó folha.",
            de="Mindestanzahl von Stichproben an einem Blattknoten.",
            zh="叶节点所需的最少样本数。",
        ),
        alias=MultilingualString(
            en="Min samples leaf",
            es="Mínimas muestras para hoja",
            pt="Mínimas amostras para folha",
            de="Minimale Stichproben für Blatt",
            zh="最小叶节点样本数",
        ),
    )  # type: ignore

    bootstrap: search_space(
        bool_field(),
        fixed=False,
        description=MultilingualString(
            en=(
                "Whether bootstrap samples are used when building trees. When "
                "disabled, the whole dataset is used for each tree."
            ),
            es=(
                "Si se usan muestras bootstrap al construir los árboles. Cuando está "
                "desactivado, se usa todo el conjunto de datos para cada árbol."
            ),
            pt=(
                "Se amostras bootstrap são usadas ao construir as árvores. Quando "
                "desativado, o conjunto de dados completo é usado para cada árvore."
            ),
            de=(
                "Ob Bootstrap-Stichproben beim Aufbau von Bäumen verwendet werden. "
                "Wenn deaktiviert, wird der gesamte Datensatz für jeden Baum verwendet."
            ),
            zh="构建树时是否使用自举采样。禁用时，每棵树使用全部数据集。",
        ),
        alias=MultilingualString(
            en="Bootstrap",
            es="Bootstrap",
            pt="Bootstrap",
            de="Bootstrap",
            zh="自举采样",
        ),
    )  # type: ignore

    random_state: schema_field(
        none_type(int_field(ge=0)),
        placeholder=None,
        description=MultilingualString(
            en=(
                "The seed of the pseudorandom number generator. Enter a whole number "
                "for reproducible output; when not specified, no fixed seed is set."
            ),
            es=(
                "La semilla del generador de números pseudoaleatorios. Indique un "
                "número entero para obtener resultados reproducibles; si no se indica, "
                "no se fija ninguna semilla."
            ),
            pt=(
                "A semente do gerador de números pseudoaleatórios. Indique um número "
                "inteiro para obter resultados reproduzíveis; se não for indicado, "
                "nenhuma semente fixa é definida."
            ),
            de=(
                "Der Startwert des Pseudozufallszahlengenerators. Geben Sie eine ganze "
                "Zahl für reproduzierbare Ausgaben an; wenn nicht angegeben, wird kein "
                "fester Startwert gesetzt."
            ),
            zh=(
                "伪随机数生成器的种子。输入整数以获得可复现的输出；"
                "未指定时不设置固定种子。"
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
    class_weight: search_space(
        none_type(enum_field(enum=["balanced", "balanced_subsample"])),
        fixed=None,
        description=MultilingualString(
            en=(
                "Weights associated with classes, used to correct for class imbalance. "
                "“Weighted by inverse class frequency” adjusts weights inversely "
                "proportional to class frequencies in the whole dataset; “Reweighted "
                "for every tree's sample” does the same but per bootstrap sample of "
                "each tree. When not specified, no weighting is applied."
            ),
            es=(
                "Pesos asociados a las clases, usados para corregir el desbalance de "
                "clases. “Ponderado por la frecuencia inversa de clase” ajusta los "
                "pesos de forma inversamente proporcional a la frecuencia de cada "
                "clase en todo el conjunto de datos; “Reponderado para la muestra de "
                "cada árbol” hace lo mismo pero por cada muestra bootstrap de cada "
                "árbol. Si no se indica, no se aplica ponderación."
            ),
            pt=(
                "Pesos associados às classes, usados para corrigir o desbalanceamento "
                "de classes. “Ponderado pela frequência inversa da classe” ajusta os "
                "pesos de forma inversamente proporcional à frequência de cada classe "
                "em todo o conjunto de dados; “Reponderado para a amostra de cada "
                "árvore” faz o mesmo, mas por amostra bootstrap de cada árvore. Se não "
                "for indicado, não se aplica ponderação."
            ),
            de=(
                "Gewichte, die den Klassen zugeordnet sind, um Klassenungleichgewichte "
                "auszugleichen. “Gewichtet nach inverser Klassenhäufigkeit” passt die "
                "Gewichte umgekehrt proportional zur Klassenhäufigkeit im gesamten "
                "Datensatz an; “Für die Stichprobe jedes Baums neu gewichtet” tut "
                "dasselbe, jedoch pro Bootstrap-Stichprobe jedes Baums. Wenn nicht "
                "angegeben, wird keine Gewichtung angewendet."
            ),
            zh=(
                "与类别关联的权重，用于纠正类别不平衡。"
                "“按类别频率的倒数加权”根据整个数据集中类别频率的反比调整权重；"
                "“为每棵树的样本重新加权”则对每棵树的自助采样样本执行相同操作。"
                "未指定时不加权。"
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


class ExtraTreesClassifier(
    TabularClassificationModel, SklearnLikeClassifier, _ExtraTreesClassifier
):
    """Extra-Trees classifier using fully randomised decision tree splits.

    Extremely Randomised Trees differ from Random Forests in how splits are chosen:
    instead of searching for the best threshold per feature, Extra-Trees picks
    thresholds at random. This introduces additional randomness that, combined with
    bootstrap aggregation, further reduces variance. Extra-Trees are typically faster
    to train than Random Forests.

    Key hyperparameters include ``n_estimators``, ``max_depth``,
    ``min_samples_split``, ``min_samples_leaf``, and ``bootstrap``. The
    implementation wraps scikit-learn's ``ExtraTreesClassifier``.

    References
    ----------
    - [1] Geurts, P., Ernst, D. & Wehenkel, L. (2006). "Extremely randomized trees."
           Machine Learning, 63(1), 3-42. https://doi.org/10.1007/s10994-006-6226-1
    - [2] https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.ExtraTreesClassifier.html
    """

    SCHEMA = ExtraTreesClassifierSchema
    DISPLAY_NAME: str = MultilingualString(
        en="Extra-Trees Classifier",
        es="Clasificador Extra-Trees",
        pt="Classificador de Árvores Extras",
        de="Extra-Trees-Klassifikator",
        zh="极端随机树分类器",
    )
    DESCRIPTION: str = MultilingualString(
        en=(
            "Ensemble of fully randomised decision trees for fast, "
            "low-variance classification."
        ),
        es=(
            "Conjunto de árboles de decisión completamente aleatorizados "
            "para clasificación rápida."
        ),
        pt=(
            "Conjunto de árvores de decisão completamente aleatorizadas "
            "para classificação rápida e de baixa variância."
        ),
        de=(
            "Ensemble vollständig zufälliger Entscheidungsbäume für schnelle "
            "Klassifikation mit geringer Varianz."
        ),
        zh="完全随机决策树集成，用于快速低方差分类。",
    )
    COLOR: str = "#66BB6A"
    ICON: str = "Park"

    def __init__(self, **kwargs) -> None:
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper.
        """
        super().__init__(**kwargs)
