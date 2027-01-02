"""Unit that runs one exploration over the dataset in the context."""

import logging
from typing import TYPE_CHECKING, Any, Type

from DashAI.back.core.schema_fields import (
    BaseSchema,
    component_field,
    find_column_problems,
    int_field,
    missing_columns,
    schema_field,
    with_column_values,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.job.base_job import JobError
from DashAI.back.units.base_unit import BaseUnit
from DashAI.back.units.context import ExecutionContext

if TYPE_CHECKING:
    from DashAI.back.exploration.base_explorer import BaseExplorer

log = logging.getLogger(__name__)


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
    columns_spec = {}
    for name in dataset.column_names:
        spec = types[name].to_string() if name in types else {}
        # The dtype as get_columns_spec reports it: the format when the type
        # has one, such as a date's, and the storage dtype otherwise.
        columns_spec[name] = {
            "type": spec.get("type", ""),
            "dtype": spec.get("format") or spec.get("dtype") or "",
        }
    problems = find_column_problems(explorer_class.SCHEMA, parameters, columns_spec)
    if problems:
        problem = problems[0]
        # Choosing another column only helps when the column is gone: a column
        # whose type changed is still there, and its message names the types
        # the parameter takes.
        advice = (
            " Create the exploration again with a column the dataset has."
            if problem.kind == "absent"
            else ""
        )
        raise JobError(f"{problem.message}.{advice}")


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
        """The exploration's parameters, with its column fields as they validate.

        An exploration stored with an empty column, such as one saved before
        the API stored the column fields as they validate, reaches the
        explorer with None instead.
        """
        params = self.config["explorer"]["params"] or {}
        return with_column_values(self._resolve_explorer_class().SCHEMA, params)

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
            parameters = self.parameters

            try:
                explorer_instance = explorer_component_class(**parameters)
                assert isinstance(explorer_instance, BaseExplorer)
            except Exception as e:
                log.exception(e)
                raise JobError(
                    f"Error instancing the explorer {exploration_type}."
                ) from e

            _check_column_fields(
                explorer_component_class,
                explorer_info,
                parameters,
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
