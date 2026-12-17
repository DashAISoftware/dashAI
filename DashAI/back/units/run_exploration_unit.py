"""Unit that runs one exploration over the dataset in the context."""

import logging
from typing import TYPE_CHECKING, Any, Type

from DashAI.back.core.schema_fields import (
    BaseSchema,
    column_problems,
    component_field,
    int_field,
    missing_columns,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.job.base_job import JobError
from DashAI.back.units.base_unit import BaseUnit
from DashAI.back.units.context import ExecutionContext

if TYPE_CHECKING:
    from DashAI.back.exploration.base_explorer import BaseExplorer

log = logging.getLogger(__name__)


def _target_column_name(
    explorer_class: Type["BaseExplorer"],
    explorer_info: Explorer,
    dataset: Any,
) -> str | None:
    """Resolve the target column an explorer runs with.

    Parameters
    ----------
    explorer_class : Type[BaseExplorer]
        The explorer class, whose ``TARGET_COLUMN`` declares the column.
    explorer_info : Explorer
        The explorer record, with the ``target`` the user set.
    dataset : Any
        The dataset the exploration runs on. Its columns are read only when
        there is a target to look for.

    Returns
    -------
    str | None
        The name of the target column, or None when the explorer takes none
        and when an optional one was not set.

    Raises
    ------
    JobError
        If the explorer requires a target and the record has none, which
        happens to explorations created before the explorer took it, or if
        the column is no longer in the dataset.
    """
    declared = explorer_class.TARGET_COLUMN
    if declared is None:
        return None
    target = explorer_info.target
    if target is None:
        if declared.required:
            raise JobError(
                f"This exploration has no '{declared.label.en}' column, which "
                f"explorer {explorer_info.exploration_type} requires: it was "
                "created before the explorer took that column apart from the "
                "selected columns. Create the exploration again to set it."
            )
        return None
    name = target.get("columnName")
    if name not in dataset.column_names:
        raise JobError(
            f"The target column '{name}' is no longer in the notebook's "
            "dataset. Create the exploration again with a column it has."
        )
    return name


def _column_label(explorer_class: Type["BaseExplorer"], name: str) -> str:
    """Name a column field as the form shows it, in English.

    Parameters
    ----------
    explorer_class : Type[BaseExplorer]
        The explorer class.
    name : str
        The column field.

    Returns
    -------
    str
        The field's English title, or its name when it has none.
    """
    extra = explorer_class.SCHEMA.model_fields[name].json_schema_extra or {}
    label = extra.get("display_name") if isinstance(extra, dict) else None
    return getattr(label, "en", None) or (label if isinstance(label, str) else name)


def _check_column_fields(
    explorer_class: Type["BaseExplorer"],
    explorer_info: Explorer,
    parameters: dict,
    dataset: Any,
) -> None:
    """Check the columns an exploration's parameters name before it runs.

    The API checked them when the exploration was created. This catches what
    changed since: a column a converter removed or retyped, and an
    exploration saved before its explorer asked for a column.

    Parameters
    ----------
    explorer_class : Type[BaseExplorer]
        The explorer class, whose schema declares the column fields.
    explorer_info : Explorer
        The explorer record, named in the messages.
    parameters : dict
        The parameters the exploration runs with.
    dataset : Any
        The dataset the exploration runs on.

    Raises
    ------
    JobError
        If a required column field has no column, which happens to
        explorations created before the explorer asked for it, or if a column
        is no longer in the dataset or no longer has an allowed type.
    """
    missing = missing_columns(explorer_class.SCHEMA, parameters)
    if missing:
        raise JobError(
            f"This exploration has no '{_column_label(explorer_class, missing[0])}'"
            f" column, which explorer {explorer_info.exploration_type} requires: "
            "it was created before the explorer asked for that column. Create "
            "the exploration again to choose it."
        )
    types = getattr(dataset, "types", None) or {}
    columns_spec = {
        name: {"type": types[name].to_string().get("type") if name in types else ""}
        for name in dataset.column_names
    }
    problems = column_problems(explorer_class.SCHEMA, parameters, columns_spec)
    if problems:
        raise JobError(
            f"{problems[0]}. Create the exploration again with a column the "
            "notebook's dataset has."
        )


class RunExplorationSchema(BaseSchema):
    explorer_id: schema_field(
        int_field(gt=0),
        placeholder=1,
        description=MultilingualString(
            en="Identifier of the exploration whose selected columns and "
            "display name the explorer component reads.",
            es="Identificador de la exploración cuyas columnas seleccionadas y "
            "nombre para mostrar lee el componente de exploración.",
            pt="Identificador da exploração cujas colunas selecionadas e nome "
            "de exibição o componente de exploração lê.",
            de="Kennung der Exploration, deren ausgewählte Spalten und "
            "Anzeigename die Explorer-Komponente liest.",
            zh="探索的标识符，探索组件从中读取所选列和显示名称。",
        ),
        alias=MultilingualString(
            en="Exploration",
            es="Exploración",
            pt="Exploração",
            de="Exploration",
            zh="探索",
        ),
    )  # type: ignore
    explorer: schema_field(
        component_field(parent="BaseExplorer"),
        placeholder={
            "component": "DescribeExplorer",
            "params": {"percentiles": "25, 50, 75", "include": "all", "exclude": None},
        },
        description=MultilingualString(
            en="Exploration to run, together with its own configuration.",
            es="Exploración a ejecutar, junto con su propia configuración.",
            pt="Exploração a executar, junto com a sua própria configuração.",
            de="Auszuführende Exploration samt ihrer eigenen Konfiguration.",
            zh="要运行的探索及其自身配置。",
        ),
        alias=MultilingualString(
            en="Explorer",
            es="Explorador",
            pt="Explorador",
            de="Explorer",
            zh="探索器",
        ),
    )  # type: ignore


class RunExplorationUnit(BaseUnit):
    """Instantiate an explorer component and run it over the dataset.

    Preparing the dataset and launching the exploration are one unit, not two:
    ``prepare_dataset`` is a hook on the explorer component itself
    (``BaseExplorer.prepare_dataset``), so it does not exist without an
    instantiated explorer. Splitting them would force the live explorer
    instance through the context, which is instance state wearing a context
    key's clothes.

    The unit re-reads the ``Explorer`` row because the component API takes it:
    ``prepare_dataset`` needs its ``columns`` and ``launch_exploration``
    receives the row itself. The read is strictly read-only — the row's status
    belongs to the job.

    The explorer instance is published alongside the result because saving is
    also a method on it (``save_notebook``). Handing over the same object,
    rather than letting the save unit build its own from the same
    configuration, is what keeps a stateful explorer working: ``CorrMatrix``
    and ``CovMatrix`` read ``self.plot`` while saving. Same shape as
    ``BuildModelUnit`` publishing ``model`` for ``SaveModelUnit``.
    """

    DISPLAY_NAME = MultilingualString(
        en="Run Exploration",
        es="Ejecutar Exploración",
        pt="Executar Exploração",
        de="Exploration ausführen",
        zh="运行探索",
    )

    SCHEMA = RunExplorationSchema

    PROVIDES = ("exploration_result", "explorer")
    REQUIRES = ("dataset",)

    def __init__(self, **config) -> None:
        super().__init__(**config)
        self._explorer_class = None

    @property
    def exploration_type(self) -> str:
        return self.config["explorer"]["component"]

    @property
    def parameters(self) -> dict:
        return self.config["explorer"]["params"]

    def _resolve_explorer_class(self) -> Type["BaseExplorer"]:
        """Resolve the explorer class from the registry, memoized on this unit.

        Memoized on the instance rather than in the shared context: a context
        can hold more than one exploration node, and a context-global cache key
        would make the second one silently reuse the first one's class.
        """
        if self._explorer_class is not None:
            return self._explorer_class

        from kink import di

        component_registry = di["component_registry"]
        exploration_type = self.exploration_type

        try:
            explorer_class = component_registry[exploration_type]["class"]
        except KeyError as e:
            log.exception(e)
            raise JobError(
                (f"Explorer {exploration_type} not found in the registry.")
            ) from e

        self._explorer_class = explorer_class
        return explorer_class

    def execute(self, ctx: ExecutionContext) -> None:
        from kink import di

        from DashAI.back.exploration.base_explorer import BaseExplorer

        session_factory = di["session_factory"]

        explorer_id = self.config["explorer_id"]
        exploration_type = self.exploration_type
        loaded_dataset = ctx.require("dataset")

        explorer_component_class = self._resolve_explorer_class()

        with session_factory() as db:
            explorer_info: Explorer = db.get(Explorer, explorer_id)
            if explorer_info is None:
                raise JobError(f"Explorer with id {explorer_id} not found.")

            try:
                explorer_instance = explorer_component_class(**self.parameters)
                assert isinstance(explorer_instance, BaseExplorer)
            except Exception as e:
                log.exception(e)
                raise JobError(
                    f"Error instancing the explorer {exploration_type}."
                ) from e

            _check_column_fields(
                explorer_component_class,
                explorer_info,
                self.parameters,
                loaded_dataset,
            )

            explorer_instance.declared_column = _target_column_name(
                explorer_component_class,
                explorer_info,
                loaded_dataset,
            )

            try:
                prepared_dataset = explorer_instance.prepare_dataset(
                    loaded_dataset, explorer_info.columns
                )
            except Exception as e:
                log.exception(e)
                raise JobError(
                    (
                        "Error preparing the dataset for the exploration "
                        f"{exploration_type}."
                    )
                ) from e

            try:
                result = explorer_instance.launch_exploration(
                    prepared_dataset, explorer_info
                )
            except (JobError, ValueError) as e:
                # The explorer's own complaint about the data it was given is
                # already written for the user. That holds for every explorer,
                # not only the clustering ones that brought the rule in: several
                # older ones raise ValueError from here too. The traceback still
                # goes to the log, as it does for the wrapped failures below.
                log.exception(e)
                raise JobError(str(e)) from e
            except Exception as e:
                log.exception(e)
                raise JobError(
                    f"Error launching the exploration {exploration_type}."
                ) from e

        ctx.put("exploration_result", result)
        ctx.put("explorer", explorer_instance)
