"""Unit that prepares a dataset for a task that has no target column."""

import logging
from typing import TYPE_CHECKING

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.job.base_job import JobError
from DashAI.back.units.base_unit import BaseUnit
from DashAI.back.units.context import ExecutionContext
from DashAI.back.units.splitter_scope import (
    PersistedPreprocessing,
    input_column_refs_field,
    input_columns_field,
    persisted_preprocessing,
    preprocessing_artifacts_path_field,
    task_name_field,
)

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
    from DashAI.back.tasks.base_task import BaseTask

log = logging.getLogger(__name__)


class PrepareWithoutTargetSchema(BaseSchema):
    task_name: task_name_field()  # type: ignore
    input_columns: input_columns_field()  # type: ignore
    input_column_refs: input_column_refs_field()  # type: ignore
    preprocessing_artifacts_path: preprocessing_artifacts_path_field()  # type: ignore


class PrepareWithoutTargetUnit(BaseUnit):
    """Prepare a dataset for a task that declares no target column.

    The counterpart of ``PrepareAndSplitUnit`` for tasks whose
    ``REQUIRES_TARGET`` is False, such as clustering. It validates the dataset
    against the task and keeps the input columns. Nothing is partitioned: such
    a task is fitted and scored over every row, because there is nothing held
    out to evaluate against.

    When the session has preprocessing (for clustering, the scaling its
    strategy's options give), ``PreprocessingJob`` fitted it once on every row
    and left it as ``final.pkl``; the unit applies that fit and keeps the
    columns the input refs resolve to. The unit itself never scales: a model
    sees the columns exactly as the session's preprocessing leaves them.

    It publishes the features under their own key, ``features``, a single
    dataset, rather than reusing ``x``: ``x`` is a dict of partitions, and the
    name of a key is part of its contract. A graph validator compares names, so
    a reused name with a different shape would let a wrong edge through.

    ``n_labels`` is the task's answer to how many labels there are, which for a
    task without a target is ``None`` -- the same value a regression task gives.
    It is published so the unit that builds the model is fed the same way for
    both kinds of task.
    """

    DISPLAY_NAME = MultilingualString(
        en="Prepare without Target",
        es="Preparar sin Objetivo",
        pt="Preparar sem Alvo",
        de="Ohne Zielvariable vorbereiten",
        zh="无目标准备",
    )

    SCHEMA = PrepareWithoutTargetSchema

    REQUIRES = ("dataset", "dataset_id")
    PROVIDES = ("features", "n_labels", "task_name")

    def __init__(self, **config) -> None:
        super().__init__(**config)
        self._task = None

    def _resolve_task(self) -> "BaseTask":
        """Instantiate the task, memoized on this unit rather than the context."""
        if self._task is not None:
            return self._task

        from kink import di

        task_name: str = self.config["task_name"]
        try:
            self._task = di["component_registry"][task_name]["class"]()
        except Exception as e:
            log.exception(e)
            raise JobError(
                f"Unable to find Task with name {task_name} in registry",
            ) from e
        return self._task

    def execute(self, ctx: ExecutionContext) -> None:
        from DashAI.back.dataloaders.classes.dashai_dataset import select_columns

        dataset = ctx.require("dataset")
        dataset_id = ctx.require("dataset_id")
        task_name: str = self.config["task_name"]
        input_columns = self.config["input_columns"]
        # Read here, against their declaration, as the splitting units do.
        preprocessing = persisted_preprocessing(
            self.config.get("preprocessing_artifacts_path"),
            self.config.get("input_column_refs"),
        )
        if preprocessing is not None:
            # The converters have not run yet: only the raw refs name columns
            # that exist, and a scope may read a column that is not itself a
            # final input.
            input_columns = preprocessing.raw_input_names
        task = self._resolve_task()

        try:
            prepared = task.prepare_for_task(
                dataset=dataset,
                input_columns=input_columns,
                output_columns=[],
            )
            n_labels = task.num_labels(prepared)
        except Exception as e:
            log.exception(e)
            raise JobError(
                f"Can not prepare Dataset {dataset_id} for Task {task_name}",
            ) from e

        if preprocessing is None:
            features, _ = select_columns(prepared, input_columns, [])
        else:
            features = self._apply_final_preprocessing(prepared, preprocessing)

        ctx.put("features", features)
        ctx.put("n_labels", n_labels)
        ctx.put_ref("task_name", task_name)

    @staticmethod
    def _apply_final_preprocessing(
        prepared: "DashAIDataset", preprocessing: PersistedPreprocessing
    ) -> "DashAIDataset":
        """Transform every row with the fit ``PreprocessingJob`` made on them.

        The rows go under ``train``, the key they were fitted under, and the
        result is narrowed to the columns the input refs resolve to against
        that fit.

        Raises
        ------
        JobError
            If the artifact cannot be read or applied, or a step changed the
            number of rows, which a clustering label per row cannot survive.
        """
        import os
        import pickle

        from DashAI.back.preprocessing.column_ref import resolve_refs
        from DashAI.back.units.apply_session_preprocessing_unit import (
            FINAL_PREPROCESSOR_FILENAME,
        )

        artifact = os.path.join(
            preprocessing.artifacts_path, FINAL_PREPROCESSOR_FILENAME
        )
        try:
            with open(artifact, "rb") as file:
                preprocessor = pickle.load(file)
            transformed = preprocessor.transform_only({"train": prepared})["train"]
            columns = resolve_refs(
                preprocessing.input_refs,
                preprocessor.resolved_columns,
                preprocessor.resolved_slots,
            )
            features = transformed.select_columns(columns)
        except Exception as e:
            log.exception(e)
            raise JobError(
                f"Error applying the session preprocessing from {artifact}: {e}",
            ) from e
        if features.num_rows != prepared.num_rows:
            raise JobError(
                f"The session preprocessing left {features.num_rows} rows of "
                f"{prepared.num_rows}; every row needs its cluster label."
            )
        return features
