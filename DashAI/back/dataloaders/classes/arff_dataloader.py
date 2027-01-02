"""DashAI ARFF Dataloader."""

import glob
import shutil
from typing import TYPE_CHECKING, Any, Dict

from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dataloaders.classes.dataloader import BaseDataLoader

if TYPE_CHECKING:
    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


def _date_type(date_format: str) -> str:
    """Return the DashAI type of a date attribute from its strptime format."""
    has_date = any(field in date_format for field in ("%Y", "%y", "%m", "%d"))
    has_time = any(field in date_format for field in ("%H", "%M", "%S"))
    if has_date and has_time:
        return "Timestamp"
    return "Date" if has_date else "Time"


class ARFFDataloaderSchema(BaseSchema):
    """Schema for ARFFDataLoader hyperparameters.

    ARFF files are self-describing; no parameters are required.
    """


class ARFFDataLoader(BaseDataLoader):
    """Data loader that ingests tabular data from ARFF files into DashAI datasets.

    Reads Weka ARFF files, dense or sparse, with numeric, nominal, string and
    date attributes, and converts the result into DashAI datasets. Handles
    multifile uploads via ZIP archives containing train/test/val split folders.
    """

    SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".arff", ".zip"})
    COMPATIBLE_COMPONENTS = ["TabularClassificationTask"]
    SCHEMA = ARFFDataloaderSchema
    SUPPORTS_NATIVE_TYPES: bool = True
    NATIVE_TYPE_MAPPING: Dict[str, Dict[str, Any]] = {
        "numeric": {"type": "Float", "dtype": "float64"},
        "nominal": {
            "type": "Categorical",
            "dtype": "string",
            "encoder": "one_hot",
        },
        "string": {"type": "Text", "dtype": "string", "encoding": "utf-8"},
        "date": {"type": "Timestamp", "dtype": "string"},
    }

    DESCRIPTION: str = MultilingualString(
        en=(
            "Data loader for tabular data in ARFF files "
            "(Weka Attribute-Relation File Format). "
            "ARFF files are self-describing and require no additional parameters."
        ),
        es=(
            "Cargador de datos para datos tabulares en archivos ARFF "
            "(formato Weka Attribute-Relation File Format). "
            "Los archivos ARFF son autodescriptivos y no requieren "
            "parámetros adicionales."
        ),
        pt=(
            "Carregador de dados para dados tabulares em arquivos ARFF "
            "(formato Weka Attribute-Relation File Format). "
            "Os arquivos ARFF são autodescritivos e não requerem "
            "parâmetros adicionais."
        ),
        de=(
            "Datenlader für tabellarische Daten in ARFF-Dateien "
            "(Weka Attribute-Relation File Format). "
            "ARFF-Dateien sind selbstbeschreibend und erfordern keine zusätzlichen "
            "Parameter."
        ),
        zh=(
            "ARFF文件（Weka属性关系文件格式）表格数据加载器。"
            "ARFF文件是自描述的，不需要额外参数。"
        ),
    )
    DISPLAY_NAME: str = MultilingualString(
        en="ARFF",
        es="ARFF",
        pt="ARFF",
        de="ARFF",
        zh="ARFF",
    )

    def _read_arff(self, filepath: str, n_rows: int | None = None):
        """Read an ARFF file with the attributes its header declares.

        Parameters
        ----------
        filepath : str
            Path to the ARFF file.
        n_rows : int | None
            Maximum rows to read, or None for all.

        Returns
        -------
        tuple of (pandas.DataFrame, list of ArffAttribute)
            The rows and the declared attributes.

        Raises
        ------
        datasets.builder.DatasetGenerationError
            If the file cannot be read, with the reason.
        """
        from datasets.builder import DatasetGenerationError

        from DashAI.back.dataloaders.classes.arff_reader import read_arff

        try:
            return read_arff(filepath, n_rows)
        except Exception as e:
            raise DatasetGenerationError(str(e)) from e

    def _read_arff_file(self, filepath: str, n_rows: int | None = None):
        """Read an ARFF file and return a pandas DataFrame.

        Parameters
        ----------
        filepath : str
            Path to the ARFF file.
        n_rows : int | None
            Maximum rows to read, or None for all.

        Returns
        -------
        pd.DataFrame
            Numeric attributes as float64, every other one as text, with
            missing values as null.
        """
        return self._read_arff(filepath, n_rows)[0]

    def extract_native_types(
        self,
        filepath_or_buffer: str,
        params: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Build the DashAI column-type map from the ARFF header itself.

        Converts each declared attribute kind (``numeric``, ``nominal``,
        ``string``, ``date``) into the same dict shape used by
        ``DashAIPtype.infer_types``. For ``nominal`` attributes the
        category list comes straight from the ARFF header (e.g.
        ``@attribute color {red, green, blue}``), no statistical guess.

        Parameters
        ----------
        filepath_or_buffer : str
            Path to a single ARFF file already on disk.
        params : Dict[str, Any]
            Unused (ARFF needs no parameters).

        Returns
        -------
        Dict[str, Dict[str, Any]]
            Column name -> DashAI type dict.
        """
        _, attributes = self._read_arff(filepath_or_buffer, n_rows=0)

        native_types: Dict[str, Dict[str, Any]] = {}
        for attribute in attributes:
            info = self.NATIVE_TYPE_MAPPING[attribute.kind].copy()
            if attribute.kind == "nominal":
                info["categories"] = attribute.categories
            elif attribute.kind == "date":
                info["type"] = _date_type(attribute.date_format)
                info["dtype"] = attribute.date_format

            info["inference_reason"] = {
                "source": "arff_metadata",
                "native_type": attribute.kind,
                "final_type": info["type"],
                "is_categorical": attribute.kind == "nominal",
            }

            native_types[attribute.name] = info

        return native_types

    def load_data(
        self,
        filepath_or_buffer: str,
        temp_path: str,
        params: Dict[str, Any],
        n_sample: int | None = None,
    ) -> "DashAIDataset":
        """Load uploaded ARFF files into a DatasetDict.

        Parameters
        ----------
        filepath_or_buffer : str
            Path or URL to an ARFF file or a ZIP archive with split folders.
        temp_path : str
            Temporary directory for file extraction.
        params : Dict[str, Any]
            Dataloader parameters (unused; ARFF is self-describing).
        n_sample : int | None
            Maximum rows to load, or None for all.

        Returns
        -------
        DashAIDataset
            Dataset with loaded data.
        """
        import pandas as pd
        from datasets import Dataset, DatasetDict

        from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset

        prepared_path = self.prepare_files(filepath_or_buffer, temp_path)

        if prepared_path[1] == "file":
            arff_df = self._read_arff_file(prepared_path[0], n_sample)
            dataset_dict = DatasetDict(
                {"train": Dataset.from_pandas(arff_df, preserve_index=False)}
            )
        else:
            train_files = glob.glob(prepared_path[0] + "/train/*")
            test_files = glob.glob(prepared_path[0] + "/test/*")
            val_files = glob.glob(prepared_path[0] + "/val/*") + glob.glob(
                prepared_path[0] + "/validation/*"
            )
            try:
                train_df = pd.concat(
                    [self._read_arff_file(f) for f in sorted(train_files)]
                )
                test_df = pd.concat(
                    [self._read_arff_file(f) for f in sorted(test_files)]
                )
                val_df = pd.concat([self._read_arff_file(f) for f in sorted(val_files)])
                if n_sample is not None:
                    train_df = train_df.head(n_sample)
                    test_df = test_df.head(n_sample)
                    val_df = val_df.head(n_sample)
                dataset_dict = DatasetDict(
                    {
                        "train": Dataset.from_pandas(train_df, preserve_index=False),
                        "test": Dataset.from_pandas(test_df, preserve_index=False),
                        "validation": Dataset.from_pandas(val_df, preserve_index=False),
                    }
                )
            finally:
                shutil.rmtree(prepared_path[0])
        return to_dashai_dataset(dataset_dict)

    def load_preview(
        self,
        filepath_or_buffer: str,
        params: Dict[str, Any],
        n_rows: int = 100,
    ):
        """Load a preview of the ARFF dataset.

        Parameters
        ----------
        filepath_or_buffer : str
            Path to the ARFF file.
        params : Dict[str, Any]
            Unused parameters.
        n_rows : int, optional
            Maximum rows to return. Default is 100.

        Returns
        -------
        pd.DataFrame
            Preview DataFrame.
        """
        return self._read_arff_file(filepath_or_buffer, n_rows)
