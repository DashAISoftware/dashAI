"""Unit that stores a prediction alongside the data it was made on."""

import logging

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

log = logging.getLogger(__name__)


def _columns_field(
    alias: MultilingualString, description: MultilingualString, min_items: int = 1
):
    return schema_field(
        list_field(string_field(), min_items=min_items),
        placeholder=[],
        description=description,
        alias=alias,
    )


class SavePredictionSchema(BaseSchema):
    task_name: schema_field(
        string_field(),
        placeholder="TabularClassificationTask",
        description=MultilingualString(
            en="Name of the task the model was trained for. It decides the "
            "declared type of the predicted column: a regression predicts "
            "continuous values whatever type its target was trained as.",
            es="Nombre de la tarea para la que se entrenó el modelo. Decide el "
            "tipo declarado de la columna predicha: una regresión predice "
            "valores continuos sin importar el tipo con que se entrenó su "
            "objetivo.",
            pt="Nome da tarefa para a qual o modelo foi treinado. Decide o tipo "
            "declarado da coluna prevista: uma regressão prevê valores "
            "contínuos seja qual for o tipo com que o seu alvo foi treinado.",
            de="Name der Aufgabe, für die das Modell trainiert wurde. Sie "
            "bestimmt den deklarierten Typ der vorhergesagten Spalte: eine "
            "Regression sagt stetige Werte voraus, gleich mit welchem Typ ihr "
            "Ziel trainiert wurde.",
            zh="模型所训练任务的名称。它决定预测列的声明类型：回归预测连续值，"
            "无论其目标以何种类型训练。",
        ),
        alias=MultilingualString(
            en="Task", es="Tarea", pt="Tarefa", de="Aufgabe", zh="任务"
        ),
    )  # type: ignore
    input_columns: _columns_field(
        alias=MultilingualString(
            en="Input columns",
            es="Columnas de entrada",
            pt="Colunas de entrada",
            de="Eingabespalten",
            zh="输入列",
        ),
        description=MultilingualString(
            en="Names of the dataset columns the prediction read: the model's "
            "inputs, or the columns its preprocessing reads. Together with "
            "the output column they decide which declared types are kept in "
            "the schema written next to the result.",
            es="Nombres de las columnas del dataset que leyó la predicción: "
            "las entradas del modelo, o las columnas que lee su "
            "preprocesamiento. Junto con la columna de salida deciden qué "
            "tipos declarados se conservan en el esquema que se escribe junto "
            "al resultado.",
            pt="Nomes das colunas do conjunto de dados que a previsão leu: as "
            "entradas do modelo, ou as colunas que o seu pré-processamento lê. "
            "Juntamente com a coluna de saída decidem que tipos declarados são "
            "mantidos no esquema escrito junto ao resultado.",
            de="Namen der Datensatzspalten, die die Vorhersage gelesen hat: "
            "die Modelleingaben oder die Spalten, die seine Vorverarbeitung "
            "liest. Zusammen mit der Ausgabespalte bestimmen sie, welche "
            "deklarierten Typen im Schema neben dem Ergebnis erhalten bleiben.",
            zh="预测读取的数据集列名：模型的输入列，或其预处理读取的列。"
            "它们与输出列共同决定结果旁写入的模式中保留哪些声明类型。",
        ),
    )  # type: ignore
    output_columns: _columns_field(
        min_items=0,
        alias=MultilingualString(
            en="Output columns",
            es="Columnas de salida",
            pt="Colunas de saída",
            de="Ausgabespalten",
            zh="输出列",
        ),
        description=MultilingualString(
            en="Names of the session's output columns, empty for a task without "
            "a target. The task names the column the predictions are written "
            "to from them: a task with a target writes under the first one.",
            es="Nombres de las columnas de salida de la sesión, vacío para una "
            "tarea sin objetivo. La tarea nombra desde ellas la columna donde "
            "se escriben las predicciones: una tarea con objetivo escribe en la "
            "primera.",
            pt="Nomes das colunas de saída da sessão, vazio para uma tarefa sem "
            "alvo. A tarefa nomeia a partir delas a coluna onde as previsões "
            "são escritas: uma tarefa com alvo escreve na primeira.",
            de="Namen der Ausgabespalten der Sitzung, leer für eine Aufgabe ohne "
            "Zielspalte. Die Aufgabe benennt daraus die Spalte für die "
            "Vorhersagen: eine Aufgabe mit Zielspalte schreibt in die erste.",
            zh="会话的输出列名，没有目标的任务为空。任务据此命名写入预测结果的列："
            "有目标的任务写入第一个输出列。",
        ),
    )  # type: ignore


class SavePredictionUnit(BaseUnit):
    """Write the predicted column next to the data it was predicted from.

    The destination is a fresh folder under the datasets directory, named by a
    generated identifier: a prediction has no natural key to overwrite, so
    every run gets its own and no result can clobber another's.

    The columns to keep are resolved against the dataset the context holds
    right now, at the top of this method. Publishing a column list earlier
    would go stale the moment anything upstream renamed, added or dropped a
    column.

    The task is configuration, the same way ``PredictUnit`` receives it, and
    it is consulted for two things: the name of the predicted column
    (``prediction_column``: the target's for a task that has one, ``cluster``
    for clustering) and its type when the task declares one
    (``prediction_column_type``). A regression predicts continuous values
    whatever type its target was trained as, so it declares a float rather
    than inheriting the training dataset's type. Inheriting it is not
    harmless: an integer-typed target makes the save cast ``1.5`` to
    ``int64``, and Arrow refuses the truncation.
    """

    DISPLAY_NAME = MultilingualString(
        en="Save Prediction",
        es="Guardar Predicción",
        pt="Salvar Predição",
        de="Vorhersage speichern",
        zh="保存预测结果",
    )

    SCHEMA = SavePredictionSchema

    REQUIRES = ("dataset", "y_pred", "train_dataset_types")
    PROVIDES = ("results_path",)

    def execute(self, ctx: ExecutionContext) -> None:
        import uuid
        from pathlib import Path

        from kink import di

        from DashAI.back.dataloaders.classes.dashai_dataset import (
            save_dataset,
            to_dashai_dataset,
        )

        config = di["config"]

        dataset = ctx.require("dataset")
        y_pred = ctx.require("y_pred")
        train_dataset_types = ctx.require("train_dataset_types")

        input_columns = self.config["input_columns"]
        output_columns = self.config["output_columns"]
        task_class = self._task_class()
        output_col = task_class.prediction_column(input_columns, output_columns)
        if output_col is None:
            raise JobError(
                f"{self.config['task_name']} declares no column to write "
                "predictions to."
            )

        path = str(Path(f"{config['DATASETS_PATH']}/predictions/"))
        folder_name = str(uuid.uuid4())
        full_path = Path(path) / folder_name
        full_path.mkdir(parents=True, exist_ok=True)

        base_columns = [col for col in dataset.column_names if col != output_col]
        output_dataset = dataset.select_columns(base_columns)
        dataset_with_prediction = to_dashai_dataset(
            output_dataset.add_column(output_col, y_pred)
        )

        # Only the columns the model session declares carry a type; anything
        # the input dataset happened to bring along is left untyped.
        filtered_schema = {
            name: kind
            for name, kind in train_dataset_types.items()
            if name in input_columns + output_columns
        }

        # A task whose predictions are not of its target's type (a regression
        # predicts continuous values whatever the target's dtype; a clustering
        # has no target and predicts integer labels) declares the type.
        declared_type = task_class.prediction_column_type()
        if declared_type is not None:
            filtered_schema[output_col] = dict(declared_type)

        # Store num of rows, columns, and column names
        dataset_with_prediction.compute_base_metadata()

        save_dataset(
            dataset_with_prediction,
            str(full_path / "dataset"),
            filtered_schema,
        )

        ctx.put_ref("results_path", str(full_path))

    def _task_class(self) -> type:
        """The configured task's class, from the registry by name.

        Not instantiated: nothing here calls the task, and both questions it
        answers (``prediction_column`` and ``prediction_column_type``) are
        asked of the class.
        """
        from kink import di

        task_name = self.config["task_name"]
        try:
            return di["component_registry"][task_name]["class"]
        except Exception as e:
            log.exception(e)
            raise JobError(f"Task {task_name} not found in the registry") from e
