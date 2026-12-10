import logging
from contextlib import nullcontext
from typing import TYPE_CHECKING, Any

from kink import inject
from sqlalchemy import exc

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import (
    GenerativeProcess,
    GenerativeSession,
    ProcessData,
)
from DashAI.back.dependencies.model_cache import (
    cache_key,
    get_model_cache,
    split_params,
    validated_generation_params,
)
from DashAI.back.job.base_job import BaseJob, JobError, _release_frames
from DashAI.back.job.generative_failure import cancel_process, fail_process
from DashAI.back.models.base_generative_model import BaseGenerativeModel
from DashAI.back.models.generation_cancel import (
    GenerationCancelledError,
    cancel_scope,
    raise_if_cancelled,
)
from DashAI.back.models.RAG.RAG_constants import (
    RAG_PROGRESS_STAGE_KEY,
    RAG_PROGRESS_STAGE_LOADING_MODEL,
)
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)
from DashAI.back.services.workflows import job_name_for
from DashAI.back.tasks.base_generative_task import BaseGenerativeTask

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

log = logging.getLogger(__name__)


class GenerativeJob(BaseJob):
    """GenerativeJob class to infer with generative models ."""

    USES_MODEL_CACHE = True

    @inject
    def set_status_as_delivered(
        self, session_factory: "sessionmaker" = lambda di: di["session_factory"]
    ) -> None:
        """Set the status of the job as delivered."""
        generative_process_id: int = self.kwargs["generative_process_id"]

        with session_factory() as db:
            process: GenerativeProcess = db.get(
                GenerativeProcess, generative_process_id
            )
            if not process:
                raise JobError(
                    f"Generative process {generative_process_id} does not exist in DB."
                )
            try:
                process.set_status_as_delivered()
                process.set_progress(None)
                db.commit()
            except exc.SQLAlchemyError as e:
                log.exception(e)
                raise JobError(
                    "Internal database error",
                ) from e

    @inject
    def set_status_as_error(
        self, session_factory: "sessionmaker" = lambda di: di["session_factory"]
    ) -> None:
        """Set the status of the job as error."""
        self._set_end_status(session_factory, cancelled=False)

    @inject
    def set_status_as_cancelled(
        self, session_factory: "sessionmaker" = lambda di: di["session_factory"]
    ) -> None:
        """Set the status of the job as cancelled."""
        self._set_end_status(session_factory, cancelled=True)

    def _set_end_status(self, session_factory: "sessionmaker", cancelled: bool) -> None:
        """Leave the process in error, or cancelled when the user cancelled it.

        Parameters
        ----------
        session_factory : sessionmaker
            Factory producing a SQLAlchemy session.
        cancelled : bool
            Whether the user cancelled the job.
        """
        generative_process_id: int = self.kwargs.get("generative_process_id")
        if generative_process_id is None:
            return

        with session_factory() as db:
            process: GenerativeProcess = db.get(
                GenerativeProcess, generative_process_id
            )
            if not process:
                return

            try:
                if cancelled:
                    process.set_status_as_cancelled()
                else:
                    process.set_status_as_error()
                process.set_progress(None)
                db.commit()
            except exc.SQLAlchemyError as e:
                log.exception(e)

    def stops_on_cancel(self) -> bool:
        """Tell whether a cancel lets this turn stop on its own.

        A text reply of a session this job runs itself stops at its next
        token, so its worker and the loaded model are kept. Other turns, such
        as RAG replies and images, have their worker killed.

        Returns
        -------
        bool
            True when the turn is a text reply this job generates itself.
        """
        from kink import di

        generative_process_id = self.kwargs.get("generative_process_id")
        if generative_process_id is None:
            return False
        component_registry = di["component_registry"]
        with di["session_factory"]() as db:
            process = db.get(GenerativeProcess, generative_process_id)
            if process is None:
                return False
            session = db.get(GenerativeSession, process.session_id)
            if session is None:
                return False
            workflow_name = session.workflow_name
            model_name = session.model_name
        if job_name_for(workflow_name) != type(self).__name__:
            return False
        if model_name not in component_registry:
            return False
        return issubclass(
            component_registry[model_name]["class"], TextToTextGenerationTaskModel
        )

    @inject
    def get_job_name(self) -> str:
        """Get a descriptive name for the job."""
        generative_process_id = self.kwargs.get("generative_process_id")
        if not generative_process_id:
            return "Generative Process"

        from kink import di

        session_factory = di["session_factory"]

        try:
            with session_factory() as db:
                process: GenerativeProcess = db.get(
                    GenerativeProcess, generative_process_id
                )
                if process:
                    session: GenerativeSession = db.get(
                        GenerativeSession, process.session_id
                    )
                    if session and session.name:
                        return f"Generate: {session.name}"
                    if session and session.model_name:
                        return f"Generate with {session.model_name}"
                    return f"Generative Process #{generative_process_id}"
        except Exception as e:
            log.exception(f"Error getting job name: {e}")

        return f"Generative Process #{generative_process_id}"

    @inject
    def run(
        self,
    ) -> None:
        import gc

        import torch
        from kink import di

        component_registry = di["component_registry"]
        cache = get_model_cache()
        session_factory = di["session_factory"]
        config = di["config"]

        # Resolve the workflow in a short-lived session and close it before
        # handing the turn over: the workflow's job opens its own sessions and
        # must not inherit a connection held open for the whole turn.
        workflow_job: BaseJob | None = None
        with session_factory() as db:
            process = db.get(
                GenerativeProcess, self.kwargs.get("generative_process_id")
            )
            if process is not None:
                session = db.get(GenerativeSession, process.session_id)
                if session is not None:
                    if session.workflow_name not in component_registry:
                        process.set_status_as_error()
                        db.commit()
                        raise JobError(
                            f"Workflow '{session.workflow_name}' is not registered."
                        )
                    job_name = job_name_for(session.workflow_name)
                    if job_name != type(self).__name__:
                        if job_name not in component_registry:
                            process.set_status_as_error()
                            db.commit()
                            raise JobError(f"Job '{job_name}' is not registered.")
                        job_class = component_registry[job_name]["class"]
                        workflow_job = job_class(**self.kwargs)
        stop_scope = (
            cancel_scope(self.cancel_requested)
            if workflow_job is None
            else nullcontext()
        )
        with get_model_cache().job_scope(), stop_scope:
            if workflow_job is not None:
                workflow_job.run()
                return

            model = None
            entry = None
            generative_process = None
            failure = None
            with session_factory() as db:
                try:
                    generative_process_id: int = self.kwargs["generative_process_id"]

                    try:
                        generative_process: GenerativeProcess = db.get(
                            GenerativeProcess, generative_process_id
                        )
                        if not generative_process:
                            raise JobError(
                                f"Generative process {generative_process_id} "
                                "not found in DB."
                            )
                    except Exception as e:
                        log.exception(e)
                        message = "Error retrieving generative process."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                    try:
                        generative_session: GenerativeSession = db.get(
                            GenerativeSession, generative_process.session_id
                        )
                        if not generative_session:
                            raise JobError(
                                f"Session {generative_process.session_id} "
                                "not found in DB."
                            )
                    except Exception as e:
                        log.exception(e)
                        message = "Error retrieving generative session."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                    try:
                        model_class = component_registry[generative_session.model_name][
                            "class"
                        ]
                        if (
                            getattr(model_class, "REQUIRES_DOWNLOAD", False)
                            and not model_class.is_downloaded()
                        ):
                            raise JobError(
                                f"Model {generative_session.model_name} "
                                "is not downloaded. Download it before use."
                            )
                        params = generative_session.parameters
                        if getattr(model_class, "CACHEABLE", False):
                            load_params, _ = split_params(model_class, params)
                            loading = False

                            def _report_loading() -> None:
                                nonlocal loading
                                loading = True
                                generative_process.set_progress(
                                    {
                                        RAG_PROGRESS_STAGE_KEY: (
                                            RAG_PROGRESS_STAGE_LOADING_MODEL
                                        )
                                    }
                                )
                                db.commit()

                            entry = cache.acquire(
                                "llm",
                                cache_key(model_class, load_params),
                                lambda: model_class(**params),
                                label=generative_session.model_name,
                                load_params=load_params,
                                on_miss=_report_loading,
                            )
                            if loading:
                                generative_process.set_progress(None)
                                db.commit()
                            model: BaseGenerativeModel = entry.obj
                            model.set_generation_params(
                                **validated_generation_params(model_class, params)
                            )
                        else:
                            cache.clear("non_cacheable_model", slot="llm")
                            model: BaseGenerativeModel = model_class(**params)
                    except JobError as e:
                        fail_process(db, generative_process, str(e))
                        raise
                    except Exception as e:
                        log.exception(e)
                        message = "Error instantiating model with given parameters."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                    input_data = generative_process.input

                    try:
                        task_class = component_registry[generative_session.task_name][
                            "class"
                        ]
                        task: BaseGenerativeTask = task_class()
                    except KeyError as e:
                        log.exception(e)
                        message = (
                            f"Task '{generative_session.task_name}' "
                            "not found in registry."
                        )
                        fail_process(db, generative_process, message)
                        raise JobError(message) from e
                    except Exception as e:
                        log.exception(e)
                        message = "Error instantiating task."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                    try:
                        use_history = getattr(task_class, "USE_HISTORY", False)
                        if use_history:
                            # Only the turns before this one: a retried turn keeps
                            # its place in the conversation (#969), so the turns
                            # that came after it are not its history.
                            history = []
                            for proc in (
                                db.query(GenerativeProcess)
                                .filter(
                                    GenerativeProcess.session_id
                                    == generative_session.id
                                )
                                .filter(GenerativeProcess.status == RunStatus.FINISHED)
                                .filter(GenerativeProcess.id < generative_process.id)
                                .order_by(GenerativeProcess.id)
                                .all()
                            ):
                                message = task.extract_message_from_output(proc.output)
                                if message is not None:
                                    history.append((proc.input[0].data, message))
                            input_data = task.prepare_for_task(
                                input_data,
                                history=history,
                            )
                        else:
                            input_data = task.prepare_for_task(input_data)
                    except Exception as e:
                        log.exception(e)
                        message = "Error preparing task with history."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                    raise_if_cancelled()

                    try:
                        generative_process.set_status_as_started()
                        db.commit()
                    except exc.SQLAlchemyError as e:
                        log.exception(e)
                        message = "Failed to update process status in database."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                    try:
                        result = model.generate_result(input_data)
                        output: Any = result.to_outputs()
                    except Exception as e:
                        log.exception(e)
                        message = "Error during model generation."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                    raise_if_cancelled()

                    try:
                        output: Any = task.process_output(
                            output, images_path=config["IMAGES_PATH"]
                        )
                        outputs_for_database = []
                        for o in output:
                            if not isinstance(o, tuple) or len(o) != 2:
                                raise JobError(
                                    (
                                        "Output from task must be a list of "
                                        "tuples (data, type)."
                                    )
                                )
                            output_data, output_type = o
                            process_data = ProcessData(
                                data=output_data,
                                data_type=output_type,
                                process_id=generative_process.id,
                                is_input=False,
                            )
                            outputs_for_database.append(process_data)

                        generative_process.generation_metadata = result.metadata()
                        db.add_all(outputs_for_database)
                        db.commit()

                        # Update the generative process with the output
                        db.refresh(generative_process)
                        generative_process.set_status_as_finished()
                        db.commit()
                    except Exception as e:
                        log.exception(e)
                        message = "Error processing and saving generation output."
                        fail_process(db, generative_process, message, e)
                        raise JobError(message) from e

                except GenerationCancelledError:
                    log.info("Generative process %s cancelled", generative_process_id)
                    try:
                        cancel_process(db, generative_process)
                    except Exception as error:
                        log.exception(error)
                        failure = JobError("Could not save the cancelled turn.")
                except BaseException as error:
                    failure = error

            # Cleanup runs here, after the except block, because while an exception
            # is propagating its traceback still references the model. gc.collect()
            # goes first so empty_cache() can hand the freed blocks back to CUDA.
            model = None
            entry = None
            result = None
            if failure is not None:
                _release_frames(failure)
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            if failure is not None:
                raise failure
