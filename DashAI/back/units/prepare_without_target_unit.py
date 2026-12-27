"""Unit that prepares a dataset for a task that has no target column."""

import logging
from typing import TYPE_CHECKING

from DashAI.back.core.schema_fields import BaseSchema, bool_field, schema_field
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


def standardise_field():
    return schema_field(
        bool_field(),
        placeholder=False,
        description=MultilingualString(
            en="Whether every numeric input column with any variance is centred "
            "and scaled inside the run. Only runs of a session stored before "
            "evaluation strategies had options do it, so they keep training as "
            "they did; newer sessions scale in their preprocessing.",
            es="Si cada columna numérica de entrada con varianza se centra y se "
            "escala dentro de la ejecución. Solo lo hacen las ejecuciones de una "
            "sesión guardada antes de que las estrategias de evaluación tuvieran "
            "opciones, para que sigan entrenando como antes; las sesiones nuevas "
            "escalan en su preprocesamiento.",
            pt="Se cada coluna numérica de entrada com variância é centrada e "
            "escalada dentro da execução. Só o fazem as execuções de uma sessão "
            "salva antes de as estratégias de avaliação terem opções, para que "
            "continuem treinando como antes; as sessões novas escalam no seu "
            "pré-processamento.",
            de="Ob jede numerische Eingabespalte mit Varianz innerhalb des Laufs "
            "zentriert und skaliert wird. Das tun nur Läufe einer Sitzung, die "
            "gespeichert wurde, bevor Bewertungsstrategien Optionen hatten, damit "
            "sie wie bisher trainieren; neuere Sitzungen skalieren in ihrer "
            "Vorverarbeitung.",
            zh="是否在运行内部对每个有方差的数值输入列进行中心化和缩放。"
            "只有在评估策略具有选项之前保存的会话中的运行才会这样做，"
            "以便它们按原来的方式继续训练；较新的会话在其预处理中进行缩放。",
        ),
        alias=MultilingualString(
            en="Standardise",
            es="Estandarizar",
            pt="Padronizar",
            de="Standardisieren",
            zh="标准化",
        ),
    )


class PrepareWithoutTargetSchema(BaseSchema):
    task_name: task_name_field()  # type: ignore
    input_columns: input_columns_field()  # type: ignore
    input_column_refs: input_column_refs_field()  # type: ignore
    preprocessing_artifacts_path: preprocessing_artifacts_path_field()  # type: ignore
    standardise: standardise_field()  # type: ignore


def standardise_features(x: "DashAIDataset") -> "DashAIDataset":
    """Centre and scale the numeric columns of a dataset that have variance.

    This is how a clustering run scaled its features before evaluation
    strategies had options, and how a run of a session stored back then still
    does, so its labels and metrics stay the ones it was trained with.

    Columns with no variance are left alone, since dividing them by a zero
    standard deviation is what produces the NaNs the models then reject. A
    dataset with nothing to scale is returned as the same object.

    Parameters
    ----------
    x : DashAIDataset
        Input features, restricted to the session's input columns.

    Returns
    -------
    DashAIDataset
        The same dataset with its numeric columns standardised.
    """
    from sklearn.preprocessing import StandardScaler

    from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset

    frame = x.to_pandas()
    numeric = frame.select_dtypes(include=["number"]).columns
    movable = [c for c in numeric if frame[c].std(ddof=0) > 0]
    if not movable:
        return x

    frame = frame.copy()
    frame[movable] = StandardScaler().fit_transform(frame[movable])
    return to_dashai_dataset(frame)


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
    columns the input refs resolve to. Otherwise the unit scales only when
    ``standardise`` is set, which ``ModelJob`` does for a session stored before
    strategies had options, so its runs keep training as they always did.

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
            if self.config.get("standardise", False):
                features = standardise_features(features)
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
