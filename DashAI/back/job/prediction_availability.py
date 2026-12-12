"""Whether a run can predict, and if not, why (CLUSTERING_CHANGES §8).

One answer, computed here and nowhere else, read by everything that offers or
makes a prediction: the runs API publishes it so the front shows or disables
the prediction tab, the prediction endpoints refuse a request before they
create its row, the prediction job keeps it as its last line, and the export
of a model package refuses a run that could not predict once exported.

A run cannot predict when:

- its task declares no column to write predictions to: a task without a
  target that does not predict, or a session with no output columns;
- its model only labels the rows it was fitted on (``predicts_new_rows``):
  density and hierarchical clustering models, which are never given an
  approximate assignment;
- it was trained, under a strategy that fits on the whole dataset, before
  such sessions stored their scaling: the scaling it used was applied inside
  training and never saved, so new rows cannot be put in the same space.

A task or a model missing from the registry is not judged here: the job
reports it, with the texts it always has.
"""

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

from DashAI.back.tasks.session_roles import (
    TaskUnavailableError,
    session_io,
    session_prediction_column,
    session_task,
)

#: The session has no output columns, though its task predicts its target.
NO_OUTPUT_COLUMNS = "no_output_columns"
#: The task declares no column to write predictions to.
TASK_DOES_NOT_PREDICT = "task_does_not_predict"
#: The model only labels the rows it was fitted on.
MODEL_CANNOT_ASSIGN_NEW_ROWS = "model_cannot_assign_new_rows"
#: The run was trained before its session stored the scaling it applied.
TRAINED_BEFORE_SESSION_SCALING = "trained_before_session_scaling"


@dataclass(frozen=True)
class PredictionAvailability:
    """Whether a run can predict, why not, and the column it writes.

    Attributes
    ----------
    available : bool
        Whether the run can be asked for a prediction.
    reason : str or None
        A code for why not, one of this module's constants; None when it can.
    detail : str or None
        The reason in words, as the API answers it; None when it can.
    column : str or None
        The column a prediction of the run is written to, when known.
    """

    available: bool
    reason: Optional[str] = None
    detail: Optional[str] = None
    column: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """The availability as the runs API serves it."""
        return asdict(self)


def prediction_availability(
    run: Any, model_session: Any, component_registry: Any
) -> PredictionAvailability:
    """Decide whether ``run`` can predict.

    Parameters
    ----------
    run : Run
        The run, as stored.
    model_session : ModelSession
        The run's session.
    component_registry : ComponentRegistry
        Registry to resolve the task, the model and the strategy by name.

    Returns
    -------
    PredictionAvailability
        The answer. Its ``column`` is set whenever the task is registered and
        declares one, available or not.
    """
    task_name = model_session.task_name
    try:
        task = session_task(task_name, component_registry)
    except TaskUnavailableError:
        return PredictionAvailability(available=True)
    task_class = type(task)
    column = session_prediction_column(
        model_session, task_class, session_io(model_session, task)
    )

    if column is None:
        if task_class.io_roles()["outputs"]:
            return PredictionAvailability(
                available=False,
                reason=NO_OUTPUT_COLUMNS,
                detail="Model session has no output columns configured",
            )
        return PredictionAvailability(
            available=False,
            reason=TASK_DOES_NOT_PREDICT,
            detail=f"{task_name} does not predict rows.",
        )

    if run.model_name in component_registry:
        model_class = component_registry[run.model_name]["class"]
        if not model_class.predicts_new_rows():
            return PredictionAvailability(
                available=False,
                reason=MODEL_CANNOT_ASSIGN_NEW_ROWS,
                detail=(
                    f"{run.model_name} only labels the rows it was fitted on, so "
                    "it cannot predict new ones."
                ),
                column=column,
            )

    if _trained_before_session_scaling(run, model_session, component_registry):
        return PredictionAvailability(
            available=False,
            reason=TRAINED_BEFORE_SESSION_SCALING,
            detail=(
                "This run was trained before its session stored its scaling, so "
                "the scaling it used was not saved and new rows cannot be put in "
                "the same space. Train it again to predict with it."
            ),
            column=column,
        )

    return PredictionAvailability(available=True, column=column)


def _trained_before_session_scaling(
    run: Any, model_session: Any, component_registry: Any
) -> bool:
    """Whether the run scaled its features inside training, unsaved.

    Only a run of a strategy that fits on the whole dataset (``KIND`` full)
    did: before sessions stored their scaling, its training standardised the
    features itself. ``Run.strategy_params`` is NULL exactly for the runs
    trained before; a run trained since records the options it used, also
    when it scaled nothing. Supervised runs trained before have NULL too and
    predict as they always did, so the strategy is checked first
    (CLUSTERING_CHANGES §4.1).
    """
    strategy_name = model_session.evaluation_strategy
    if strategy_name not in component_registry:
        return False
    strategy_class = component_registry[strategy_name]["class"]
    return getattr(strategy_class, "KIND", None) == "full" and (
        run.strategy_params is None
    )
