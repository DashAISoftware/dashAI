"""Base classes for DashAI dataset sources."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Final

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.utils import MultilingualString

SHORT_DESCRIPTION_LENGTH: Final[int] = 300


def shorten_description(text: str | None) -> str:
    """Cut a description to the length shown in a list of datasets.

    Parameters
    ----------
    text : str or None
        The description as the service sends it in a listing.

    Returns
    -------
    str
        The text in one line, with at most ``SHORT_DESCRIPTION_LENGTH``
        characters. Empty if there is no description.
    """
    line = " ".join((text or "").split())
    if len(line) <= SHORT_DESCRIPTION_LENGTH:
        return line
    cut = line[: SHORT_DESCRIPTION_LENGTH - 1]
    head, _, _ = cut.rpartition(" ")
    return (head if len(head) > SHORT_DESCRIPTION_LENGTH // 2 else cut) + "\u2026"


@dataclass
class DatasetEntry:
    """Represents a single dataset retrieved from an external source.

    Parameters
    ----------
    id : str
        Source specific unique identifier (e.g. ``"owner/name"`` for HuggingFace).
    name : str
        Human readable dataset name.
    description : str
        Description of the dataset: a short one in the entries of ``search()``,
        the full one in the entry of ``get_info()``. Empty if the service does
        not give it.
    tags : list[str]
        List of topic/task tags.
    size_bytes : int or None
        Total compressed size in bytes, or None if unknown.
    url : str
        Link to the dataset page on the source website.
    source : str
        Class name of the DatasetSource that produced this entry.
    rows, columns, classes : int or None, optional
        Size of the table and number of classes of its target. None if the
        service does not give the value or the dataset has none.
    license : str or None, optional
        Licence as the service names it. None if the answer does not bring it.
    version : str or None, optional
        Version as the service numbers it. None if the answer does not bring it.
    """

    id: str
    name: str
    description: str
    tags: list[str]
    size_bytes: int | None
    url: str
    source: str
    rows: int | None = None
    columns: int | None = None
    classes: int | None = None
    license: str | None = None
    version: str | None = None


@dataclass
class SearchPage:
    """Result of a paginated dataset search.

    Parameters
    ----------
    entries : list[DatasetEntry]
        Datasets returned by this page.
    next_cursor : str or None
        Opaque token to pass to the next ``search()`` call to get the following
        page.  ``None`` means there are no further results.
    """

    entries: list[DatasetEntry] = field(default_factory=list)
    next_cursor: str | None = None


class BaseDatasetSource(ConfigObject, ABC):
    """Abstract base class for all DashAI dataset sources.

    Subclasses connect to external dataset repositories (HuggingFace Hub,
    OpenML, Kaggle, etc.) and expose a uniform interface for searching,
    previewing, and downloading datasets.

    A page of ``search()`` costs one request to the service, and ``get_info()``
    costs one request about the dataset that the user opens. A listing never
    asks for its datasets one by one: what the service leaves out of the page
    stays empty until the dataset is opened.
    """

    TYPE: Final[str] = "DatasetSource"
    DISPLAY_NAME: Final = MultilingualString(en="", es="", zh="", pt="", de="")
    DESCRIPTION: Final = MultilingualString(en="", es="", zh="", pt="", de="")

    @abstractmethod
    def search(
        self,
        query: str,
        limit: int = 20,
        cursor: str | None = None,
        **filters: Any,
    ) -> SearchPage:
        """Return datasets matching a query string.

        Make a single request to the service. Fill the description of each
        entry with ``shorten_description()`` if that request brings one, and
        leave it empty otherwise.

        Parameters
        ----------
        query : str
            Free text search string.
        limit : int, optional
            Maximum number of results, by default 20.
        cursor : str or None, optional
            Opaque pagination token returned by the previous call.  Pass
            ``None`` (default) to fetch the first page.
        **filters : Any
            Source specific filter keyword arguments.

        Returns
        -------
        SearchPage
            Matching datasets and an optional cursor for the next page.

        Raises
        ------
        ConnectionError
            If the source could not be searched. Its message is shown to the
            user, so it must say what happened.
        """
        ...

    def get_info(self, dataset_id: str) -> DatasetEntry | None:
        """Return the details of the dataset that the user opened.

        Make a single request to the service and bring the full description.
        Leave empty what that request does not bring: the interface keeps the
        value of the listing. The default implementation returns None, and then
        the interface shows only what the listing brought.

        Parameters
        ----------
        dataset_id : str
            Source specific dataset identifier.

        Returns
        -------
        DatasetEntry or None
            Full metadata entry, or None if not available.
        """
        return None

    @abstractmethod
    def download_dataset(self, dataset_id: str, temp_path: str) -> str:
        """Download the full dataset to a local directory.

        Parameters
        ----------
        dataset_id : str
            Source specific dataset identifier.
        temp_path : str
            Local directory path to download into.

        Returns
        -------
        str
            Path to the downloaded file inside ``temp_path``.
        """
        ...
