"""Job that downloads a component's external artifacts."""

import logging
from contextlib import suppress

from kink import di

from DashAI.back.core.utils import MultilingualString
from DashAI.back.credentials.requirements import (
    credential_labels,
    missing_credentials,
)
from DashAI.back.job.base_job import BaseJob, JobError

log = logging.getLogger(__name__)


class ComponentDownloadJob(BaseJob):
    """Download the artifacts required by a downloadable component.

    Parameters
    ----------
    kwargs : dict
        Must contain ``component_name`` (the component class name).
    """

    DISPLAY_NAME = MultilingualString(
        en="Component Download",
        es="Descarga de Componente",
        pt="Download de Componente",
        de="Komponentendownload",
        zh="组件下载",
    )

    def set_status_as_delivered(self) -> None:
        """No dedicated DB entity; nothing to mark as delivered."""

    def set_status_as_error(self) -> None:
        """No dedicated DB entity; nothing to mark as error."""

    def on_cancel(self) -> None:
        """Remove the partial download of a cancelled or killed job.

        A partial download still looks downloaded to ``is_downloaded``, so it
        is deleted. Only a job that reached the consumer, which stamps its
        ``huey_id``, can have written anything, so a job cancelled while
        still queued returns early.
        """
        if not self.kwargs.get("huey_id"):
            return
        try:
            component_registry = di["component_registry"]
            component_registry[self.kwargs["component_name"]]["class"].delete()
        except Exception:
            log.exception("on_cancel cleanup failed for ComponentDownloadJob")

    def get_job_name(self) -> str:
        """Return a descriptive name for the job.

        Returns
        -------
        str
            A human-readable name including the component name.
        """
        return f"Download: {self.kwargs.get('component_name', 'component')}"

    def run(self) -> None:
        """Resolve the component and download its artifacts, reporting progress.

        A download that fails is deleted, because a partial download still
        looks downloaded to ``is_downloaded``.

        Raises
        ------
        JobError
            If the component is not registered, does not require a download or
            lacks a stored key for one of its required credentials.
        """
        component_registry = di["component_registry"]
        name = self.kwargs["component_name"]

        try:
            component_class = component_registry[name]["class"]
        except KeyError as e:
            raise JobError(f"Component {name} is not registered") from e

        if not getattr(component_class, "REQUIRES_DOWNLOAD", False):
            raise JobError(f"Component {name} does not require a download")

        missing = missing_credentials(component_class)
        if missing:
            raise JobError(
                f"{name} requires authenticating {credential_labels(missing)} "
                "before downloading. Add the key in Credentials and try again."
            )

        self.report_progress(0.0, "Starting download")
        try:
            component_class.download(self.report_progress)
        except Exception:
            with suppress(Exception):
                component_class.delete()
            raise
        self.report_progress(1.0, "Download complete")
