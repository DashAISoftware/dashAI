from sklearn.linear_model import LinearRegression as _LinearRegression

from DashAI.back.core.schema_fields import (
    BaseSchema,
    bool_field,
    int_field,
    none_type,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.regression_model import RegressionModel
from DashAI.back.models.scikit_learn.sklearn_like_regressor import SklearnLikeRegressor


class LinearRegressionSchema(BaseSchema):
    """Schema that configures the Ordinary Least-Squares Linear Regression model.

    Linear Regression fits a linear model by minimising the residual sum of squares
    between observed targets and predicted values. It is used for tabular regression
    tasks. The underlying implementation is
    ``sklearn.linear_model.LinearRegression``.
    """

    fit_intercept: schema_field(
        bool_field(),
        placeholder=True,
        description=MultilingualString(
            en=(
                "Whether to calculate the intercept for this model. When disabled, no "
                "intercept will be used in calculations (e.g., data is expected to be "
                "centered)."
            ),
            es=(
                "Si se debe calcular el intercepto para este modelo. Cuando está "
                "desactivado, no se usará intercepto en los cálculos (ej., se espera "
                "que los datos estén centrados)."
            ),
            pt=(
                "Se deve calcular o intercepto para este modelo. Quando desativado, "
                "nenhum intercepto será usado nos cálculos (ex., espera-se que os "
                "dados estejam centrados)."
            ),
            de=(
                "Ob der Achsenabschnitt für dieses Modell berechnet werden soll. Wenn "
                "deaktiviert, wird kein Achsenabschnitt in den Berechnungen verwendet "
                "(z.B. wird erwartet, dass die Daten zentriert sind)."
            ),
            zh=(
                "是否为该模型计算截距。禁用时，计算中不使用截距（例如，"
                "数据应已中心化）。"
            ),
        ),
        alias=MultilingualString(
            en="Fit intercept",
            es="Ajustar intercepto",
            pt="Ajustar intercepto",
            de="Achsenabschnitt anpassen",
            zh="拟合截距",
        ),
    )  # type: ignore

    copy_X: schema_field(  # noqa: N815
        bool_field(),
        placeholder=True,
        description=MultilingualString(
            en="When enabled, X will be copied; otherwise, it may be overwritten.",
            es="Cuando está activado, X será copiado; si no, puede ser sobrescrito.",
            pt="Quando ativado, X será copiado; caso contrário, pode ser sobrescrito.",
            de=(
                "Wenn aktiviert, wird X kopiert; andernfalls kann es überschrieben "
                "werden."
            ),
            zh="启用时复制 X；否则可能被覆盖。",
        ),
        alias=MultilingualString(
            en="Copy X", es="Copiar X", pt="Copiar X", de="X kopieren", zh="复制 X"
        ),
    )  # type: ignore

    n_jobs: schema_field(
        none_type(int_field(ge=1)),
        placeholder=None,
        description=MultilingualString(
            en=(
                "The number of jobs to use for the computation. When not specified, 1 "
                "job is used."
            ),
            es=(
                "El número de trabajos a usar para el cálculo. Si no se indica, se usa "
                "1 trabajo."
            ),
            pt=(
                "O número de jobs a usar para o cálculo. Se não for indicado, é usado "
                "1 job."
            ),
            de=(
                "Die Anzahl der Jobs für die Berechnung. Wenn nicht angegeben, wird 1 "
                "Job verwendet."
            ),
            zh="用于计算的并行作业数。未指定时使用 1 个作业。",
        ),
        alias=MultilingualString(
            en="Number of parallel jobs",
            es="Número de trabajos en paralelo",
            pt="Número de tarefas em paralelo",
            de="Anzahl der parallelen Jobs",
            zh="并行作业数",
        ),
    )  # type: ignore

    positive: schema_field(
        bool_field(),
        placeholder=False,
        description=MultilingualString(
            en="When enabled, forces the coefficients to be positive.",
            es="Cuando está activado, fuerza los coeficientes a ser positivos.",
            pt="Quando ativado, força os coeficientes a serem positivos.",
            de="Wenn aktiviert, werden die Koeffizienten auf positive Werte gezwungen.",
            zh="启用时，强制系数为非负值。",
        ),
        alias=MultilingualString(
            en="Positive", es="Positivo", pt="Positivo", de="Positiv", zh="正系数"
        ),
    )  # type: ignore


class LinearRegression(RegressionModel, SklearnLikeRegressor, _LinearRegression):
    """Ordinary least-squares linear regression model.

    Linear Regression models the relationship between one or more input features and
    a continuous target by fitting a linear equation ``y = Xw + b``. The coefficients
    ``w`` and intercept ``b`` are estimated by minimising the residual sum of squares
    ``||y - Xw||^2``, which has a closed-form solution via the normal equations or
    can be computed via singular value decomposition.

    This model has no regularisation, so it can overfit when the number of features
    is large or predictors are highly collinear (consider ``RidgeRegression`` in those
    cases). Key hyperparameters are ``fit_intercept``, ``positive`` (constraint to
    nonnegative coefficients), ``copy_X``, and ``n_jobs``. The implementation wraps
    scikit-learn's ``LinearRegression``.

    References
    ----------
    - [1] https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LinearRegression.html
    """

    SCHEMA = LinearRegressionSchema
    DISPLAY_NAME: str = MultilingualString(
        en="Linear Regression",
        es="Regresión Lineal",
        pt="Regressão Linear",
        de="Lineare Regression",
        zh="线性回归",
    )
    DESCRIPTION: str = MultilingualString(
        en="Ordinary least squares linear regression.",
        es="Regresión lineal de mínimos cuadrados ordinarios.",
        pt="Regressão linear de mínimos quadrados ordinários.",
        de="Lineare Regression der gewöhnlichen kleinsten Quadrate.",
        zh="普通最小二乘线性回归。",
    )
    COLOR: str = "#3F51B5"
    ICON: str = "ShowChart"

    def __init__(self, **kwargs) -> None:
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper.  See
            the associated schema class for available keys and their defaults.
        """
        super().__init__(**kwargs)
