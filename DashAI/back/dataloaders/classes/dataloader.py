"""DashAI base class for dataloaders."""

import logging
from abc import abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Dict, Final

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.utils import MultilingualString

logger = logging.getLogger(__name__)

#: Names of the character encodings a text-based loader offers, shared by
#: every loader whose ``encoding`` field lists the same options.
ENCODING_LABELS: Dict[str, MultilingualString] = {
    "utf-8": MultilingualString(
        en="UTF-8", es="UTF-8", pt="UTF-8", de="UTF-8", zh="UTF-8"
    ),
    "latin1": MultilingualString(
        en="Latin-1 (Western European)",
        es="Latin-1 (Europa occidental)",
        pt="Latin-1 (Europa ocidental)",
        de="Latin-1 (westeuropäisch)",
        zh="Latin-1（西欧）",
    ),
    "cp1252": MultilingualString(
        en="Windows-1252 (Western European)",
        es="Windows-1252 (Europa occidental)",
        pt="Windows-1252 (Europa ocidental)",
        de="Windows-1252 (westeuropäisch)",
        zh="Windows-1252（西欧）",
    ),
    "iso-8859-1": MultilingualString(
        en="ISO-8859-1",
        es="ISO-8859-1",
        pt="ISO-8859-1",
        de="ISO-8859-1",
        zh="ISO-8859-1",
    ),
}

if TYPE_CHECKING:
    from pandas import DataFrame

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
    from DashAI.back.dataloaders.classes.dashai_document import DashAIDocument


class BaseDataLoader(ConfigObject):
    """Abstract class with base methods for DashAI dataloaders.

    Subclasses that handle self-describing formats (formats whose files carry
    explicit column-type metadata, e.g. ARFF, Parquet, Feather) may set
    ``SUPPORTS_NATIVE_TYPES = True`` and implement ``extract_native_types``
    to expose those native types directly, bypassing statistical type
    inference. Subclasses may also declare a ``NATIVE_TYPE_MAPPING`` class
    attribute as a convenient lookup from format-specific type names to
    DashAI type dicts (the same shape produced by ``DashAIPtype.infer_types``).
    """

    TYPE: Final[str] = "DataLoader"
    CATEGORY: ClassVar[MultilingualString] = MultilingualString(
        en="Dataset Loader",
        es="Cargador de Datasets",
        pt="Carregador de Datasets",
        de="Datensatzlader",
        zh="数据集加载器",
    )
    SUPPORTED_EXTENSIONS: frozenset[str] = frozenset()
    SUPPORTS_NATIVE_TYPES: bool = False
    NATIVE_TYPE_MAPPING: Dict[str, Dict[str, Any]] = {}
    DATA_KIND: ClassVar[str] = "dataset"

    @classmethod
    def get_metadata(cls) -> Dict[str, Any]:
        """Return the registry metadata the frontend reads.

        Returns
        -------
        Dict[str, Any]
            ``category``, ``supported_extensions``, ``tags`` (those extensions
            as upper case file formats), ``supports_native_types``,
            ``data_kinds``, the list of data kinds the loader produces, and
            ``requires_download`` with ``download_size_bytes`` for loaders
            that must download artifacts before use.
        """
        extensions = sorted(cls.SUPPORTED_EXTENSIONS)
        return {
            "category": cls.CATEGORY if cls.CATEGORY else "Dataset Loader",
            "supported_extensions": extensions,
            "tags": [extension.lstrip(".").upper() for extension in extensions],
            "supports_native_types": cls.SUPPORTS_NATIVE_TYPES,
            "data_kinds": [cls.DATA_KIND],
            "requires_download": bool(getattr(cls, "REQUIRES_DOWNLOAD", False)),
            "download_size_bytes": getattr(cls, "DOWNLOAD_SIZE_BYTES", None),
        }

    def extract_native_types(
        self,
        filepath_or_buffer: str,
        params: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]] | None:
        """Extract column types from the file's own metadata, if available.

        Default implementation returns ``None``, meaning the format does not
        carry native type info. Subclasses for self-describing formats
        override this and return one entry per column with the same dict
        shape produced by ``DashAIPtype.infer_types`` (keys: ``type``,
        ``dtype``, plus ``categories``/``encoder`` for ``Categorical``).

        Parameters
        ----------
        filepath_or_buffer : str
            Path to the file already prepared on disk (post-ZIP extraction).
        params : Dict[str, Any]
            Dataloader parameters, same dict that ``load_preview`` receives.

        Returns
        -------
        Dict[str, Dict[str, Any]] | None
            Column name -> DashAI type dict, or ``None`` if the format does
            not provide native types.
        """
        return None

    @abstractmethod
    def load_data(
        self,
        filepath_or_buffer: str,
        temp_path: str,
        params: Dict[str, Any],
        n_sample: int | None = False,
    ) -> "DashAIDataset":
        """Load data abstract method.

        Parameters
        ----------
        filepath_or_buffer : str
            An URL where the dataset is located or a FastAPI/Uvicorn uploaded file
            object.
        temp_path : str
            The temporary path where the files will be extracted and then uploaded.
        params : Dict[str, Any]
            Dict with the dataloader parameters.
        n_sample : int | None
            Indicates how many rows load from the dataset, all rows if null.

        Returns
        -------
        DashAIDataset
            A DashAI Dataset with the loaded data.
        """
        raise NotImplementedError

    def load_document(self, file_path: str, params: Dict[str, Any]) -> "DashAIDocument":
        """Parse one file into a document.

        Only loaders whose ``DATA_KIND`` is ``"document"`` implement it.

        Parameters
        ----------
        file_path : str
            Path of the file to parse.
        params : Dict[str, Any]
            Loader parameters.

        Returns
        -------
        DashAIDocument
            The parsed document, items in reading order.

        Raises
        ------
        NotImplementedError
            For dataset loaders.
        """
        raise NotImplementedError(
            f"{type(self).__name__} loads {self.DATA_KIND}s, not documents."
        )

    def load_preview(
        self,
        filepath_or_buffer: str,
        params: Dict[str, Any],
        n_rows: int = 10,
    ) -> "DataFrame":
        """
        Load a preview of the dataset using streaming.

        This is a default implementation that can be overridden by specific dataloaders
        for better performance.

        Parameters
        ----------
        filepath_or_buffer : str
            Path to the file or buffer to load.
        params : Dict[str, Any]
            Parameters for loading the data.
        n_rows : int, optional
            Number of rows to preview. Default is 10.

        Returns
        -------
        DataFrame
            A pandas DataFrame with the preview data.
        """
        raise NotImplementedError(
            "load_preview must be implemented by specific dataloader"
        )

    def prepare_files(self, file_path: str, temp_path: str) -> str:
        """Resolve a file path or URL into a local path suitable for loading.

        Downloads and extracts remote URLs via ``DownloadManager``, extracts
        ZIP archives to a temporary directory, or returns local file paths
        unchanged. The returned tuple distinguishes between directory results
        (multifile or extracted archives) and single-file results.

        Parameters
        ----------
        file_path : str
            Path to a local file, a ZIP archive, or an HTTP(S) URL.
        temp_path : str
            Temporary directory used for extraction of ZIP or URL downloads.

        Returns
        -------
        tuple of (str, str)
            ``(path, type_path)`` where ``type_path`` is ``"dir"`` for
            extracted archives/URLs or ``"file"`` for plain local files.
        """
        from datasets.download.download_manager import DownloadManager

        if file_path.startswith("http"):
            file_path = DownloadManager.download_and_extract(file_path, temp_path)
            return (file_path, "dir")

        if file_path.lower().endswith(".zip"):
            extracted_path = self.extract_files(
                file_path=file_path, temp_path=temp_path
            )
            return (extracted_path, "dir")

        else:
            return (file_path, "file")

    def extract_files(self, file_path: str, temp_path: str) -> str:
        """Extract a ZIP archive into a subdirectory of ``temp_path``.

        Parameters
        ----------
        file_path : str
            Path to the ZIP archive to extract.
        temp_path : str
            Base temporary directory; extraction target is
            ``<temp_path>/files/``.

        Returns
        -------
        str
            Path of the directory containing the extracted files
            (``<temp_path>/files/``).
        """
        import os
        import zipfile

        files_path = os.path.join(temp_path, "files")
        os.makedirs(files_path, exist_ok=True)
        with zipfile.ZipFile(file_path, "r") as zip_ref:
            zip_ref.extractall(files_path)
        return files_path


class DataKindMismatchError(ValueError):
    """Raised when a loader of one data kind is used where another is needed."""


def require_data_kind(loader_class: type, expected: str) -> None:
    """Check that a loader class produces the expected data kind.

    Parameters
    ----------
    loader_class : type
        A registered DataLoader class. Classes without ``DATA_KIND`` count as
        dataset loaders, which keeps older plugins working.
    expected : str
        ``"dataset"`` or ``"document"``.

    Raises
    ------
    DataKindMismatchError
        If the loader produces another data kind.
    """
    kind = getattr(loader_class, "DATA_KIND", "dataset")
    if kind != expected:
        raise DataKindMismatchError(
            f"{loader_class.__name__} loads {kind}s, not {expected}s."
        )
