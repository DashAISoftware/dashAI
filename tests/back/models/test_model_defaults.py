"""Every model's defaults are its library's, apart from the listed exceptions.

A model's default is the placeholder its schema declares: the run API fills
it in for a parameter the run leaves out. The rule is that it equals the
default of the library the model is built on, read here from that library by
introspection (an ``__init__`` signature, a dataclass field, a function's
keyword default), so a library upgrade that moves a default shows up as a
failure.

Every schema field ends up in one of three places:

- compared with a library default, which it must equal;
- in ``EXCEPTIONS``, a deliberate departure, which must still depart: an
  exception that came to match the library is stale and must be removed;
- in ``NO_LIBRARY_DEFAULT``, a field the library has no default for, such as
  a training loop DashAI writes itself or a DashAI-only option.

Not a schema field and so not listed: the SVC wrapper always sets
``probability=True`` (the library's default is False), because every
classifier's ``predict`` returns ``predict_proba``.

The defaults are compared as they reach the library, in value and in type,
after the trip through the browser: the run dialog reads them from the API and
sends them back, and JavaScript writes the decimal 1.0 as 1.

The test only reads schemas and signatures; nothing is trained.
"""

import dataclasses
import inspect
import math
import numbers

import pytest
from kink import di
from sklearn.base import clone
from sklearn.utils._param_validation import InvalidParameterError

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.core.schema_fields.typed_values import typed_parameters
from DashAI.back.models.model_factory import ModelFactory
from DashAI.back.models.scikit_learn.library_params import library_estimator
from tests.back.javascript_json import through_javascript

#: Deliberate departures from the library default, with the reason.
EXCEPTIONS = {
    # Seeds keep their value until runs take the session's seed.
    ("RandomForestClassifier", "random_state"): "seed",
    ("GaussianMixtureClustering", "random_state"): "seed",
    ("KMeansClustering", "random_state"): "seed",
    ("SpectralClustering", "random_state"): "seed",
    ("FaissKMeansClustering", "random_state"): "seed",
    # With order (0, 0, 0) the model is MeanForecaster.
    ("ARIMA", "p"): "ARIMA(1, 1, 0) instead of a constant mean",
    ("ARIMA", "d"): "ARIMA(1, 1, 0) instead of a constant mean",
    # statsmodels deseasonalizes by default, and on the bare array DashAI
    # fits it raises "You must specify a period".
    ("Theta", "seasonal"): "the library default fails on an array",
    # A one-component mixture puts every point in the same cluster, which
    # the clustering metrics cannot score.
    ("GaussianMixtureClustering", "n_components"): "one cluster",
    # "auto" resolves to True for the default epsilon_insensitive loss, and
    # the form cannot draw a field that is a boolean or a string.
    ("LinearSVR", "dual"): "same as auto for the default loss",
    ("SGDClassifier", "eta0"): "the library default trains only with optimal",
}

#: Fields the library has no default for, by name or by (model, name).
NO_LIBRARY_DEFAULT = {
    # DashAI's own options.
    "device",
    "log_train_every_n_epochs",
    "log_train_every_n_steps",
    "log_validation_every_n_epochs",
    "log_validation_every_n_steps",
    "source_language",
    "target_language",
    "use_exogenous",
    # Left empty, the season comes from the series' frequency.
    "season_length",
    # Training loops DashAI writes itself: torch has no default for them.
    "epochs",
    "batch_size",
    "image_size",
    "dropout_rate",
    "hidden_dims",
    "num_conv_blocks",
    "initial_filters",
    "pretrained",
    "freeze_backbone",
    ("MLPRegression", "hidden_size"),
    ("MLPRegression", "activation"),
    # skforecast requires the estimator; the reduction model starts from a
    # linear regression.
    ("RecursiveRegressionForecaster", "regressor"),
    # faiss and sklearn's DBSCAN take these without a default of their own
    # that applies (faiss requires k).
    ("FaissKMeansClustering", "n_clusters"),
    # The text pipelines' choice of classifier.
    ("BagOfWordsTextClassificationModel", "tabular_classifier"),
}

#: Fields whose type is not that of the library's default. No library tells
#: the two apart: TrainingArguments declares the epochs as a decimal and DashAI
#: asks for whole ones, and torch and statsmodels write the decimals
#: ``weight_decay`` and ``theta`` as ``0`` and ``2``.
OTHER_TYPE = {"num_train_epochs", "weight_decay", "theta"}


TEXT_PIPELINES = (
    "TfIdfLogRegTextClassificationModel",
    "BagOfWordsTextClassificationModel",
)


def _signature_defaults(function):
    return {
        name: parameter.default
        for name, parameter in inspect.signature(function).parameters.items()
        if parameter.default is not inspect.Parameter.empty
    }


def _training_arguments_defaults(model_class):
    from transformers import Seq2SeqTrainingArguments, TrainingArguments

    from DashAI.back.models.translation_model import TranslationModel

    arguments = (
        Seq2SeqTrainingArguments
        if issubclass(model_class, TranslationModel)
        else TrainingArguments
    )
    fields = {field.name: field.default for field in dataclasses.fields(arguments)}
    return {
        "num_train_epochs": fields["num_train_epochs"],
        "learning_rate": fields["learning_rate"],
        "weight_decay": fields["weight_decay"],
        "batch_size": fields["per_device_train_batch_size"],
    }


def _adam_defaults():
    import torch

    adam = _signature_defaults(torch.optim.Adam)
    return {"learning_rate": adam["lr"], "weight_decay": adam["weight_decay"]}


def _sklearn_defaults(model_class):
    defaults = _signature_defaults(library_estimator(model_class))
    if "hidden_layer_sizes" in defaults:
        # The schema asks for the one hidden layer's size.
        (defaults["hidden_layer_size"],) = defaults["hidden_layer_sizes"]
    return defaults


def _library_defaults(name, model_class):
    """The library defaults of a model's fields, by field name."""
    if library_estimator(model_class) is not None:
        return _sklearn_defaults(model_class)
    schema_fields = model_class.SCHEMA.model_fields
    if "num_train_epochs" in schema_fields:
        return _training_arguments_defaults(model_class)
    if "image_size" in schema_fields or name == "MLPRegression":
        return _adam_defaults()
    if name in TEXT_PIPELINES:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression

        vectorizer = _signature_defaults(TfidfVectorizer)
        low, high = vectorizer["ngram_range"]
        defaults = {
            "ngram_min_n": low,
            "ngram_max_n": high,
            "use_idf": vectorizer["use_idf"],
            "sublinear_tf": vectorizer["sublinear_tf"],
        }
        if name == "TfIdfLogRegTextClassificationModel":
            defaults.update(
                {
                    key: value
                    for key, value in _signature_defaults(LogisticRegression).items()
                    if key in ("C", "max_iter", "solver", "random_state")
                }
            )
        return defaults
    if name == "FaissKMeansClustering":
        import faiss

        return {"max_iter": faiss.ClusteringParameters().niter}
    if name == "FaissDBSCANClustering":
        from sklearn.cluster import DBSCAN

        return _signature_defaults(DBSCAN)
    if name == "ExponentialSmoothing":
        from statsmodels.tsa.exponential_smoothing.ets import ETSModel

        ets = _signature_defaults(ETSModel)
        # The schema spells statsmodels' None as "none".
        return {key: ets[key] or "none" for key in ("trend", "seasonal")}
    if name == "Theta":
        from statsmodels.tsa.forecasting.theta import ThetaModel, ThetaModelResults

        theta = _signature_defaults(ThetaModel)
        return {
            # The schema's seasonal "none" is deseasonalize=False.
            "seasonal": "auto" if theta["deseasonalize"] else "none",
            "theta": _signature_defaults(ThetaModelResults.forecast)["theta"],
        }
    if name == "ARIMA":
        from statsmodels.tsa.arima.model import ARIMA

        p, d, q = _signature_defaults(ARIMA)["order"]
        seasonal_p, seasonal_d, seasonal_q, _ = _signature_defaults(ARIMA)[
            "seasonal_order"
        ]
        return {
            "p": p,
            "d": d,
            "q": q,
            "seasonal_p": seasonal_p,
            "seasonal_d": seasonal_d,
            "seasonal_q": seasonal_q,
        }
    if name == "RecursiveRegressionForecaster":
        from skforecast.recursive import ForecasterRecursive

        skforecast = _signature_defaults(ForecasterRecursive)
        return {
            "lags": skforecast["lags"],
            # The model passes 0 on as None: no differencing either way.
            "differentiation": skforecast["differentiation"] or 0,
        }
    return {}


def _same(field, placeholder, library):
    if field not in OTHER_TYPE and type(placeholder) is not type(library):
        return False
    if isinstance(placeholder, bool) or isinstance(library, bool):
        return placeholder is library
    if isinstance(placeholder, numbers.Number) and isinstance(library, numbers.Number):
        return math.isclose(placeholder, library)
    return placeholder == library


def _models():
    registry = di["component_registry"]
    return [
        (entry["name"], entry["class"])
        for entry in registry.get_components_by_types(select="Model")
        if entry["class"].__module__.startswith("DashAI.")
        and entry["class"].SCHEMA is not None
        and "placeholder"
        in str(entry["class"].SCHEMA.model_json_schema().get("properties", {}))
    ]


def _without_library_default(name, field):
    return field in NO_LIBRARY_DEFAULT or (name, field) in NO_LIBRARY_DEFAULT


@pytest.fixture(name="received")
def fixture_received(monkeypatch):
    """What a model's ``__init__`` receives from ``ModelFactory``.

    The constructor is replaced by one that records its arguments, so a model
    that would load weights is checked too.
    """

    def receive(model_class, parameters):
        calls = []
        with monkeypatch.context() as patch:
            patch.setattr(
                model_class, "__init__", lambda self, **kwargs: calls.append(kwargs)
            )
            ModelFactory(model_class, parameters)
        return calls[-1]

    return receive


@pytest.mark.parametrize("through_the_browser", [False, True])
def test_placeholders_are_the_library_defaults(received, through_the_browser):
    registry = di["component_registry"]
    differ, unaccounted, stale = {}, [], []
    for name, model_class in _models():
        library = _library_defaults(name, model_class)
        defaults = resolve_component_defaults(name, registry)
        if through_the_browser:
            defaults = through_javascript(defaults)
        placeholders = received(model_class, defaults)
        for field, placeholder in placeholders.items():
            if (name, field) in EXCEPTIONS:
                if field in library and _same(field, placeholder, library[field]):
                    stale.append((name, field))
                continue
            if field not in library:
                if not _without_library_default(name, field):
                    unaccounted.append((name, field))
                continue
            if not _same(field, placeholder, library[field]):
                differ[(name, field)] = (placeholder, library[field])

    assert differ == {}, "placeholder differs from the library default"
    assert unaccounted == [], "field with neither a library default nor an entry"
    assert stale == [], "exception that now matches the library"


def _with_types(value):
    """A value written so that 1, 1.0 and True are three different ones."""
    return repr(value)


def test_defaults_reach_every_model_unchanged_through_the_browser(received):
    """Also the fields the library has no default for."""
    registry = di["component_registry"]
    changed = {}
    for name, model_class in _models():
        defaults = resolve_component_defaults(name, registry)
        nested = [
            field
            for field, value in defaults.items()
            if isinstance(value, dict) and "component" in value
        ]
        direct = received(model_class, defaults)
        browser = received(model_class, through_javascript(defaults))
        for field in direct:
            if field in nested:
                # An instance: compared by the parameters it holds.
                before = direct[field].get_params(deep=False)
                after = browser[field].get_params(deep=False)
            else:
                before, after = direct[field], browser[field]
            if _with_types(before) != _with_types(after):
                changed[(name, field)] = (before, after)
    assert changed == {}


def test_defaults_reach_every_optimizer_unchanged_through_the_browser():
    registry = di["component_registry"]
    optimizers = registry.get_components_by_types(select="Optimizer")
    assert optimizers
    for entry in optimizers:
        defaults = resolve_component_defaults(entry["name"], registry)
        sent = through_javascript(defaults)
        typed = typed_parameters(entry["class"], sent, registry)
        assert _with_types(typed) == _with_types(defaults)
        built = entry["class"](**typed)
        assert _with_types({name: getattr(built, name) for name in defaults}) == (
            _with_types(defaults)
        )


def test_every_exception_names_a_field_that_exists():
    registry = di["component_registry"]
    listed = [*EXCEPTIONS, *(e for e in NO_LIBRARY_DEFAULT if isinstance(e, tuple))]
    missing = [
        (name, field)
        for name, field in listed
        if field not in registry[name]["class"].SCHEMA.model_fields
    ]
    assert missing == []


def _sklearn_wrappers():
    return [
        name
        for name, model_class in _models()
        if library_estimator(model_class) is not None
    ]


def test_sklearn_wrappers_validate_and_clone_their_defaults():
    """The library's own check accepts every default, without training."""
    registry = di["component_registry"]
    failures = {}
    for name in _sklearn_wrappers():
        defaults = resolve_component_defaults(name, registry)
        model = ModelFactory(registry[name]["class"], defaults).model
        try:
            model._validate_params()
            cloned = clone(model)
        except Exception as error:  # noqa: BLE001 - collected and reported
            failures[name] = repr(error)
            continue
        if cloned.get_params() != model.get_params():
            failures[name] = "clone lost parameters"
    assert failures == {}


@pytest.mark.parametrize(
    ("name", "parameters"),
    [
        ("DecisionTreeClassifier", {"min_samples_split": 1}),
        ("SVC", {"degree": 1.5}),
    ],
)
def test_sklearn_wrappers_reject_what_the_library_rejects(name, parameters):
    """The two values the old defaults trained with, unchecked, now fail."""
    registry = di["component_registry"]
    model = ModelFactory(registry[name]["class"], parameters).model
    with pytest.raises(InvalidParameterError):
        model._validate_params()


def test_mlp_classifier_search_reaches_the_hidden_layer():
    """A search sets ``hidden_layer_size`` per trial; ``fit`` reads the tuple."""
    registry = di["component_registry"]
    model = ModelFactory(
        registry["MLPClassifier"]["class"], {"hidden_layer_size": 20}
    ).model
    assert model.hidden_layer_sizes == (20,)
    setattr(model, "hidden_layer_size", 7)
    assert model.get_params()["hidden_layer_sizes"] == (7,)
