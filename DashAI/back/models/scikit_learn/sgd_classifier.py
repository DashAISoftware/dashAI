from sklearn.linear_model import SGDClassifier as _SGDClassifier

from DashAI.back.core.schema_fields import (
    BaseSchema,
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

DEFAULT_INITIAL_LEARNING_RATE = 0.01


class SGDClassifierSchema(BaseSchema):
    """Schema that configures the SGD Classifier.

    SGDClassifier implements regularised linear classifiers (SVM, logistic
    regression, etc.) with Stochastic Gradient Descent training. The loss function
    determines the model type. Because not all loss functions expose
    ``predict_proba``, this wrapper always uses CalibratedClassifierCV for
    consistent probability estimates. The underlying implementation is
    ``sklearn.linear_model.SGDClassifier``.
    """

    loss: search_space(
        enum_field(
            enum=[
                "hinge",
                "log_loss",
                "modified_huber",
                "squared_hinge",
                "perceptron",
            ]
        ),
        fixed="hinge",
        description=MultilingualString(
            en=(
                "The loss function to use. “Hinge (linear SVM)” gives a linear SVM; "
                "“Log loss (logistic regression)” gives logistic regression; “Modified "
                "Huber, tolerant to outliers” is smoother; “Squared hinge” is like "
                "“Hinge (linear SVM)” but quadratically penalised; “Perceptron” is the "
                "linear loss used by the perceptron algorithm."
            ),
            es=(
                "La función de pérdida a usar. “Bisagra (SVM lineal)” da un SVM "
                "lineal; “Pérdida logarítmica (regresión logística)” da regresión "
                "logística; “Huber modificada, tolerante a valores atípicos” es más "
                "suave; “Bisagra cuadrática” es como “Bisagra (SVM lineal)” pero "
                "penalizada cuadráticamente; “Perceptrón” es la pérdida lineal usada "
                "por el algoritmo perceptrón."
            ),
            pt=(
                "A função de perda a usar. “Dobradiça (SVM linear)” dá um SVM linear; "
                "“Perda logarítmica (regressão logística)” dá regressão logística; "
                "“Huber modificada, tolerante a valores atípicos” é mais suave; "
                "“Dobradiça quadrática” é como “Dobradiça (SVM linear)” mas penalizada "
                "quadraticamente; “Perceptron” é a perda linear usada pelo algoritmo "
                "perceptron."
            ),
            de=(
                "Die zu verwendende Verlustfunktion. “Hinge-Verlust (lineare SVM)” "
                "ergibt ein lineares SVM; “Log Loss (logistische Regression)” ergibt "
                "logistische Regression; “Modifizierter Huber, robust gegen Ausreißer” "
                "ist glatter; “Quadratischer Hinge-Verlust” ist wie “Hinge-Verlust "
                "(lineare SVM)”, aber quadratisch bestraft; “Perzeptron” ist der "
                "lineare Verlust des Perceptron-Algorithmus."
            ),
            zh=(
                "使用的损失函数。“铰链损失（线性 SVM）”给出线性SVM；"
                "“对数损失（逻辑回归）”给出逻辑回归；“改进的 Huber 损失，"
                "对异常值稳健”更平滑；“平方铰链损失”类似“铰链损失（线性 SVM）”但使用二"
                "次惩罚；“感知机”是感知机算法使用的线性损失。"
            ),
        ),
        alias=MultilingualString(
            en="Loss", es="Pérdida", pt="Perda", de="Verlustfunktion", zh="损失函数"
        ),
    )  # type: ignore

    alpha: search_space(
        float_field(ge=1e-6),
        fixed=0.0001,
        low=1e-06,
        high=1.0,
        description=MultilingualString(
            en=(
                "Regularisation parameter. Higher values result in stronger "
                "regularisation."
            ),
            es=(
                "Parámetro de regularización. Valores más altos resultan en "
                "regularización más fuerte."
            ),
            pt=(
                "Parâmetro de regularização. Valores mais altos resultam em "
                "regularização mais forte."
            ),
            de=(
                "Regularisierungsparameter. Höhere Werte führen zu stärkerer "
                "Regularisierung."
            ),
            zh="正则化参数。值越大，正则化越强。",
        ),
        alias=MultilingualString(
            en="Alpha", es="Alfa", pt="Alfa", de="Alpha", zh="Alpha"
        ),
    )  # type: ignore

    max_iter: search_space(
        int_field(ge=1),
        fixed=1000,
        low=100,
        high=5000,
        description=MultilingualString(
            en="The maximum number of passes over the training data (epochs).",
            es="El número máximo de pasadas sobre los datos de entrenamiento (épocas).",
            pt="O número máximo de passagens sobre os dados de treinamento (épocas).",
            de="Die maximale Anzahl von Durchläufen über die Trainingsdaten (Epochen).",
            zh="对训练数据的最大遍历次数（轮次）。",
        ),
        alias=MultilingualString(
            en="Max iterations",
            es="Máximas iteraciones",
            pt="Iterações máximas",
            de="Maximale Iterationen",
            zh="最大迭代次数",
        ),
    )  # type: ignore

    tol: search_space(
        float_field(ge=0.0),
        fixed=0.001,
        low=1e-06,
        high=0.1,
        description=MultilingualString(
            en=(
                "The stopping criterion. Training stops when loss > best loss - "
                "“Tolerance”."
            ),
            es=(
                "El criterio de parada. El entrenamiento se detiene cuando pérdida > "
                "mejor pérdida - “Tolerancia”."
            ),
            pt=(
                "O critério de parada. O treinamento para quando perda > melhor perda "
                "- “Tolerância”."
            ),
            de=(
                "Das Abbruchkriterium. Das Training stoppt, wenn Verlust > bester "
                "Verlust - “Toleranz”."
            ),
            zh="停止准则。当损失 > 最优损失 - “容差”时训练停止。",
        ),
        alias=MultilingualString(
            en="Tolerance", es="Tolerancia", pt="Tolerância", de="Toleranz", zh="容差"
        ),
    )  # type: ignore

    learning_rate: search_space(
        enum_field(enum=["constant", "optimal", "invscaling", "adaptive"]),
        fixed="optimal",
        description=MultilingualString(
            en=(
                "The learning rate schedule. “Optimal, from a heuristic schedule” uses "
                "1/(“Alpha”*(t+t0)); “Constant” keeps the initial learning rate "
                "constant; “Decaying with each step” decreases as 1/t^power; "
                "“Adaptive, drops when progress stalls” divides the rate by 5 when "
                "training stops improving."
            ),
            es=(
                "El programa de tasa de aprendizaje. “Óptima, según una regla "
                "heurística” usa 1/(“Alfa”*(t+t0)); “Constante” mantiene constante la "
                "tasa de aprendizaje inicial; “Decreciente en cada paso” decrece como "
                "1/t^power; “Adaptativa, baja cuando el avance se estanca” divide "
                "la tasa por 5 cuando el entrenamiento deja de mejorar."
            ),
            pt=(
                "O esquema de taxa de aprendizado. “Ótima, segundo uma regra "
                "heurística” usa 1/(“Alfa”*(t+t0)); “Constante” mantém constante a "
                "taxa de aprendizado inicial; “Decrescente a cada passo” decresce como "
                "1/t^power; “Adaptativa, cai quando o progresso estagna” divide "
                "a taxa por 5 quando o treinamento para de melhorar."
            ),
            de=(
                "Der Lernraten-Zeitplan. “Optimal, nach einem heuristischen Zeitplan” "
                "verwendet 1/(“Alpha”*(t+t0)); “Konstant” hält die anfängliche "
                "Lernrate konstant; “Mit jedem Schritt abnehmend” sinkt als 1/t^power; "
                "“Adaptiv, sinkt bei stagnierendem Fortschritt” teilt die Rate "
                "durch 5, wenn das Training stagniert."
            ),
            zh=(
                "学习率调度方案。“最优（依启发式调度）”使用1/(“Alpha”*(t+t0))；"
                "“恒定”保持初始学习率不变；“随步数衰减”按1/t^power递减；“自适应，"
                "进展停滞时下降”在训练停滞时将学习率除以 5。"
            ),
        ),
        alias=MultilingualString(
            en="Learning rate",
            es="Tasa de aprendizaje",
            pt="Taxa de aprendizado",
            de="Lernrate",
            zh="学习率",
        ),
    )  # type: ignore

    eta0: search_space(
        float_field(gt=0.0),
        fixed=DEFAULT_INITIAL_LEARNING_RATE,
        low=0.0001,
        high=1.0,
        description=MultilingualString(
            en=(
                "Size of the first steps of the training. The constant, decaying "
                "and adaptive learning rates start from it; the optimal one does "
                "not use it."
            ),
            es=(
                "Tamaño de los primeros pasos del entrenamiento. Las tasas de "
                "aprendizaje constante, decreciente y adaptativa parten de él; la "
                "óptima no lo usa."
            ),
            pt=(
                "Tamanho dos primeiros passos do treinamento. As taxas de "
                "aprendizado constante, decrescente e adaptativa partem dele; a "
                "ótima não o usa."
            ),
            de=(
                "Größe der ersten Trainingsschritte. Die konstante, die abnehmende "
                "und die adaptive Lernrate beginnen mit ihr; die optimale verwendet "
                "sie nicht."
            ),
            zh="训练最初几步的步长。恒定、衰减和自适应学习率从该值开始；最优学习率不使用它。",
        ),
        alias=MultilingualString(
            en="Initial learning rate",
            es="Tasa de aprendizaje inicial",
            pt="Taxa de aprendizado inicial",
            de="Anfängliche Lernrate",
            zh="初始学习率",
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


class SGDClassifier(TabularClassificationModel, SklearnLikeClassifier, _SGDClassifier):
    """SGD classifier with probability calibration for consistent predict_proba output.

    SGDClassifier supports multiple loss functions that correspond to different
    linear models (SVM with 'hinge', logistic regression with 'log_loss', etc.).
    Stochastic Gradient Descent allows efficient training on large datasets. Because
    not all loss functions expose ``predict_proba`` natively, this wrapper
    consistently calibrates the model with ``CalibratedClassifierCV``.

    Key hyperparameters include ``loss``, ``alpha``, ``max_iter``, ``tol``,
    ``learning_rate``, and ``eta0``. The implementation wraps scikit-learn's
    ``SGDClassifier``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.SGDClassifier.html
    """

    SCHEMA = SGDClassifierSchema
    DISPLAY_NAME: str = MultilingualString(
        en="SGD Classifier",
        es="Clasificador SGD",
        pt="Classificador SGD",
        de="SGD-Klassifikator",
        zh="随机梯度下降分类器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Linear classifier trained with stochastic gradient descent.",
        es="Clasificador lineal entrenado con descenso de gradiente estocástico.",
        pt="Classificador linear treinado com descida de gradiente estocástico.",
        de="Linearer Klassifikator, trainiert mit stochastischem Gradientenabstieg.",
        zh="使用随机梯度下降训练的线性分类器。",
    )
    COLOR: str = "#78909C"
    ICON: str = "TrendingDown"

    def __init__(self, **kwargs) -> None:
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper. A
            run saved before ``eta0`` was a parameter takes its default value,
            since scikit-learn's own default of 0 only trains with the
            ``optimal`` learning rate.
        """
        kwargs.setdefault("eta0", DEFAULT_INITIAL_LEARNING_RATE)
        super().__init__(**kwargs)
        self._calibrated = None

    def __sklearn_is_fitted__(self) -> bool:
        return self._calibrated is not None

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        """Train using CalibratedClassifierCV to guarantee predict_proba availability.

        Parameters
        ----------
        x_train : DashAIDataset
            The input features for training.
        y_train : DashAIDataset
            The target labels for training.
        x_validation : DashAIDataset, optional
            Unused (sklearn models ignore validation split).
        y_validation : DashAIDataset, optional
            Unused.

        Returns
        -------
        self
        """
        from sklearn.calibration import CalibratedClassifierCV
        from sklearn.linear_model import SGDClassifier as _SGDClassifierRaw

        x_processed = self.prepare_dataset(x_train, is_fit=True).to_pandas()
        y_processed = self.prepare_output(y_train, is_fit=True).to_pandas()
        y_arr = y_processed.values.ravel()

        params = {
            k: getattr(self, k)
            for k in [
                "loss",
                "alpha",
                "max_iter",
                "tol",
                "learning_rate",
                "eta0",
                "random_state",
                "class_weight",
            ]
            if hasattr(self, k)
        }
        base = _SGDClassifierRaw(**params)
        self._calibrated = CalibratedClassifierCV(base, method="sigmoid", cv=3)
        self._calibrated.fit(x_processed, y_arr)
        return self

    def predict(self, x_pred) -> "ndarray":  # noqa: F821
        """Return class-probability matrix using the calibrated model.

        Parameters
        ----------
        x_pred : DashAIDataset
            Input data.

        Returns
        -------
        np.ndarray
            Class probability matrix.
        """
        return self.predict_prepared(
            self.prepare_dataset(x_pred, is_fit=False).to_pandas()
        )

    def predict_proba_prepared(self, features) -> "ndarray":  # noqa: F821
        """Return class probabilities for an already prepared feature matrix.

        Parameters
        ----------
        features : pandas.DataFrame or numpy.ndarray
            Feature matrix as produced by ``prepare_dataset``.

        Returns
        -------
        np.ndarray
            Class probability matrix.

        Raises
        ------
        NotFittedError
            If the calibrated classifier has not been trained yet.
        """
        from sklearn.exceptions import NotFittedError

        if self._calibrated is None:
            raise NotFittedError(
                f"This {self.__class__.__name__} instance is not fitted yet. "
                "Call 'train' with appropriate arguments before using this estimator."
            )
        return self._calibrated.predict_proba(features)
