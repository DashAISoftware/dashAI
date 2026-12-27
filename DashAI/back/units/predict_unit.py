"""Unit that runs a trained model over a dataset and decodes its output."""

import logging
from typing import TYPE_CHECKING, Any, List, Optional

from DashAI.back.core.schema_fields import (
    BaseSchema,
    list_field,
    schema_field,
    string_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.job.base_job import JobError
from DashAI.back.units.base_unit import BaseUnit
from DashAI.back.units.context import ExecutionContext

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
    from DashAI.back.tasks.base_task import BaseTask

log = logging.getLogger(__name__)


class PredictSchema(BaseSchema):
    task_name: schema_field(
        string_field(),
        placeholder="TabularClassificationTask",
        description=MultilingualString(
            en="Name of the task that turns raw model output into labels.",
            es="Nombre de la tarea que convierte la salida cruda del modelo en "
            "etiquetas.",
            pt="Nome da tarefa que converte a saída bruta do modelo em rótulos.",
            de="Name der Aufgabe, die die Rohausgabe des Modells in Labels umwandelt.",
            zh="将模型原始输出转换为标签的任务名称。",
        ),
        alias=MultilingualString(
            en="Task", es="Tarea", pt="Tarefa", de="Aufgabe", zh="任务"
        ),
    )  # type: ignore
    input_columns: schema_field(
        list_field(string_field(), min_items=1),
        placeholder=[],
        description=MultilingualString(
            en="Names of the columns handed to the model as input.",
            es="Nombres de las columnas entregadas al modelo como entrada.",
            pt="Nomes das colunas entregues ao modelo como entrada.",
            de="Namen der Spalten, die dem Modell als Eingabe übergeben werden.",
            zh="作为输入交给模型的列名。",
        ),
        alias=MultilingualString(
            en="Input columns",
            es="Columnas de entrada",
            pt="Colunas de entrada",
            de="Eingabespalten",
            zh="输入列",
        ),
    )  # type: ignore
    output_columns: schema_field(
        list_field(string_field()),
        placeholder=[],
        description=MultilingualString(
            en="Names of the session's output columns, empty for a task without "
            "a target. The task decodes the predictions against the first one.",
            es="Nombres de las columnas de salida de la sesión, vacío para una "
            "tarea sin objetivo. La tarea decodifica las predicciones según la "
            "primera.",
            pt="Nomes das colunas de saída da sessão, vazio para uma tarefa sem "
            "alvo. A tarefa decodifica as previsões segundo a primeira.",
            de="Namen der Ausgabespalten der Sitzung, leer für eine Aufgabe ohne "
            "Zielspalte. Die Aufgabe dekodiert die Vorhersagen anhand der ersten.",
            zh="会话的输出列名，没有目标的任务为空。任务根据第一个输出列解码预测结果。",
        ),
        alias=MultilingualString(
            en="Output columns",
            es="Columnas de salida",
            pt="Colunas de saída",
            de="Ausgabespalten",
            zh="输出列",
        ),
    )  # type: ignore


def predict_labels(
    task: "BaseTask",
    model: Any,
    model_input: "DashAIDataset",
    train_dataset: "DashAIDataset",
    input_columns: List[str],
    output_column: Optional[str],
):
    """Predict on prepared rows and turn the raw output into the task's labels.

    Kept apart from ``PredictUnit`` so a caller that already holds the model,
    the task and the training dataset (an exported model package, which has
    no registry or database) predicts with the very same code the app does.

    Parameters
    ----------
    task : BaseTask
        Task instance that asks the model for its output (``model_output``)
        and maps it to labels (``process_predictions``).
    model : BaseModel
        The trained model.
    model_input : DashAIDataset
        Rows already transformed by the session preprocessor, if any.
    train_dataset : DashAIDataset
        Dataset carrying the training column types (rows are not needed).
    input_columns : list of str
        Columns the model was trained on.
    output_column : str or None
        Target column whose type decodes the predictions; None for a task
        without a target.

    Returns
    -------
    numpy.ndarray
        One prediction per row.
    """
    import numpy as np

    prepared_dataset = model_input.select_columns(input_columns)
    try:
        raw_output = np.array(task.model_output(model, prepared_dataset))
    except Exception as e:
        # Most models (KNN, SVM, logistic regression...) cannot predict rows
        # with missing values, and scikit-learn only says "Input X contains
        # NaN". Name the rows and columns instead; any other failure keeps
        # its own error. Models that accept missing values never get here.
        from DashAI.back.types.missing_values import missing_values_message

        message = missing_values_message(prepared_dataset, list(input_columns))
        if message is None:
            raise
        raise ValueError(message) from e
    return task.process_predictions(train_dataset, raw_output, output_column)


class PredictUnit(BaseUnit):
    """Predict with a trained model and decode the result into labels.

    The rows come in as ``model_input``, the key
    :class:`ApplySessionPreprocessingUnit` publishes: the raw rows when the
    session fitted no preprocessor, the transformed ones when it did. Reading
    that key rather than ``dataset`` is what lets a session that preprocesses
    predict on the columns its model was trained on while the raw rows stay
    untouched for whatever saves the prediction next to them.

    The input columns are selected against that dataset at this moment, never
    against a column list captured earlier: whatever built it, a load from
    disk or hand-typed rows, with or without a preprocessor on top, is free to
    have produced a different shape.

    The training dataset is required rather than reloaded because the task
    decodes predicted class indexes against its labels. The model is handed the
    selected columns unprepared: models apply their own preprocessing inside
    ``predict``, and preparing beforehand would break the ones that replace
    their input columns with derived features.
    """

    DISPLAY_NAME = MultilingualString(
        en="Predict",
        es="Predecir",
        pt="Prever",
        de="Vorhersagen",
        zh="预测",
    )

    SCHEMA = PredictSchema

    REQUIRES = ("model_input", "model", "train_dataset")
    PROVIDES = ("y_pred",)

    def __init__(self, **config) -> None:
        super().__init__(**config)
        self._task = None

    def _resolve_task(self) -> "BaseTask":
        """Instantiate the task from the registry, memoized on this unit."""
        if self._task is not None:
            return self._task

        from kink import di

        component_registry = di["component_registry"]
        task_name = self.config["task_name"]

        try:
            task: "BaseTask" = component_registry[task_name]["class"]()
        except Exception as e:
            log.exception(e)
            raise JobError(f"Task {task_name} not found in the registry") from e

        self._task = task
        return task

    def validate(self, ctx: ExecutionContext) -> None:
        """Resolve the task before anything observable happens.

        The orchestrator calls this ahead of loading the model, which is what
        keeps a missing task reported as a task problem rather than being
        overtaken by whatever fails next.
        """
        self._resolve_task()

    def execute(self, ctx: ExecutionContext) -> None:
        task = self._resolve_task()

        y_pred = predict_labels(
            task,
            model_input=ctx.require("model_input"),
            model=ctx.require("model"),
            train_dataset=ctx.require("train_dataset"),
            input_columns=self.config["input_columns"],
            # The column a target decodes against, if the task has one. The
            # name the prediction is saved under is the task's to declare
            # (``prediction_column``), not this one's.
            output_column=next(iter(self.config["output_columns"]), None),
        )

        ctx.put("y_pred", y_pred)
