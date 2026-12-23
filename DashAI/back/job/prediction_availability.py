"""Whether a run can predict, and if not, why.

One answer, computed here and nowhere else, read by everything that offers or
makes a prediction: the runs API publishes it so the front shows or disables
the prediction tab, the prediction endpoints refuse a request before they
create its row, the prediction job keeps it as its last line, and the export
of a model package refuses a run that could not predict once exported.

A run cannot predict when:

- its task declares no column to write predictions to: a task without a
  target that does not predict, or a session with no output columns;
- its task cannot predict with its model (``BaseTask.can_predict_with``):
  clustering refuses the models that only label the rows they were fitted
  on, which are never given an approximate assignment;
- its session fits on the whole dataset and was stored before such sessions
  stored their scaling: its runs scale their features inside training and
  never save that scaling, so new rows cannot be put in the same space.
  Training the run again keeps it that way; a new session does not.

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
#: The task cannot predict with the run's model.
MODEL_CANNOT_PREDICT = "model_cannot_predict"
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
        if not task_class.can_predict_with(model_class):
            return PredictionAvailability(
                available=False,
                reason=MODEL_CANNOT_PREDICT,
                detail=task_class.cannot_predict_with_detail(run.model_name),
                column=column,
            )

    if _trained_before_session_scaling(run, model_session, component_registry):
        return PredictionAvailability(
            available=False,
            reason=TRAINED_BEFORE_SESSION_SCALING,
            detail=(
                "This run's session was created before sessions stored their "
                "scaling: its runs scale their features during training and do "
                "not save it, so new rows cannot be put in the same space. "
                "Create a new session to predict with this model."
            ),
            column=column,
        )

    return PredictionAvailability(available=True, column=column)


def _trained_before_session_scaling(
    run: Any, model_session: Any, component_registry: Any
) -> bool:
    """Whether the run scaled its features inside training, unsaved.

    Only a run of a strategy that fits on the whole dataset (``KIND`` full)
    does: before sessions stored their scaling, its training standardised the
    features itself, and the runs of a session stored back then still do,
    also when trained again (``run_strategy_params``). ``Run.strategy_params``
    is NULL for those runs: the ones trained before options existed and every
    run of a session stored before them. A run of a newer session records the
    options it used, also when it scaled nothing. Supervised runs trained
    before have NULL too and predict as they always did, so the strategy is
    checked first.
    """
    strategy_name = model_session.evaluation_strategy
    if strategy_name not in component_registry:
        return False
    strategy_class = component_registry[strategy_name]["class"]
    return getattr(strategy_class, "KIND", None) == "full" and (
        run.strategy_params is None
    )
