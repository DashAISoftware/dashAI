"""Base Model abstract class."""

import logging
import math
from abc import ABCMeta, abstractmethod
from typing import TYPE_CHECKING, Any, Dict, Final, Optional, final

from kink import di

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.enums.metrics import LevelEnum, SplitEnum
from DashAI.back.dependencies.database.models import Metric
from DashAI.back.metrics.undefined_metric import (
    Unavailable,
    UndefinedMetricError,
    describe_undefined,
)
from DashAI.back.types.missing_values import naming_missing_columns

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

logger = logging.getLogger(__name__)


def _value_and_reason(result: Any) -> tuple:
    """A metric result as the value and the reason a ``Metric`` row holds."""
    if isinstance(result, Unavailable):
        return None, result.reason
    return result, None


def _scores_only(results: Optional[Dict[str, Any]]) -> Optional[Dict[str, float]]:
    """The scored metrics alone, without the ones that had no value."""
    if results is None:
        return None
    return {
        name: value
        for name, value in results.items()
        if not isinstance(value, Unavailable)
    }


class BaseModel(ConfigObject, metaclass=ABCMeta):
    """Abstract base class for all machine learning models in DashAI.

    All models must extend this class and implement the abstract methods
    `save`, `load`, and `train`. The `calculate_metrics` and
    `prepare_dataset` methods provide optional hooks for subclasses.
    """

    TYPE: Final[str] = "Model"
    # A model's columns come from the session: the task chooses them with its
    # roles, and preprocessing and prediction follow those roles. A column
    # chosen in the model's parameters would bypass all three.
    COLUMN_FIELDS_ALLOWED: Final[bool] = False
    COLUMN_FIELDS_REFUSAL: Final[str] = (
        "In a model, the columns are chosen with the task's roles, not with the "
        "model's parameters."
    )
    DISPLAY_NAME: str = ""
    DESCRIPTION: str = ""
    COLOR: str = "#795548"
    ICON: str = "Science"

    # Optional hook, set by an optimizer that wants to watch training as it goes.
    #
    # Signature: ``(results: dict[str, float], step: int) -> None``. It is called
    # once per epoch with the validation metrics of that epoch, and it may raise
    # to abort training early — that is how Optuna's pruning works.
    #
    # It lives here, on the base class, because every model with an epoch loop
    # already routes its per-epoch metrics through `calculate_metrics`. Hooking
    # the loops one by one would mean touching five files that do not share a
    # common ancestor, and missing any model added later.
    #
    # Models that train in a single shot never call `calculate_metrics` with
    # `level=EPOCH`, so for them this stays None and nothing changes.
    _epoch_reporter = None

    # The splits a model is scored on, pointed at by whoever fits it so that
    # `calculate_metrics` can read them. None until then, and again once the
    # model is pickled: they are the run's data, never part of the model.
    x_data = None
    y_data = None

    @classmethod
    def get_metadata(cls) -> Dict[str, Any]:
        """Get metadata values for the current model.

        Returns
        -------
        Dict[str, Any]
            Dictionary containing UI metadata such as the
            model icon used in the DashAI frontend.
        """
        metadata: Dict[str, Any] = {}
        metadata["icon"] = cls.ICON if cls.ICON else "Science"
        metadata["requires_download"] = bool(getattr(cls, "REQUIRES_DOWNLOAD", False))
        metadata["download_size_bytes"] = getattr(cls, "DOWNLOAD_SIZE_BYTES", None)
        return metadata

    def __getstate__(self) -> Dict[str, Any]:
        """Leave the data the model was scored on out of its pickled state.

        Whoever fits a model points ``x_data`` and ``y_data`` at the splits it
        trains on, so ``calculate_metrics`` can read them. Every model that
        saves itself by pickling (``joblib.dump(self)``) would otherwise write
        the whole dataset into its artifact: a copy of the data on every run,
        and a save that grows with the dataset instead of with the model.

        Dropping them lets the class defaults answer, so a loaded model scores
        nothing on its own, the same as a model never pointed at any data.

        Returns
        -------
        Dict[str, Any]
            A copy of the instance state, without the training data.
        """
        # A copy, because further up the MRO the state may be the live
        # ``__dict__``; and ``or {}``, because ``object`` gives None for an
        # instance that has no attributes yet.
        state = dict(super().__getstate__() or {})
        state.pop("x_data", None)
        state.pop("y_data", None)
        return state

    @abstractmethod
    def save(self, filename: str) -> None:
        """Store the model to disk.

        Parameters
        ----------
        filename : str
            Path where the model will be saved.
        """
        raise NotImplementedError

    @abstractmethod
    def load(self, filename: str) -> Any:
        """Restore a model instance from disk.

        Parameters
        ----------
        filename : str
            Path where the model was previously saved.

        Returns
        -------
        Any
            The restored model instance.
        """
        raise NotImplementedError

    @abstractmethod
    def train(
        self,
        *args,
        **kwargs,
    ) -> "BaseModel":
        """Train the model with the data required by its task executor.
        The concrete signature depends on the modeling problem.

        Returns
        -------
        BaseModel
            The trained model instance.
        """
        raise NotImplementedError

    @final
    def _save_metrics(
        self,
        split: SplitEnum,
        level: LevelEnum,
        results: Dict[str, float],
        log_index: int = None,
        fold_index: int = None,
        inner_fold_index: int = None,
    ):
        """Persist computed metric values to the database.

        Handles step-index computation and upsert logic for LAST-level metrics.
        Called internally by `calculate_metrics` after scores are computed.

        Parameters
        ----------
        split : SplitEnum
            The data split the metrics belong to (TRAIN,
            VALIDATION, or TEST).
        level : LevelEnum
            The granularity level (LAST, TRIAL, STEP, or
            BATCH). LAST-level entries are upserted; others are inserted.
        results : Dict[str, float]
            Mapping of metric name to score value.
        log_index : int, optional
            Explicit step index for the entries.
            If None, the next index is derived from existing database
            entries. Defaults to None.
        """
        with di["session_factory"]() as db:
            # Initialize tracking dict if not exists
            if not hasattr(self, "_metric_step_counters"):
                self._metric_step_counters = {}

            # Create a unique key for this run/split/level combination
            counter_key = (self.run_id, split, level)

            # 1. Determine log_index
            if counter_key not in self._metric_step_counters:
                steps = (
                    db.query(Metric.step)
                    .filter_by(run_id=self.run_id, split=split, level=level)
                    .order_by(Metric.step.desc())
                    .limit(2)
                    .all()
                )

                if not steps:
                    current, previous = 0, 0
                elif len(steps) == 1:
                    current, previous = steps[0][0], 0
                else:
                    current, previous = steps[0][0], steps[1][0]

                self._metric_step_counters[counter_key] = {
                    "current": current,
                    "previous": previous,
                }

            counter = self._metric_step_counters[counter_key]

            current_max = counter["current"]
            previous_max = counter["previous"]

            # Compute delta (preserve spacing)
            delta = current_max - previous_max
            if delta <= 0:
                delta = 1

            # Case 1: no log_index -> advance naturally
            if log_index is None or log_index <= current_max:
                log_index = current_max + delta

            # Update the in-memory tracker
            counter["previous"] = current_max
            counter["current"] = log_index

            # 2. Handle 'LAST' level replacement logic
            if level == LevelEnum.LAST:
                for name, value in results.items():
                    score, reason = _value_and_reason(value)
                    existing = (
                        db.query(Metric)
                        .filter_by(
                            run_id=self.run_id, split=split, level=level, name=name
                        )
                        .first()
                    )

                    if existing:
                        existing.value = score
                        existing.unavailable_reason = reason
                        existing.step = log_index
                    else:
                        db.add(
                            Metric(
                                run_id=self.run_id,
                                split=split,
                                level=level,
                                name=name,
                                value=score,
                                unavailable_reason=reason,
                                step=log_index,
                            )
                        )

            # 3. Standard logging (STEP, BATCH, TRIAL) - just insert
            else:
                metric_entries = [
                    Metric(
                        run_id=self.run_id,
                        split=split,
                        level=level,
                        name=name,
                        value=_value_and_reason(value)[0],
                        unavailable_reason=_value_and_reason(value)[1],
                        step=log_index,
                        fold_index=fold_index,
                        inner_fold_index=inner_fold_index,
                    )
                    for name, value in results.items()
                ]
                db.add_all(metric_entries)

            db.commit()

    def _score_split(
        self,
        split: SplitEnum,
        x_data: "DashAIDataset" = None,
        y_data: "DashAIDataset" = None,
    ) -> Optional[Dict[str, float]]:
        """Score the metrics declared for a split, dropping non-finite results.

        This is the one scoring loop behind ``calculate_metrics``, which
        persists the scores, and ``compute_metrics``, which returns them. They
        used to carry a copy each and the copies drifted: only the logging one
        dropped non-finite scores, so a NaN that was too suspect to write to
        the database still reached the objective of an HPO trial through the
        other, and poisoned every comparison downstream of it.

        Parameters
        ----------
        split : SplitEnum
            The data split to evaluate (TRAIN, VALIDATION, or TEST).
        x_data : DashAIDataset, optional
            Input features. If None, the dataset stored in the model for the
            given split is used. Defaults to None.
        y_data : DashAIDataset, optional
            Target labels. If None, the labels stored in the model for the
            given split are used. Defaults to None.

        Returns
        -------
        Optional[Dict[str, float or Unavailable]]
            The finite scores keyed by metric name, or None when there was
            nothing to score: no metrics declared for the split, or no data
            loaded for it. None and an empty dict are different answers --
            the first says the question could not be asked, the second that
            every metric was asked and none returned a usable number.

            A metric that raised ``UndefinedMetricError`` maps to an
            ``Unavailable`` holding its reason, and so does every metric of a
            split whose stored partition has no rows. ``calculate_metrics``
            records it, so the run says why; ``compute_metrics`` leaves it
            out, as it leaves out a non-finite score.
        """
        metrics = getattr(self, f"{split.value}_metrics", None)

        # No metrics declared for this split: nothing to ask.
        if not metrics:
            return None

        # Load data if not provided
        if x_data is None or y_data is None:
            if self.x_data is None or self.y_data is None:
                return None
            x_data = self.x_data[split.value]
            y_data = self.y_data[split.value]
            # A partition the splitter left without rows (a holdout with no
            # test) has nothing to score: a model cannot predict zero rows.
            # Its metrics have no value rather than failing the run, and the
            # run says why, as it does for a metric undefined on its data.
            if x_data is not None and len(x_data) == 0:
                reason = Unavailable(
                    f"The {split.value} partition has no rows to score: the "
                    "splitter left none in it."
                )
                return {metric.__name__: reason for metric in metrics}

        # If data is empty after retrieval, there is nothing to score
        if x_data is None or y_data is None:
            return None

        # Make predictions and transform outputs
        with naming_missing_columns(x_data):
            y_pred = self.predict(x_data)
        y_transformed = self.prepare_output(y_data, is_fit=False)

        # Calculate metric scores
        results = {}
        for metric in metrics:
            try:
                score = metric.score(y_transformed, y_pred)
            except UndefinedMetricError as undefined:
                results[metric.__name__] = Unavailable(describe_undefined(undefined))
                continue
            if not math.isfinite(score):
                logger.warning(
                    "Metric %s returned a non-finite value (%s) for split %s "
                    "(e.g. only one class present in the split). Skipping.",
                    metric.__name__,
                    score,
                    split,
                )
                continue
            results[metric.__name__] = score

        return results

    @final
    def compute_metrics(
        self,
        split: SplitEnum = SplitEnum.VALIDATION,
        x_data: "DashAIDataset" = None,
        y_data: "DashAIDataset" = None,
    ) -> Optional[Dict[str, float]]:
        """Score a data split with this model's metrics, without persisting.

        Which metrics are computed is decided by the model rather than by the
        caller: ``ModelFactory`` attaches the metric classes and the data
        splits to the instance, and this reads them off it.

        Separate from :meth:`calculate_metrics` so a caller with no run to log
        against can still have the numbers. A pipeline is that caller: it has
        no ``Run`` row, so there is no foreign key for a ``Metric`` row to
        point at, and its results are recorded as an artifact instead. Both
        paths score through :meth:`_score_split`, so the two cannot disagree.

        Parameters
        ----------
        split : SplitEnum
            The data split to evaluate. Defaults to ``SplitEnum.VALIDATION``.
        x_data : DashAIDataset, optional
            Input features. Defaults to the split stored on the model.
        y_data : DashAIDataset, optional
            Target labels. Defaults to the split stored on the model.

        Returns
        -------
        Dict[str, float] or None
            Metric name to score. A metric that scored a non-finite value is
            absent from the mapping rather than present with a NaN, so the
            mapping is empty when every metric returned one. ``None`` when
            there is nothing to score at all: no metrics configured, or no
            data for this split. Callers that need a particular metric must
            therefore check that it is there. A metric with no value on the
            data (``UndefinedMetricError``) is absent the same way.
        """
        return _scores_only(self._score_split(split, x_data=x_data, y_data=y_data))

    @final
    def calculate_metrics(
        self,
        split: SplitEnum = SplitEnum.VALIDATION,
        level: LevelEnum = LevelEnum.LAST,
        log_index: int = None,
        x_data: "DashAIDataset" = None,
        y_data: "DashAIDataset" = None,
        fold_index: int = None,
        inner_fold_index: int = None,
    ):
        """Calculate metrics for a data split and save them to the database.

        Parameters
        ----------
        split : SplitEnum
            The data split to evaluate (TRAIN, VALIDATION,
            or TEST). Defaults to SplitEnum.VALIDATION.
        level : LevelEnum
            The metric granularity level (LAST, TRIAL,
            STEP, or BATCH). Defaults to LevelEnum.LAST.
        log_index : int, optional
            Explicit step index for the metric
            entry. If None, the next step index is computed automatically.
            Defaults to None.
        x_data : DashAIDataset, optional
            Input features. If None, the
            dataset stored in the model for the given split is used.
            Defaults to None.
        y_data : DashAIDataset, optional
            Target labels. If None, the
            labels stored in the model for the given split are used.
            Defaults to None.

        Returns
        -------
        Dict[str, float] or None
            What was written, so a caller that also wants the numbers does not
            have to score the same split twice. ``None`` when nothing was
            written: no run to write against, or nothing to score.

        Notes
        -----
        A metric row is keyed by the run it belongs to, so a model with no run
        has nowhere to write and this returns without scoring anything. That is
        what lets a caller with no ``Run`` row -- a pipeline -- train a model
        that logs nothing at all, during training or after it, without having
        to intercept anything. Such a caller uses :meth:`compute_metrics` and
        keeps the numbers itself.
        """
        # No run means no foreign key for a metric row to point at.
        #
        # getattr rather than self.run_id: ModelFactory attaches the attribute,
        # but a model built directly never had it, and the guard this replaced
        # happened to never reach the attribute for such a model because it
        # checked for metrics first. Treating "no attribute" as "no run" keeps
        # that path working and is the same answer for any caller that has one.
        # It is checked before scoring rather than after: without a run there
        # is nowhere to persist the result, and predicting only to discard the
        # numbers is wasted work.
        if not getattr(self, "run_id", None):
            return None

        recorded = self._score_split(split, x_data=x_data, y_data=y_data)
        if recorded is None:
            return None

        # Save to database, the unavailable metrics with their reason.
        self._save_metrics(
            split=split,
            level=level,
            results=recorded,
            log_index=log_index,
            fold_index=fold_index,
            inner_fold_index=inner_fold_index,
        )
        results = _scores_only(recorded)

        # Report the epoch to whoever is watching, AFTER persisting: the reporter
        # is allowed to raise (Optuna prunes that way), and the metrics of the
        # epoch that triggered the stop should survive it.
        if (
            self._epoch_reporter is not None
            and level is LevelEnum.EPOCH
            and split is SplitEnum.VALIDATION
        ):
            self._epoch_reporter(results, log_index)

        return results

    def prepare_dataset(
        self, dataset: "DashAIDataset", is_fit: bool = False
    ) -> "DashAIDataset":
        """Hook for model specific preprocessing of input features.

        Override in subclasses that require custom tokenization, encoding,
        or any other input transformation. Must not mutate the input in place.

        Parameters
        ----------
        dataset : DashAIDataset
            The input dataset to preprocess.
        is_fit : bool
            Whether the call is part of a fitting phase.
            Defaults to False.

        Returns
        -------
        DashAIDataset
            The preprocessed dataset ready to be fed into
            the model.
        """
        return dataset

    def predict_prepared(self, features: Any) -> Any:
        """Predict from data that is already in this model's feature space.

        ``predict`` takes a ``DashAIDataset`` with the raw columns and runs
        ``prepare_dataset`` itself. Explainers that perturb the feature matrix
        (SHAP, partial dependence, permutation importance, DiCE) instead hold a
        frame that ``prepare_dataset`` already produced, and must not have it
        prepared a second time. They call this method.

        Subclasses that can consume a feature matrix must override it, and
        should implement ``predict`` as
        ``self.predict_prepared(self.prepare_dataset(x, is_fit=False).to_pandas())``
        so both paths share the same estimator call.

        Parameters
        ----------
        features : pandas.DataFrame or numpy.ndarray
            Feature matrix as returned by ``prepare_dataset(..., is_fit=False)``.
            No further preparation is applied to it.

        Returns
        -------
        Any
            The same kind of output as ``predict``: predicted values for
            regressors, class probabilities for DashAI classifiers.

        Raises
        ------
        NotImplementedError
            If the model cannot consume a raw feature matrix.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support prediction from a prepared "
            "feature matrix, so explainers that perturb the model input are not "
            "available for it."
        )

    def predict_proba_prepared(self, features: Any) -> Any:
        """Return class probabilities for data already in the feature space.

        Classification counterpart of ``predict_prepared``, for explainers that
        need the sklearn-native ``predict_proba`` semantics.

        Parameters
        ----------
        features : pandas.DataFrame or numpy.ndarray
            Feature matrix as returned by ``prepare_dataset(..., is_fit=False)``.

        Returns
        -------
        numpy.ndarray
            Array of shape ``(n_samples, n_classes)`` with class probabilities.

        Raises
        ------
        NotImplementedError
            If the model cannot consume a raw feature matrix.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support probability prediction from "
            "a prepared feature matrix, so explainers that perturb the model "
            "input are not available for it."
        )

    def prepare_output(
        self, dataset: "DashAIDataset", is_fit: bool = False
    ) -> "DashAIDataset":
        """Hook for model-specific preprocessing of output targets.

        This default exists for backward compatibility with supervised models that
        preprocess targets. Unsupervised models are not required to use it.

        By default, delegates to `prepare_dataset`. Override in subclasses
        that need separate input and output preprocessing logic.

        Parameters
        ----------
        dataset : DashAIDataset
            The output dataset (target labels) to
            preprocess.
        is_fit : bool
            Whether the call is part of a fitting phase.
            Defaults to False.

        Returns
        -------
        DashAIDataset
            The preprocessed output dataset.
        """
        return self.prepare_dataset(dataset, is_fit)
