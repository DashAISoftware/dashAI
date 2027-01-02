from sklearn.svm import SVC as _SVC

from DashAI.back.core.schema_fields import (
    BaseSchema,
    bool_field,
    enum_field,
    float_field,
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


class SVCSchema(BaseSchema):
    """Schema that configures the Support Vector Classifier (SVC).

    Support Vector Classification finds the optimal hyperplane that maximises the
    margin between classes in a kernel-transformed feature space. It is used for
    binary and multiclass tabular classification. The underlying implementation is
    ``sklearn.svm.SVC``.
    """

    C: search_space(
        float_field(gt=0.0),
        fixed=1.0,
        low=1.0,
        high=10.0,
        description=MultilingualString(
            en=(
                "Regularization parameter. The strength of the regularization is "
                "inversely proportional to “Regularization (C)”."
            ),
            es=(
                "Parámetro de regularización. La fuerza de la regularización es "
                "inversamente proporcional a “Regularización (C)”."
            ),
            pt=(
                "Parâmetro de regularização. A força da regularização é inversamente "
                "proporcional a “Regularização (C)”."
            ),
            de=(
                "Regularisierungsparameter. Die Stärke der Regularisierung ist "
                "umgekehrt proportional zu “Regularisierung (C)”."
            ),
            zh="正则化参数，正则化强度与“正则化 (C)”成反比。",
        ),
        alias=MultilingualString(
            en="Regularization (C)",
            es="Regularización (C)",
            pt="Regularização (C)",
            de="Regularisierung (C)",
            zh="正则化 (C)",
        ),
    )  # type: ignore
    coef0: search_space(
        float_field(),
        fixed=0.0,
        low=0.0,
        high=10.0,
        description=MultilingualString(
            en=(
                "Independent term in the kernel function. It is only significant for "
                "the “Polynomial” and “Sigmoid” kernels."
            ),
            es=(
                "Término independiente en la función del kernel. Solo es significativo "
                "para los kernels “Polinomial” y “Sigmoide”."
            ),
            pt=(
                "Termo independente na função kernel. É significativo apenas para os "
                "kernels “Polinomial” e “Sigmoide”."
            ),
            de=(
                "Unabhängiger Term in der Kernelfunktion. Er ist nur für die Kernel "
                "“Polynomial” und “Sigmoid” relevant."
            ),
            zh="核函数中的独立项，仅对“多项式”和“S 形函数”核有意义。",
        ),
        alias=MultilingualString(
            en="Independent term (coef0)",
            es="Término independiente (coef0)",
            pt="Termo independente (coef0)",
            de="Unabhängiger Term (coef0)",
            zh="独立项 (coef0)",
        ),
    )  # type: ignore
    degree: search_space(
        int_field(ge=0),
        fixed=3,
        step=1,
        low=1,
        high=10,
        description=MultilingualString(
            en=(
                "Degree of the kernel function. Only significant for the “Polynomial” "
                "kernel."
            ),
            es=(
                "Grado de la función del kernel. Solo es significativo para el kernel "
                "“Polinomial”."
            ),
            pt="Grau da função kernel. Só é significativo para o kernel “Polinomial”.",
            de="Grad der Kernelfunktion. Nur für den Kernel “Polynomial” relevant.",
            zh="核函数的次数，仅对“多项式”核有意义。",
        ),
        alias=MultilingualString(
            en="Degree", es="Grado", pt="Grau", de="Grad", zh="次数"
        ),
    )  # type: ignore
    gamma: search_space(
        enum_field(enum=["scale", "auto"]),
        fixed="scale",
        description=MultilingualString(
            en=(
                "Coefficient for the “Radial basis function”, “Polynomial” and "
                "“Sigmoid” kernels."
            ),
            es=(
                "Coeficiente para los kernels “Función de base radial”, “Polinomial” y "
                "“Sigmoide”."
            ),
            pt=(
                "Coeficiente para os kernels “Função de base radial”, “Polinomial” e "
                "“Sigmoide”."
            ),
            de=(
                "Koeffizient für die Kernel “Radiale Basisfunktion”, “Polynomial” und "
                "“Sigmoid”."
            ),
            zh="“径向基函数”、“多项式”和“S 形函数”核的系数。",
        ),
        alias=MultilingualString(
            en="Gamma", es="Gamma", pt="Gama", de="Gamma", zh="Gamma"
        ),
    )  # type: ignore
    kernel: search_space(
        enum_field(enum=["linear", "poly", "rbf", "sigmoid"]),
        fixed="rbf",
        description=MultilingualString(
            en="The kernel used in the model.",
            es="El kernel utilizado en el modelo.",
            pt="O kernel utilizado no modelo.",
            de="Der im Modell verwendete Kernel.",
            zh="模型中使用的核函数。",
        ),
        alias=MultilingualString(
            en="Kernel", es="Kernel", pt="Kernel", de="Kernel", zh="核函数"
        ),
    )  # type: ignore
    max_iter: search_space(
        int_field(ge=-1),
        fixed=-1,
        low=-1,
        high=10,
        description=MultilingualString(
            en=(
                "Determines the iteration limit for the solver. It must be a positive "
                "integer or -1 to indicate no limit."
            ),
            es=(
                "Determina el límite de iteraciones para el solucionador. Debe ser un "
                "entero positivo o -1 para indicar sin límite."
            ),
            pt=(
                "Determina o limite de iterações para o solucionador. Deve ser um "
                "inteiro positivo ou -1 para indicar sem limite."
            ),
            de=(
                "Bestimmt das Iterationslimit für den Löser. Muss eine positive ganze "
                "Zahl oder -1 für kein Limit sein."
            ),
            zh="确定求解器的最大迭代次数，正整数或-1表示无限制。",
        ),
        alias=MultilingualString(
            en="Max iterations",
            es="Máximo de iteraciones",
            pt="Máximo de iterações",
            de="Maximale Iterationen",
            zh="最大迭代次数",
        ),
    )  # type: ignore
    shrinking: search_space(
        bool_field(),
        fixed=True,
        description=MultilingualString(
            en="Determines whether a shrinking heuristic is used.",
            es="Determina si se utiliza una heurística de reducción.",
            pt="Determina se uma heurística de redução é utilizada.",
            de="Bestimmt, ob eine Schrumpfungsheuristik verwendet wird.",
            zh="决定是否使用收缩启发式方法。",
        ),
        alias=MultilingualString(
            en="Shrinking heuristic",
            es="Heurística de reducción",
            pt="Heurística de redução",
            de="Schrumpfungsheuristik",
            zh="收缩启发式",
        ),
    )  # type: ignore
    tol: search_space(
        float_field(gt=0.0),
        fixed=1e-3,
        low=1e-3,
        high=10.0,
        description=MultilingualString(
            en="Determines the tolerance for the stop criterion.",
            es="Determina la tolerancia para el criterio de detención.",
            pt="Determina a tolerância para o critério de parada.",
            de="Bestimmt die Toleranz für das Stoppkriterium.",
            zh="确定停止准则的容差。",
        ),
        alias=MultilingualString(
            en="Tolerance", es="Tolerancia", pt="Tolerância", de="Toleranz", zh="容差"
        ),
    )  # type: ignore
    class_weight: search_space(
        none_type(enum_field(enum=["balanced"])),
        fixed=None,
        description=MultilingualString(
            en=(
                "Weights associated with classes, used to correct for class imbalance. "
                "“Weighted by inverse class frequency” automatically adjusts weights "
                "inversely proportional to class frequencies. When not specified, no "
                "weighting is applied."
            ),
            es=(
                "Pesos asociados a las clases, usados para corregir el desbalance de "
                "clases. “Ponderado por la frecuencia inversa de clase” ajusta "
                "automáticamente los pesos de forma inversamente proporcional a la "
                "frecuencia de cada clase. Si no se indica, no se aplica ponderación."
            ),
            pt=(
                "Pesos associados às classes, usados para corrigir o desbalanceamento "
                "de classes. “Ponderado pela frequência inversa da classe” ajusta "
                "automaticamente os pesos de forma inversamente proporcional à "
                "frequência de cada classe. Se não for indicado, não se aplica "
                "ponderação."
            ),
            de=(
                "Gewichte, die den Klassen zugeordnet sind, um Klassenungleichgewichte "
                "auszugleichen. “Gewichtet nach inverser Klassenhäufigkeit” passt die "
                "Gewichte automatisch umgekehrt proportional zur Klassenhäufigkeit an. "
                "Wenn nicht angegeben, wird keine Gewichtung angewendet."
            ),
            zh=(
                "与类别关联的权重，用于纠正类别不平衡。"
                "“按类别频率的倒数加权”会根据类别频率的反比自动调整权重。"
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


class SVC(TabularClassificationModel, SklearnLikeClassifier, _SVC):
    """Support vector machine classifier that maximises the margin between classes.

    SVC constructs a maximum-margin hyperplane in a (possibly kernel-transformed)
    feature space. Training data points that lie on or inside the margin are called
    support vectors; they fully define the decision boundary. Nonlinearly separable
    problems are addressed by mapping the input space into a higher dimensional space
    via kernel functions (linear, polynomial, RBF, or sigmoid).

    Regularisation is controlled by ``C``: smaller values allow more misclassified
    training points in exchange for a wider margin, while larger values enforce a
    harder margin. The ``kernel``, ``gamma``, ``degree``, and ``coef0`` parameters
    configure the kernel function. The implementation wraps scikit-learn's ``SVC``.

    References
    ----------
    - [1] Cortes, C. & Vapnik, V. (1995). "Support-vector networks."
           Machine Learning, 20(3), 273-297. https://doi.org/10.1007/BF00994018
    - [2] https://scikit-learn.org/stable/modules/generated/sklearn.svm.SVC.html
    """

    SCHEMA = SVCSchema
    DISPLAY_NAME: str = MultilingualString(
        en="Support Vector Machine (SVM)",
        es="Máquina de Vectores de Soporte (SVM)",
        pt="Máquina de Vetores de Suporte (SVM)",
        zh="支持向量机（SVM）",
        de="Stützvektormaschine (SVM)",
    )
    DESCRIPTION: str = MultilingualString(
        en="Finds the optimal hyperplane that maximises the margin between classes.",
        es="Encuentra el hiperplano óptimo que maximiza el margen entre clases.",
        pt="Encontra o hiperplano ótimo que maximiza a margem entre classes.",
        zh="寻找最优超平面以最大化类间间隔的分类算法。",
        de="Findet die optimale Hyperebene, die den Margin zwischen Klassen maximiert.",
    )
    COLOR: str = "#FF80AB"
    ICON: str = "Timeline"

    def __init__(self, **kwargs):
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper.  See
            the associated schema class for available keys and their defaults.
        """
        kwargs["probability"] = True
        super().__init__(**kwargs)
