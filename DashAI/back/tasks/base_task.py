from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    Final,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from starlette.datastructures import UploadFile

from DashAI.back.tasks.column_roles import ColumnRole, IOColumns
from DashAI.back.tasks.utils import get_bytes_with_type_filetype

if TYPE_CHECKING:
    from datasets import DatasetDict

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class BaseTask:
    """Base class for DashAI compatible tasks."""

    TYPE: Final[str] = "Task"
    REQUIRES_TARGET: bool = True

    PREDICTS_FORWARD_ONLY: bool = False

    #: How a trained model of this task is asked for predictions, which is
    #: what the prediction form reads to know what to ask for: ``"rows"`` to
    #: predict the rows of a dataset or typed by hand, ``"horizon"`` to
    #: forecast a number of steps past the end of the training data.
    PREDICTION_MODE: str = "rows"

    #: Whether every step of a session's preprocessing has to keep the rows
    #: it is given. A task that reads row order as time order, with its cuts
    #: counted in steps, cannot take a step that drops or adds rows: the cuts
    #: the session fitted on and the ones a run makes would stop matching.
    #: The estimated structure refuses such a step (``changes_rows``).
    PREPROCESSING_KEEPS_ROWS: bool = False

    #: Whether the roles that feed a model's inputs (``io_roles()["inputs"]``)
    #: need at least one column between them. Each role's own cardinality may
    #: allow none (a ``"n"`` cardinality starts at 0, and forecasting's
    #: exogenous variables are optional), but a model with no inputs at all
    #: has nothing to read. A task that really takes no input columns sets
    #: this to False.
    REQUIRES_INPUT_COLUMNS: bool = True

    #: The task's icon in the task list: the name of a Material UI icon, as a
    #: model declares its own.
    ICON: str = "Science"

    # The roles this task's columns can play. Left as None, the roles come
    # from the x/y short form of ``metadata`` (see ``_role_delegate``).
    COLUMN_ROLES: Optional[Tuple[ColumnRole, ...]] = None

    @property
    def schema(self) -> Dict[str, Any]:
        """Return optional task-specific configuration schema.

        Most modeling tasks do not need an additional schema beyond their
        metadata and compatible components, so the default is an empty mapping.
        Concrete tasks can override this property when they require extra
        task-level parameters.

        Returns
        -------
        Dict[str, Any]
            Task-specific schema, or an empty dictionary when not applicable.
        """
        return {}

    @classmethod
    def _role_delegate(cls) -> Optional[type]:
        """Decide, in this one place, who declares and translates the roles.

        - A task that declares ``COLUMN_ROLES`` wins: the roles are its own,
          the flat metadata is not read for them, and the task translates
          them itself (``io_roles``, ``io_columns`` and ``roles_from_io``).
        - A task that declares only the x/y short form (``inputs_types``
          beside ``outputs_types`` and their cardinalities) is handed to the
          x/y family, which reads that form as roles. This is how every
          built-in task, every test task and every plugin written before
          roles existed keep working unchanged.
        - A task that declares neither cannot be used: there is no way to
          know what its columns are for.

        Returns
        -------
        type or None
            The class whose methods declare and translate the roles, or
            ``None`` when the task does it itself.

        Raises
        ------
        NotImplementedError
            If the task declares neither roles nor the x/y short form.
        """
        if cls.COLUMN_ROLES is not None:
            return None
        metadata = getattr(cls, "metadata", None) or {}
        if "inputs_types" in metadata and "outputs_types" in metadata:
            from DashAI.back.tasks.xy_roles import XYRoles

            return XYRoles
        raise NotImplementedError(
            f"{cls.__name__} declares no column roles. Declare COLUMN_ROLES "
            "(and override io_roles, io_columns and roles_from_io), or the "
            "short form of a task that maps inputs to outputs: inputs_types, "
            "inputs_cardinality, outputs_types and outputs_cardinality in "
            "its metadata."
        )

    @classmethod
    def _own_translation_missing(cls) -> NotImplementedError:
        """The error for a task with its own roles but no translation."""
        return NotImplementedError(
            f"{cls.__name__} declares its own COLUMN_ROLES, so it has to say "
            "how they feed a model: override io_roles, io_columns and "
            "roles_from_io."
        )

    @classmethod
    def column_roles(cls) -> Tuple[ColumnRole, ...]:
        """The roles this task's columns can play, in the order it declares.

        Returns
        -------
        tuple of ColumnRole
            The declared roles.
        """
        delegate = cls._role_delegate()
        if delegate is None:
            return tuple(cls.COLUMN_ROLES)
        return delegate.column_roles(cls)

    @classmethod
    def io_roles(cls) -> Dict[str, List[str]]:
        """Which roles feed a model's inputs and which its outputs.

        Returns
        -------
        dict
            ``{"inputs": [role names], "outputs": [role names]}``.
        """
        delegate = cls._role_delegate()
        if delegate is None:
            raise cls._own_translation_missing()
        return delegate.io_roles(cls)

    def io_columns(self, roles: Mapping[str, Sequence]) -> IOColumns:
        """Translate a session's roles into a model's inputs and outputs.

        Parameters
        ----------
        roles : mapping
            Role name to the role's columns, as names or as column refs.

        Returns
        -------
        IOColumns
            The entries that feed the model as ``x`` and as ``y``.
        """
        delegate = self._role_delegate()
        if delegate is None:
            raise self._own_translation_missing()
        return delegate.io_columns(type(self), roles)

    def roles_from_io(
        self, input_columns: Sequence, output_columns: Sequence
    ) -> Dict[str, list]:
        """Translate a model's inputs and outputs back into roles.

        The units still hand tasks the columns as inputs and outputs, so
        ``validate_dataset_for_task`` reads them as roles through this.

        Parameters
        ----------
        input_columns, output_columns : sequence
            The columns fed to the model as ``x`` and as ``y``.

        Returns
        -------
        dict
            Role name to the role's columns.
        """
        delegate = self._role_delegate()
        if delegate is None:
            raise self._own_translation_missing()
        return delegate.roles_from_io(type(self), input_columns, output_columns)

    @staticmethod
    def _total_cardinality(roles: List[ColumnRole]) -> Any:
        """State a whole side's cardinality the way the flat contract did.

        A manual prediction checks the columns typed in against it
        (``inputs_cardinality``), with the value and the message it always
        had.

        Parameters
        ----------
        roles : list of ColumnRole
            The roles of one side.

        Returns
        -------
        int or str
            The exact total when every role is exact, otherwise ``"n"``.
        """
        if all(role.min == role.max for role in roles):
            return sum(role.min for role in roles)
        return "n"

    @classmethod
    def prediction_column(
        cls, input_columns: Sequence[str], output_columns: Sequence[str]
    ) -> Optional[str]:
        """The column a prediction of this task is written to.

        A task that predicts its target writes the prediction under the
        target's name, the first output column, which is the default. A task
        with no target that still predicts (clustering) declares its own. None
        means the task does not predict rows.

        Parameters
        ----------
        input_columns : sequence of str
            The dataset columns the prediction reads, so a declared name can
            stay clear of them.
        output_columns : sequence of str
            The session's output columns.

        Returns
        -------
        str or None
            The name of the predicted column, or None.
        """
        return output_columns[0] if output_columns else None

    @classmethod
    def prediction_column_type(cls) -> Optional[Dict[str, str]]:
        """The type the predicted column is saved with, when the task decides it.

        None, the default, keeps the type the training dataset gives the
        column: a classifier predicts the classes of its target. A task whose
        predictions are not of its target's type declares it, as the
        ``{"type", "dtype"}`` of a saved schema.

        Returns
        -------
        dict or None
            The declared type, or None to keep the training dataset's.
        """
        return None

    @classmethod
    def can_predict_with(cls, model_class: type) -> bool:
        """Whether a trained model of this class can predict for this task.

        The task decides, the same way it decides how to ask a model for its
        output (``model_output``): a model only implements the interfaces it
        supports. By default every model of the task predicts, which is what
        a supervised model is trained for. Read from the class, so whether a
        run can predict is known without loading it.

        Parameters
        ----------
        model_class : type
            The class of the run's model.

        Returns
        -------
        bool
            True.
        """
        return True

    @classmethod
    def cannot_predict_with_detail(cls, model_name: str) -> str:
        """Why a model refused by ``can_predict_with`` cannot predict, in words.

        Parameters
        ----------
        model_name : str
            The name of the run's model.

        Returns
        -------
        str
            The reason, as the API answers it.
        """
        return f"{model_name} cannot predict for {cls.__name__}."

    def model_output(self, model: Any, x: "DashAIDataset") -> Any:
        """Ask a trained model for its raw output on prepared rows.

        Most models predict through ``predict``. A task whose models answer
        through another method (clustering assigns rows to clusters) names it
        here, so the prediction units never ask a model by its kind.

        Parameters
        ----------
        model : BaseModel
            The trained model.
        x : DashAIDataset
            The rows, narrowed to the model's input columns.

        Returns
        -------
        Any
            The model's raw output, which ``process_predictions`` decodes.
        """
        return model.predict(x)

    @classmethod
    def get_metadata(cls) -> Dict[str, Any]:
        """Return serialisable metadata for the current task.

        ``"column_roles"`` lists the roles, ``"io_roles"`` which of them feed
        a model's inputs and outputs, ``"prediction_mode"`` how a trained
        model is asked for predictions, ``"takes_preprocessing"`` whether a
        session may preprocess its columns (:meth:`takes_preprocessing`),
        ``"requires_input_columns"`` whether the input roles need a column
        between them (:attr:`REQUIRES_INPUT_COLUMNS`) and ``"icon"`` how the
        task list shows it. The flat view of the x/y short form
        (``inputs_types`` and the three keys beside it) is no longer emitted:
        its last reader moved to the roles. A task still declares it, as the
        short form of its roles (``XYRoles``).

        Parameters
        ----------
        cls : type
            The task class (injected automatically by Python for classmethods).

        Returns
        -------
        Dict[str, Any]
            Dictionary with keys ``"column_roles"``, ``"io_roles"``,
            ``"prediction_mode"``, ``"requires_target"``,
            ``"takes_preprocessing"``, ``"requires_input_columns"`` and
            ``"icon"``.
        """
        return {
            "column_roles": [role.to_metadata() for role in cls.column_roles()],
            "io_roles": cls.io_roles(),
            "prediction_mode": cls.PREDICTION_MODE,
            "requires_target": cls.REQUIRES_TARGET,
            "takes_preprocessing": cls.takes_preprocessing(),
            "requires_input_columns": cls.REQUIRES_INPUT_COLUMNS,
            "icon": cls.ICON,
        }

    @classmethod
    def takes_preprocessing(cls) -> bool:
        """Whether a session of this task may preprocess its columns.

        Session preprocessing transforms the columns of the roles that allow
        it, so a task none of whose roles can be transformed has nothing for
        the steps to feed. The session API refuses its steps, and the wizard
        does not offer them.

        Returns
        -------
        bool
            True when at least one role is transformable.
        """
        return any(role.transformable for role in cls.column_roles())

    @classmethod
    def inputs_cardinality(cls) -> Any:
        """How many columns a model of this task reads, as the roles say.

        Returns
        -------
        int or str
            The exact total when every input role is exact, otherwise ``"n"``.
        """
        by_name = {role.name: role for role in cls.column_roles()}
        inputs = [by_name[name] for name in cls.io_roles()["inputs"] if name in by_name]
        return cls._total_cardinality(inputs)

    @staticmethod
    def _role_noun(role_name: str, sides: Dict[str, List[str]]) -> str:
        """What an error message calls a role's columns.

        Columns that feed a model are its input or output columns; any other
        role is named after itself.
        """
        if role_name in sides["inputs"]:
            return "input"
        if role_name in sides["outputs"]:
            return "output"
        return role_name

    def check_role_names(self, roles: Mapping[str, Any]) -> None:
        """Refuse columns for a role this task does not declare.

        A role given no columns asks for nothing, so it passes whatever its
        name: a session never stores an empty role.

        Raises
        ------
        ValueError
            Naming the first undeclared role given columns and the task's
            roles.
        """
        names = [role.name for role in self.column_roles()]
        for name, columns in roles.items():
            if columns and name not in names:
                raise ValueError(
                    f"{type(self).__name__} has no column role {name!r}. Its "
                    f"roles are: {', '.join(names)}."
                )

    def _declared_role(self, role_name: str) -> ColumnRole:
        for role in self.column_roles():
            if role.name == role_name:
                return role
        raise ValueError(f"{type(self).__name__} has no column role {role_name!r}.")

    def validate_role(
        self, role_name: str, columns: Sequence[str], types: Mapping[str, Any]
    ) -> None:
        """Check one role's columns against its types and cardinality.

        Parameters
        ----------
        role_name : str
            A declared role.
        columns : sequence of str
            The names of the role's columns.
        types : mapping
            The dataset's column types, keyed by column name.

        Raises
        ------
        TypeError
            If a column's type is not one the role accepts.
        ValueError
            If the role gets a number of columns outside its cardinality.
        """
        role = self._declared_role(role_name)
        noun = self._role_noun(role.name, self.io_roles())
        for column in columns:
            column_type = types[column]
            if not isinstance(column_type, role.types):
                raise TypeError(
                    f"{column_type} is not an allowed type for {noun} columns."
                )
        if not role.admits(len(columns)):
            raise ValueError(
                f"{noun.capitalize()} cardinality ({len(columns)}) does not "
                f"match task cardinality ({role.cardinality_text()})"
            )

    def validate_estimated_role(
        self, role_name: str, columns: Sequence[Tuple[Optional[str], Optional[int]]]
    ) -> None:
        """Check one role against the columns a preprocessing chain will give it.

        Before the chain is fitted, its estimated structure only names the
        type of each output and may not know how many columns a block holds.

        Parameters
        ----------
        role_name : str
            A declared role.
        columns : sequence of (type name, count)
            One entry per estimated output: the name of its type, or None when
            unknown, and how many columns it holds, or None when unknown. An
            unknown count is taken as at least one, and only the role's
            minimum is checked then.

        Raises
        ------
        TypeError
            If an output's type is not one the role accepts.
        ValueError
            If the role gets a number of columns outside its cardinality.
        """
        role = self._declared_role(role_name)
        noun = self._role_noun(role.name, self.io_roles())
        for column_type, _ in columns:
            if not role.accepts_type_name(column_type):
                raise TypeError(
                    f"{column_type} is not an allowed type for {noun} columns."
                )
        known = sum(count for _, count in columns if count is not None)
        unknown = sum(1 for _, count in columns if count is None)
        fits = known + unknown >= role.min if unknown else role.admits(known)
        if not fits:
            raise ValueError(
                f"{noun.capitalize()} cardinality ({known + unknown}) does not "
                f"match task cardinality ({role.cardinality_text()})"
            )

    def validate_roles(
        self, roles: Mapping[str, Sequence[str]], types: Mapping[str, Any]
    ) -> None:
        """Check a session's columns, role by role, against the declaration.

        Columns for a role the task does not declare are refused first; then
        the declared roles are checked in the order the task declares them. A
        role the mapping leaves out counts as given no columns.

        Parameters
        ----------
        roles : mapping
            Role name to the names of the role's columns.
        types : mapping
            The dataset's column types, keyed by column name.

        Raises
        ------
        ValueError
            If a role the task does not declare is given columns, or a role
            gets a number of columns outside its cardinality.
        TypeError
            If a column's type is not one its role accepts.
        """
        self.check_role_names(roles)
        for role in self.column_roles():
            self.validate_role(role.name, list(roles.get(role.name) or []), types)

    def validate_inputs_given(self, roles: Mapping[str, Sequence]) -> None:
        """Check that the input roles, together, get at least one column.

        It needs a session's whole selection, converter outputs included, so
        it is not part of :meth:`validate_roles`: jobs call that one with the
        original columns only, before the converters that produce the rest
        have run, and a session fed only by converter outputs would look
        empty there.

        Parameters
        ----------
        roles : mapping
            Role name to the role's columns, as names or as column refs. A
            role the mapping leaves out counts as given no columns.

        Raises
        ------
        ValueError
            If the task requires input columns and none of its input roles
            gets one.
        """
        if not self.REQUIRES_INPUT_COLUMNS:
            return
        inputs = self.io_roles()["inputs"]
        if not inputs or any(roles.get(name) for name in inputs):
            return
        raise ValueError(
            f"{type(self).__name__} needs at least one input column: give one "
            f"to {' or '.join(inputs)}."
        )

    def validate_dataset_for_task(
        self,
        dataset: "DashAIDataset",
        dataset_name: str,
        input_columns: List[str],
        output_columns: List[str] | None,
    ) -> None:
        """Validate a dataset for the current task.

        The columns arrive as a model's inputs and outputs, the way the units
        hand them over, and are checked as the roles they came from.

        Parameters
        ----------
        dataset : DashAIDataset
            Dataset to be validated
        dataset_name : str
            Dataset name
        input_columns : list of str
            Names of the columns selected as inputs.
        output_columns : list of str
            Names of the columns selected as outputs.
        """
        roles = self.roles_from_io(input_columns, output_columns or [])
        self.validate_roles(roles, dataset._types)

    def prepare_for_task(
        self,
        dataset: Union["DatasetDict", "DashAIDataset"],
        input_columns: List[str],
        output_columns: List[str] | None = None,
    ) -> "DashAIDataset":
        """Prepare and validate a dataset for this task.

        Ensures the dataset is a ``DashAIDataset`` instance, then validates
        that the selected input and output columns match the types and
        cardinality declared in :attr:`metadata`.

        Parameters
        ----------
        dataset : DatasetDict or DashAIDataset
            The dataset to prepare. If a ``DatasetDict`` is supplied it is
            converted to ``DashAIDataset`` automatically.
        input_columns : list of str
            Names of columns to use as model inputs.
        output_columns : list of str, optional
            Names of columns to use as model outputs/targets. Tasks without
            targets, such as clustering, can omit this argument.

        Returns
        -------
        DashAIDataset
            The validated dataset, ready to be passed to a model.

        Raises
        ------
        TypeError
            If any input or output column has a type not allowed by this task.
        ValueError
            If the number of input or output columns violates the task's
            cardinality constraints.
        """
        from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset

        dashai_dataset = to_dashai_dataset(dataset)
        output_columns = output_columns or []
        self.validate_dataset_for_task(
            dashai_dataset,
            dataset_name=getattr(dashai_dataset, "name", "dataset"),
            input_columns=input_columns,
            output_columns=output_columns,
        )
        return dashai_dataset

    def _validate_and_normalize_value(
        self,
        value: Any,
        column_spec: Dict[str, Any],
        column_name: str,
        row_idx: int,
    ) -> Any:
        """Validate and normalize a value against expected column specification.

        Parameters
        ----------
        value : Any
            Value to validate
        column_spec : Dict[str, Any]
            Column specification with 'type', 'dtype', 'categories', etc.
        column_name : str
            Name of the column being validated
        row_idx : int
            Index of the row being validated

        Returns
        -------
        Any
            Normalized value, or None for a missing cell (None or NaN).

        Raises
        ------
        ValueError
            If categorical value is not in allowed categories
        TypeError
            If value doesn't match expected type
        """
        import numpy as np

        # A missing cell is not a wrong type: a session may impute it, and a
        # model that cannot handle it is reported by the prediction step,
        # which names the rows and columns.
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return None

        col_type = column_spec.get("type")
        dtype = column_spec.get("dtype")

        if col_type == "Categorical":
            categories = column_spec.get("categories", [])

            if dtype and dtype.startswith("int"):
                if isinstance(value, bool):
                    raise TypeError(
                        f"Row {row_idx}, column '{column_name}': "
                        f"Boolean cannot be converted to integer categorical"
                    )
                try:
                    normalized_value = int(float(value))
                except (TypeError, ValueError) as e:
                    raise TypeError(
                        f"Row {row_idx}, column '{column_name}': "
                        f"Cannot convert '{value}' to integer categorical"
                    ) from e

            elif dtype and dtype.startswith("float"):
                if isinstance(value, bool):
                    raise TypeError(
                        f"Row {row_idx}, column '{column_name}': "
                        f"Boolean cannot be converted to decimal categorical"
                    )
                try:
                    normalized_value = float(value)
                except (TypeError, ValueError) as e:
                    raise TypeError(
                        f"Row {row_idx}, column '{column_name}': "
                        f"Cannot convert '{value}' to decimal categorical"
                    ) from e

            elif dtype == "bool":
                if isinstance(value, bool):
                    normalized_value = value
                elif isinstance(value, str):
                    if value.lower() in ("true", "1", "yes"):
                        normalized_value = True
                    elif value.lower() in ("false", "0", "no"):
                        normalized_value = False
                    else:
                        raise ValueError(
                            f"Row {row_idx}, column '{column_name}': "
                            f"Cannot convert '{value}' to boolean"
                        )
                else:
                    raise TypeError(
                        f"Row {row_idx}, column '{column_name}': "
                        f"Expected boolean categorical, got {type(value).__name__}"
                    )

            else:
                # String categorical
                normalized_value = str(value)

            if str(normalized_value) not in [str(cat) for cat in categories]:
                raise ValueError(
                    f"Row {row_idx}, column '{column_name}': "
                    f"Value '{value}' is not valid. "
                    f"Allowed: {categories}"
                )

            return normalized_value

        if col_type == "Float":
            if isinstance(value, bool):
                raise TypeError(
                    f"Row {row_idx}, column '{column_name}': "
                    f"Boolean cannot be converted to Decimal"
                )
            try:
                return float(value)
            except (TypeError, ValueError) as e:
                raise TypeError(
                    f"Row {row_idx}, column '{column_name}': "
                    f"Cannot convert '{value}' to Decimal"
                ) from e

        if col_type == "Integer":
            if isinstance(value, bool):
                raise TypeError(
                    f"Row {row_idx}, column '{column_name}': "
                    f"Boolean cannot be converted to Integer"
                )
            try:
                int_val = int(value)
                if isinstance(value, float) and not np.isclose(value, int_val):
                    raise TypeError(
                        f"Row {row_idx}, column '{column_name}': "
                        f"Value '{value}' has decimals, cannot convert to Integer"
                    )
                return int_val
            except (TypeError, ValueError) as e:
                raise TypeError(
                    f"Row {row_idx}, column '{column_name}': "
                    f"Cannot convert '{value}' to Integer"
                ) from e

        if col_type == "Text":
            return str(value)

        # Unknown type
        return value

    def process_manual_input(
        self, manual_input: List[dict], dataset_path: str
    ) -> "DashAIDataset":
        """Process manual input data into a DashAIDataset with type validation.

        Parameters
        ----------
        manual_input : List[dict]
            List of dictionaries representing manual input data.
        dataset_path : str
            Path to the training dataset (used to get column specs for validation)

        Returns
        -------
        DashAIDataset
            Processed DashAIDataset from manual input.

        Raises
        ------
        ValueError
            If input cardinality doesn't match or categorical value is invalid
        TypeError
            If input types don't match expected types
        """
        from pandas import DataFrame

        from DashAI.back.dataloaders.classes.dashai_dataset import (
            get_columns_spec,
            to_dashai_dataset,
            transform_dataset_with_schema,
        )

        columns_spec = get_columns_spec(dataset_path)
        inputs_cardinality = self.inputs_cardinality()

        if inputs_cardinality != "n" and len(manual_input[0]) != inputs_cardinality:
            raise ValueError(
                f"Input cardinality ({len(manual_input[0])}) does not "
                f"match task cardinality ({inputs_cardinality})"
            )

        mapped_inputs = []
        for row_idx, input_dict in enumerate(manual_input):
            row = {}
            for col_name, value in input_dict.items():
                column_spec = columns_spec.get(col_name)
                if not column_spec:
                    raise ValueError(
                        f"Column '{col_name}' not found in training dataset"
                    )

                # File case (image, audio, video, etc.)
                if isinstance(value, UploadFile):
                    file_bytes = value.file.read()
                    data, detected_type = get_bytes_with_type_filetype(file_bytes)
                    expected_type = column_spec.get("type", "")
                    if detected_type.lower() != expected_type.lower():
                        raise TypeError(
                            f"Row {row_idx}, column '{col_name}': "
                            f"File type '{detected_type}' doesn't match "
                            f"expected type '{expected_type}'"
                        )
                    if detected_type == "image":
                        # Store in the same struct format used by the image dataloader
                        # so DashAIDataset.__getitem__ can wrap it in DashAIImage.
                        fname = getattr(value, "filename", None) or ""
                        row[col_name] = {"bytes": data, "path": fname}
                    else:
                        row[col_name] = data

                # File saved to disk by job queue
                elif isinstance(value, dict) and "__image_file__" in value:
                    file_path_on_disk = value["__image_file__"]
                    with open(file_path_on_disk, "rb") as f:
                        file_bytes = f.read()
                    data, detected_type = get_bytes_with_type_filetype(file_bytes)
                    expected_type = column_spec.get("type", "")
                    if detected_type.lower() != expected_type.lower():
                        raise TypeError(
                            f"Row {row_idx}, column '{col_name}': "
                            f"File type '{detected_type}' doesn't match "
                            f"expected type '{expected_type}'"
                        )
                    if detected_type == "image":
                        import os

                        row[col_name] = {
                            "bytes": data,
                            "path": os.path.basename(file_path_on_disk),
                        }
                    else:
                        row[col_name] = data

                # Primitive value
                else:
                    normalized_value = self._validate_and_normalize_value(
                        value, column_spec, col_name, row_idx
                    )
                    row[col_name] = normalized_value

            mapped_inputs.append(row)

        # Convert to DataFrame first
        mapped_inputs_df = DataFrame(mapped_inputs)

        # Convert to DashAIDataset and apply schema transformation
        # This ensures categorical encoding is applied
        dashai_dataset = to_dashai_dataset(mapped_inputs_df)
        dashai_dataset = transform_dataset_with_schema(dashai_dataset, columns_spec)

        return dashai_dataset
