from typing import TYPE_CHECKING, Any, Optional

from DashAI.back.core.schema_fields import (
    BaseSchema,
    F,
    Ne,
    Relevance,
    enum_field,
    int_field,
    none_type,
    schema_field,
    search_space,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.forecasting.single_series_forecasting_model import (
    SEASON_FROM_FREQUENCY,
    SEASON_ONLY_WHEN_SEASONAL,
    SingleSeriesForecastingModel,
)

if TYPE_CHECKING:
    import numpy as np

COMPONENTS = ["none", "add", "mul"]


class ExponentialSmoothingSchema(BaseSchema):
    """Schema that configures the exponential smoothing model."""

    trend: schema_field(
        enum_field(COMPONENTS),
        "none",
        description=MultilingualString(
            en=(
                "Whether the series drifts steadily up or down. “Additive” for a trend "
                "of roughly constant size, “Multiplicative” for one that grows with "
                "the level, “None” for a series with no direction."
            ),
            es=(
                "Si la serie deriva de forma sostenida hacia arriba o abajo. “Aditivo” "
                "para una tendencia de tamaño aproximadamente constante, "
                "“Multiplicativo” para una que crece con el nivel, “Ninguno” para una "
                "serie sin dirección."
            ),
            pt=(
                "Se a série deriva de forma sustentada para cima ou para baixo. "
                "“Aditivo” para uma tendência de tamanho aproximadamente constante, "
                "“Multiplicativo” para uma que cresce com o nível, “Nenhum” para uma "
                "série sem direção."
            ),
            de=(
                "Ob die Reihe stetig steigt oder fällt. “Additiv” für einen "
                "Trend etwa gleichbleibender Größe, “Multiplikativ” für einen, der mit "
                "dem Niveau wächst, “Keine” für eine Reihe ohne Richtung."
            ),
            zh=(
                "序列是否持续上升或下降。“加法”表示幅度大致恒定的趋势，"
                "“乘法”表示随水平增长的趋势，“无”表示没有方向的序列。"
            ),
        ),
        alias=MultilingualString(
            en="Trend", es="Tendencia", pt="Tendência", de="Trend", zh="趋势"
        ),
    )  # type: ignore
    seasonal: schema_field(
        enum_field(COMPONENTS),
        "none",
        description=MultilingualString(
            en=(
                "Whether a pattern repeats every season. “Additive” when the swing is "
                "about the same size each cycle, “Multiplicative” when it grows with "
                "the level. Needs a season length above 1."
            ),
            es=(
                "Si un patrón se repite cada estación. “Aditivo” cuando la "
                "oscilación tiene un tamaño similar en cada ciclo, “Multiplicativo” "
                "cuando crece con el nivel. Requiere una longitud de estación "
                "mayor que 1."
            ),
            pt=(
                "Se um padrão se repete a cada estação. “Aditivo” quando a oscilação "
                "tem tamanho semelhante em cada ciclo, “Multiplicativo” quando cresce "
                "com o nível. Requer um comprimento de estação maior que 1."
            ),
            de=(
                "Ob sich ein Muster jede Saison wiederholt. “Additiv”, wenn der "
                "Ausschlag pro Zyklus etwa gleich groß ist, “Multiplikativ”, wenn er "
                "mit dem Niveau wächst. Erfordert eine Saisonlänge größer 1."
            ),
            zh=(
                "是否存在每个季节重复的模式。“加法”表示每个周期波动幅度相近，"
                "“乘法”表示波动随水平增长。需要季节长度大于 1。"
            ),
        ),
        alias=MultilingualString(
            en="Seasonal",
            es="Estacional",
            pt="Sazonal",
            de="Saisonal",
            zh="季节性",
        ),
    )  # type: ignore
    season_length: search_space(
        none_type(int_field(ge=1)),
        fixed=None,
        low=2,
        high=12,
        description=MultilingualString(
            # The Relevance rule below disables the control and says why while
            # no seasonal component is selected. The description says it too
            # (SEASON_ONLY_WHEN_SEASONAL), so the field reads the same as
            # ARIMA's before the user picks one, and says what empty means.
            en=(
                "How many observations make up one full cycle: 12 for monthly "
                "data repeating yearly, 7 for daily data repeating weekly. "
                f"{SEASON_ONLY_WHEN_SEASONAL.en} "
                f"{SEASON_FROM_FREQUENCY.en}"
            ),
            es=(
                "Cuántas observaciones forman un ciclo completo: 12 para datos "
                "mensuales que se repiten cada año, 7 para datos diarios que se "
                f"repiten cada semana. {SEASON_ONLY_WHEN_SEASONAL.es} "
                f"{SEASON_FROM_FREQUENCY.es}"
            ),
            pt=(
                "Quantas observações formam um ciclo completo: 12 para dados "
                "mensais que se repetem a cada ano, 7 para dados diários que se "
                f"repetem a cada semana. {SEASON_ONLY_WHEN_SEASONAL.pt} "
                f"{SEASON_FROM_FREQUENCY.pt}"
            ),
            de=(
                "Wie viele Beobachtungen einen vollen Zyklus bilden: 12 für "
                "monatliche Daten mit jährlicher Wiederholung, 7 für "
                f"tägliche mit wöchentlicher. {SEASON_ONLY_WHEN_SEASONAL.de} "
                f"{SEASON_FROM_FREQUENCY.de}"
            ),
            zh=(
                "一个完整周期包含多少个观测值：月度数据按年重复为 12，"
                "日度数据按周重复为 7。"
                f"{SEASON_ONLY_WHEN_SEASONAL.zh}{SEASON_FROM_FREQUENCY.zh}"
            ),
        ),
        alias=MultilingualString(
            en="Season length",
            es="Longitud de estación",
            pt="Comprimento da estação",
            de="Saisonlänge",
            zh="季节长度",
        ),
    )  # type: ignore

    # A season length only means anything with a seasonal component, and
    # statsmodels spells "no seasonality" as the string "none" rather than as a
    # null, which is why the condition compares against it.
    #
    # The other half of this dependency — that a seasonal component needs a
    # season length of at least 2, since a season of 1 repeats every
    # observation — stays in __init__ and cannot move here yet. season_length
    # is an optimizer field, so its value is the {optimize, fixed_value,
    # lower_bound, upper_bound} envelope rather than a number, and an
    # expression over it can only ever be pending. validate_rules refuses such
    # a rule outright rather than letting it never fire, so this comment is
    # enforced: try to write that Check and the class fails to import.
    rules = [
        Relevance(
            "season_length",
            when=Ne(F("seasonal"), "none"),
            effect="disable",
            reason=MultilingualString(
                en=(
                    "The season length is only used when a seasonal component "
                    "is selected."
                ),
                es=(
                    "La longitud de estación solo se usa cuando se elige un "
                    "componente estacional."
                ),
                pt=(
                    "O comprimento da estação só é usado quando há um "
                    "componente sazonal."
                ),
                de=(
                    "Die Saisonlänge wird nur bei gewählter saisonaler "
                    "Komponente verwendet."
                ),
                zh="季节长度仅在选择季节性成分时使用。",
            ),
        ),
    ]


class ExponentialSmoothing(SingleSeriesForecastingModel):
    """Forecast from a weighted average that favours recent observations.

    Exponential smoothing tracks the level of a series by averaging its past,
    weighting each observation less the older it is. Optional trend and
    seasonal components extend that to series which drift or repeat, which
    together make up the Holt-Winters method.

    It is fitted as statsmodels' ``ETSModel``, the state space form with
    additive errors, because that form gives prediction intervals. Its point
    forecasts match the classical Holt-Winters recursion up to the estimation
    of the smoothing parameters, by maximum likelihood here.

    Where ARIMA models a series through its correlations, this models it
    through its structure: level, direction, and repeating pattern. That makes
    it the better first choice when a series visibly has a season, and it is
    usually easier to configure, since the three components are things you can
    see in a plot rather than orders you have to search for.

    Additive components suit a swing of roughly constant size; multiplicative
    ones suit a swing that grows as the series does. A seasonal component needs
    a season length above 1 and at least two full cycles of history.

    References
    ----------
    - [1] https://www.statsmodels.org/stable/generated/statsmodels.tsa.exponential_smoothing.ets.ETSModel.html
    - [2] https://otexts.com/fpp3/expsmooth.html
    """

    SCHEMA = ExponentialSmoothingSchema
    DESCRIPTION = MultilingualString(
        en=(
            "Forecasts from a weighted average that favours recent "
            "observations, with optional trend and seasonal components. The "
            "Holt-Winters method, and the better first choice for a series "
            "with a visible season."
        ),
        es=(
            "Pronostica a partir de un promedio ponderado que favorece las "
            "observaciones recientes, con componentes opcionales de tendencia "
            "y estacionalidad. El método Holt-Winters, y la mejor primera "
            "opción para una serie con estacionalidad visible."
        ),
        pt=(
            "Prevê a partir de uma média ponderada que favorece as observações "
            "recentes, com componentes opcionais de tendência e sazonalidade. "
            "O método Holt-Winters, e a melhor primeira escolha para uma série "
            "com sazonalidade visível."
        ),
        de=(
            "Prognostiziert aus einem gewichteten Mittel, das jüngere "
            "Beobachtungen bevorzugt, mit optionalen Trend- und "
            "Saisonkomponenten. Das Holt-Winters-Verfahren und die bessere "
            "erste Wahl für eine Reihe mit sichtbarer Saison."
        ),
        zh=(
            "基于偏重近期观测的加权平均进行预测，可选加入趋势和季节性成分。"
            "即 Holt-Winters 方法，是具有明显季节性的序列的更佳首选。"
        ),
    )
    DISPLAY_NAME = MultilingualString(
        en="Exponential Smoothing",
        es="Suavizado Exponencial",
        pt="Suavização Exponencial",
        de="Exponentielle Glättung",
        zh="指数平滑",
    )
    COLOR: str = "#66BB6A"
    ICON: str = "Waves"

    def __init__(
        self,
        trend: str = "none",
        seasonal: str = "none",
        season_length: int = 1,
        **kwargs,
    ):
        """Initialise the model with its structural components.

        Parameters
        ----------
        trend : str
            One of ``"none"``, ``"add"`` or ``"mul"``.
        seasonal : str
            One of ``"none"``, ``"add"`` or ``"mul"``.
        season_length : int
            Observations per full cycle, used only with a seasonal component.
        **kwargs
            Ignored, accepted for consistency with the other models.

        Raises
        ------
        ValueError
            If a component is not one of the supported values, or a seasonal
            component was asked for without a season length above 1.
        """
        super().__init__(**kwargs)
        for name, value in (("trend", trend), ("seasonal", seasonal)):
            if value not in COMPONENTS:
                raise ValueError(
                    f"'{name}' must be one of {COMPONENTS}, got '{value}'."
                )
        if seasonal != "none" and season_length < 2:
            raise ValueError(
                "A seasonal component needs a season length of at least 2, got "
                f"{season_length}. A season of 1 would repeat every "
                "observation, which is not a season."
            )

        self.trend = trend
        self.seasonal = seasonal
        self.season_length = season_length
        self._result = None

    SUPPORTS_INTERVALS = True

    def _fit(self, y: "np.ndarray", x: Optional[Any]) -> None:
        """Fit the smoothing model to the series.

        Parameters
        ----------
        y : np.ndarray
            The series, in time order.
        X : None
            The model uses no exogenous variables.

        Raises
        ------
        ValueError
            If a seasonal component was asked for and the series is shorter
            than two full cycles.
        """
        import warnings

        import pandas as pd
        from statsmodels.tsa.exponential_smoothing.ets import ETSModel

        seasonal = None if self.seasonal == "none" else self.seasonal
        trend = None if self.trend == "none" else self.trend

        if seasonal is not None and len(y) < 2 * self.season_length:
            raise ValueError(
                f"A seasonal component with a season of {self.season_length} "
                f"needs at least {2 * self.season_length} observations to see "
                f"the pattern twice, but the series has {len(y)}."
            )

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            # A pandas series, not the array: the prediction results of an
            # ETSModel fitted on a bare array cannot build their summary frame.
            self._result = ETSModel(
                pd.Series(y),
                error="add",
                trend=trend,
                seasonal=seasonal,
                seasonal_periods=self.season_length if seasonal else None,
            ).fit(disp=False)

    def _forecast(self, h: int, x_future: Optional[Any]) -> "np.ndarray":
        """Forecast the next ``h`` steps after the end of the history.

        Parameters
        ----------
        h : int
            How many steps to forecast.
        x_future : None
            The model uses no exogenous variables.

        Returns
        -------
        np.ndarray
            One value per step, in order.
        """
        import numpy as np

        return np.asarray(self._result.forecast(h), dtype=float)

    def _intervals(self, h: int, levels, x_future: Optional[Any]):
        """The state space model's prediction intervals.

        Additive components have exact intervals. A multiplicative one has
        none in closed form, and statsmodels simulates them; the seed is fixed
        so the same fit always gives the same bounds.
        """
        import numpy as np

        start = self._result.nobs
        prediction = self._result.get_prediction(
            start=start, end=start + h - 1, random_state=0
        )
        lower, upper = {}, {}
        for level in levels:
            frame = prediction.summary_frame(alpha=1 - level / 100.0)
            lower[level] = np.asarray(frame["pi_lower"], dtype=float)
            upper[level] = np.asarray(frame["pi_upper"], dtype=float)
        return lower, upper
