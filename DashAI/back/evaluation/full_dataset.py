"""Full dataset evaluation: no partitions, fitted and scored once on every row."""

from DashAI.back.core.enums.metrics import SplitEnum
from DashAI.back.core.schema_fields import (
    BaseSchema,
    component_field,
    none_type,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.evaluation.base_evaluation_strategy import BaseEvaluationStrategy


class FullDatasetEvaluationSchema(BaseSchema):
    """What a session that fits on every row chooses once, for all its runs.

    ``scaling`` is the column scaler fitted on every row of the session's
    features before any model sees them, or None to leave them as they are.
    The session stores it as its preprocessing, so every run of the session is
    fitted and scored in the same space, and a prediction is put in that space
    by the same fitted scaler.
    """

    scaling: schema_field(
        none_type(component_field(parent="ColumnScaler")),
        placeholder={"component": "StandardScaler", "params": {}},
        description=MultilingualString(
            en=(
                "How every input column is rescaled before the model sees it, "
                "fitted once on all the rows and shared by every run of the "
                "session. Models that measure distances are otherwise dominated "
                "by the column with the widest range. Choose null to leave the "
                "columns as they are."
            ),
            es=(
                "Cómo se reescala cada columna de entrada antes de que la vea el "
                "modelo. Se ajusta una vez con todas las filas y lo comparten "
                "todos los runs de la sesión. Si no, los modelos que miden "
                "distancias quedan dominados por la columna de mayor rango. Elige "
                "null para dejar las columnas como están."
            ),
            pt=(
                "Como cada coluna de entrada é reescalada antes de o modelo a "
                "ver. É ajustado uma vez com todas as linhas e compartilhado por "
                "todas as execuções da sessão. Caso contrário, os modelos que "
                "medem distâncias ficam dominados pela coluna de maior "
                "amplitude. Escolha null para deixar as colunas como estão."
            ),
            de=(
                "Wie jede Eingabespalte neu skaliert wird, bevor das Modell sie "
                "sieht. Einmal auf allen Zeilen angepasst und von allen Läufen "
                "der Sitzung geteilt. Sonst dominiert bei distanzbasierten "
                "Modellen die Spalte mit der größten Spannweite. Null wählen, um "
                "die Spalten unverändert zu lassen."
            ),
            zh=(
                "在模型使用前如何重新缩放每个输入列。在所有行上拟合一次，"
                "并由会话的所有运行共享。否则，基于距离的模型会被取值范围"
                "最大的列主导。选择 null 以保持列不变。"
            ),
        ),
        alias=MultilingualString(
            en="Scaling",
            es="Escalamiento",
            pt="Escalonamento",
            de="Skalierung",
            zh="缩放",
        ),
    )  # type: ignore


class FullDatasetEvaluationStrategy(BaseEvaluationStrategy):
    """Fit the model once on every row and score it on those same rows.

    For a task with no target, such as clustering, nothing can be held out:
    there is no y_true to compare a prediction against, and the metrics are
    internal ones computed from the features and the labels the model assigned
    them. So the dataset is not carved at all, and the run records a single
    ``FULL`` score per metric.

    A run carved this way is prepared by ``PrepareWithoutTargetUnit``, fitted
    by ``FitWithoutTargetUnit`` and scored by ``ScoreClustersUnit``. It takes no
    splitter and no hyperparameter search, since a search needs a held-out
    partition to be measured on.

    Only offered for tasks without a target. The session API enforces the
    pairing, which is what lets a run of this kind assume there is no target.

    Its one option is the session's scaling (``FullDatasetEvaluationSchema``).
    """

    SCHEMA = FullDatasetEvaluationSchema
    DERIVES_PREPROCESSING = True

    KIND: str = "full"
    SPLITTER_PARTITIONING = None
    SCORED_SPLITS: tuple = (SplitEnum.FULL,)

    DISPLAY_NAME = MultilingualString(
        en="Full Dataset",
        es="Conjunto Completo",
        pt="Conjunto Completo",
        de="Gesamter Datensatz",
        zh="全量数据",
    )
    DESCRIPTION = MultilingualString(
        en=(
            "The model is fitted once on the whole dataset and scored on those "
            "same rows. Nothing is held out, because a task without a target "
            "has nothing to compare predictions against."
        ),
        es=(
            "El modelo se ajusta una vez con el conjunto completo y se evalua "
            "con esas mismas filas. No se reserva nada, porque una tarea sin "
            "objetivo no tiene con que comparar las predicciones."
        ),
        pt=(
            "O modelo e ajustado uma vez com o conjunto completo e avaliado "
            "nessas mesmas linhas. Nada e reservado, porque uma tarefa sem alvo "
            "nao tem com o que comparar as previsoes."
        ),
        de=(
            "Das Modell wird einmal auf dem gesamten Datensatz angepasst und auf "
            "denselben Zeilen bewertet. Nichts wird zurueckgehalten, denn eine "
            "Aufgabe ohne Zielspalte hat nichts, womit Vorhersagen verglichen "
            "werden koennten."
        ),
        zh=(
            "模型在整个数据集上拟合一次，"
            "并在同样的行上评分。"
            "不保留任何数据，因为没有目标列的任务"
            "没有可与预测比较的对象。"
        ),
    )

    COMPATIBLE_COMPONENTS = ["ClusteringTask"]

    @classmethod
    def session_preprocessing(cls, params: dict, input_refs: list) -> list:
        """The scaling as one step over every input column, or no step.

        The task takes only numeric inputs, so every one of them is scaled.
        """
        scaling = params.get("scaling")
        if scaling is None:
            return []
        return [
            {
                "converter": scaling["component"],
                "params": scaling["params"],
                "scope": [ref.model_dump(mode="json") for ref in input_refs],
            }
        ]
