from sklearn.svm import LinearSVC as _LinearSVC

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


class LinearSVCClassifierSchema(BaseSchema):
    """Schema that configures the Linear SVC Classifier.

    LinearSVC implements a linear Support Vector Classification trained with a
    linear kernel. It is faster than kernel SVC for large datasets. Because
    LinearSVC does not natively expose class probabilities, it is calibrated with
    Platt scaling (CalibratedClassifierCV). The underlying implementation is
    ``sklearn.svm.LinearSVC``.
    """

    C: search_space(  # noqa: N815
        float_field(ge=1e-4),
        fixed=1.0,
        low=0.01,
        high=100.0,
        description=MultilingualString(
            en=(
                "Regularisation parameter. The strength of the regularisation is "
                "inversely proportional to “Regularization (C)”. Must be "
                "strictly positive."
            ),
            es=(
                "Parámetro de regularización. La fuerza de la regularización es "
                "inversamente proporcional a “Regularización (C)”. Debe ser "
                "estrictamente positivo."
            ),
            pt=(
                "Parâmetro de regularização. A força da regularização é inversamente "
                "proporcional a “Regularização (C)”. Deve ser estritamente positivo."
            ),
            de=(
                "Regularisierungsparameter. Die Stärke der Regularisierung ist "
                "umgekehrt proportional zu “Regularisierung (C)”. Muss "
                "strikt positiv sein."
            ),
            zh="正则化参数。正则化强度与“正则化 (C)”成反比，必须严格为正。",
        ),
        alias=MultilingualString(
            en="Regularization (C)",
            es="Regularización (C)",
            pt="Regularização (C)",
            de="Regularisierung (C)",
            zh="正则化 (C)",
        ),
    )  # type: ignore

    loss: search_space(
        enum_field(enum=["squared_hinge", "hinge"]),
        fixed="squared_hinge",
        description=MultilingualString(
            en=(
                "Specifies the loss function. “Squared hinge” is the default; “Hinge” "
                "is the standard SVM loss."
            ),
            es=(
                "Especifica la función de pérdida. “Bisagra cuadrática” es la "
                "predeterminada; “Bisagra” es la pérdida estándar de SVM."
            ),
            pt=(
                "Especifica a função de perda. “Dobradiça quadrática” é o padrão; "
                "“Dobradiça” é a perda padrão do SVM."
            ),
            de=(
                "Gibt die Verlustfunktion an. “Quadratischer Hinge-Verlust” ist der "
                "Standard; “Hinge-Verlust” ist der Standard-SVM-Verlust."
            ),
            zh="指定损失函数。“平方铰链损失”为默认值；“铰链损失”为标准SVM损失。",
        ),
        alias=MultilingualString(
            en="Loss", es="Pérdida", pt="Perda", de="Verlust", zh="损失函数"
        ),
    )  # type: ignore

    max_iter: search_space(
        int_field(ge=100),
        fixed=1000,
        low=100,
        high=10000,
        description=MultilingualString(
            en="The maximum number of iterations to be run.",
            es="El número máximo de iteraciones a ejecutar.",
            pt="O número máximo de iterações a executar.",
            de="Die maximale Anzahl der auszuführenden Iterationen.",
            zh="最大迭代次数。",
        ),
        alias=MultilingualString(
            en="Max iterations",
            es="Máximas iteraciones",
            pt="Máximas iterações",
            de="Maximale Iterationen",
            zh="最大迭代次数",
        ),
    )  # type: ignore

    tol: search_space(
        float_field(gt=0.0),
        fixed=0.0001,
        low=1e-06,
        high=0.1,
        description=MultilingualString(
            en="Tolerance for stopping criteria.",
            es="Tolerancia para el criterio de parada.",
            pt="Tolerância para o critério de parada.",
            de="Toleranz für das Abbruchkriterium.",
            zh="停止准则的容差。",
        ),
        alias=MultilingualString(
            en="Tolerance", es="Tolerancia", pt="Tolerância", de="Toleranz", zh="容差"
        ),
    )  # type: ignore

    fit_intercept: search_space(
        bool_field(),
        fixed=True,
        description=MultilingualString(
            en=(
                "Whether to calculate the intercept for this model. When disabled, the "
                "data is expected to be already centred."
            ),
            es=(
                "Si se calcula el intercepto para este modelo. Cuando está "
                "desactivado, se espera que los datos ya estén centrados."
            ),
            pt=(
                "Se o intercepto deve ser calculado para este modelo. Quando "
                "desativado, espera-se que os dados já estejam centrados."
            ),
            de=(
                "Ob der Achsenabschnitt für dieses Modell berechnet werden soll. Wenn "
                "deaktiviert, wird erwartet, dass die Daten bereits zentriert sind."
            ),
            zh="是否为该模型计算截距。禁用时，数据应已中心化。",
        ),
        alias=MultilingualString(
            en="Fit intercept",
            es="Ajustar intercepto",
            pt="Ajustar intercepto",
            de="Achsenabschnitt anpassen",
            zh="拟合截距",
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


class LinearSVCClassifier(
    TabularClassificationModel, SklearnLikeClassifier, _LinearSVC
):
    """Linear SVC classifier with Platt-scaling calibration for class probabilities.

    LinearSVC uses a linear kernel and is trained with coordinate descent, making
    it considerably faster than kernel SVC on large datasets. Because LinearSVC
    does not expose ``predict_proba`` natively, this wrapper fits a
    ``CalibratedClassifierCV`` with sigmoid calibration so that probability
    estimates are available to the DashAI evaluation pipeline.

    Key hyperparameters include ``C`` (regularisation), ``loss``, ``max_iter``,
    and ``fit_intercept``. The implementation wraps scikit-learn's ``LinearSVC``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.svm.LinearSVC.html
    - [2] https://scikit-learn.org/stable/modules/calibration.html
    """

    SCHEMA = LinearSVCClassifierSchema
    DISPLAY_NAME: str = MultilingualString(
        en="Linear SVC",
        es="SVC Lineal",
        pt="Classificador SVC Linear",
        de="Linearer SVC",
        zh="线性支持向量分类器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Fast linear support vector classifier with probability calibration.",
        es=(
            "Clasificador de vectores de soporte lineal rápido con "
            "calibración de probabilidades."
        ),
        pt=(
            "Classificador de vetores de suporte linear rápido com "
            "calibração de probabilidades."
        ),
        de=(
            "Schneller linearer Stützvektorklassifikator mit "
            "Wahrscheinlichkeitskalibrierung."
        ),
        zh="带概率校准的快速线性支持向量分类器。",
    )
    COLOR: str = "#FF7043"
    ICON: str = "LinearScale"

    def __init__(self, **kwargs) -> None:
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper.
        """
        super().__init__(**kwargs)
        self._calibrated = None

    def __sklearn_is_fitted__(self) -> bool:
        return self._calibrated is not None

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        """Train using CalibratedClassifierCV to expose predict_proba.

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
        from sklearn.svm import LinearSVC as _LinearSVCRaw

        x_processed = self.prepare_dataset(x_train, is_fit=True).to_pandas()
        y_processed = self.prepare_output(y_train, is_fit=True).to_pandas()
        y_arr = y_processed.values.ravel()

        params = {
            k: getattr(self, k)
            for k in [
                "C",
                "loss",
                "max_iter",
                "tol",
                "fit_intercept",
                "random_state",
                "class_weight",
            ]
            if hasattr(self, k)
        }
        base = _LinearSVCRaw(**params)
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
