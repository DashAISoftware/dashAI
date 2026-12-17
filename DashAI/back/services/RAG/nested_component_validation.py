"""Validation and defaults of the nested component references of RAG configurations.

Several services check the ``{component, params}`` references a component holds
(the language model and the prompt of an LLM-judged retriever, the model and
the prompt of a query transformer, the reranker of a transformer). They all
read the same thing from the schema: the component fields a component declares
(see :func:`~DashAI.back.models.RAG.nested_components.nested_component_fields`).
:class:`NestedComponentValidator` walks those fields once and checks or defaults
each reference through the strategy of its family, so the services keep only
the rules that are specific to them.
"""

from __future__ import annotations

from typing import Any

from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.nested_components import (
    nested_component_fields,
    strategy_for,
)
from DashAI.back.models.RAG.RAG_constants import COMPONENT_KEY, PARAMS_KEY


class NestedComponentValidator:
    """Checks and defaults the nested component fields of a component's params.

    Parameters
    ----------
    registry : ComponentRegistry
        Application component registry.
    """

    def __init__(self, registry: ComponentRegistry) -> None:
        self._registry = registry

    def validate_nested(
        self, component_class: type[Any], params: dict[str, Any], where: str
    ) -> None:
        """Validate every nested component field of a component's params.

        A required field must hold a component reference. An optional field may
        be ``None``, and a reference of an optional field is checked only when
        it is present.

        Parameters
        ----------
        component_class : type[Any]
            The registered class whose schema declares the nested fields.
        params : dict[str, Any]
            The component's params, read-only here.
        where : str
            Human-readable location of the params, used in error messages.

        Raises
        ------
        ValueError
            If a required reference is missing or malformed, names an
            unregistered component, is of the wrong family, or carries
            malformed params or template.
        """
        for field, spec in nested_component_fields(component_class.SCHEMA).items():
            # Looked up first so an unknown family fails even when the field is absent.
            strategy_for(spec.parent)
            value = params.get(field)
            if value is None and spec.optional:
                continue
            self._validate_reference(field, spec.parent, spec.optional, value, where)

    def apply_nested_defaults(
        self, component_class: type[Any], params: dict[str, Any], where: str
    ) -> None:
        """Fill the omitted params of every nested reference, under the caller's values.

        A reference that is absent, ``None`` or unregistered is left as it is:
        :meth:`validate_nested` reports it. A reference without params takes the
        family's defaults.

        Parameters
        ----------
        component_class : type[Any]
            The registered class whose schema declares the nested fields.
        params : dict[str, Any]
            The component's params, mutated in place: each nested reference is
            replaced by its completed copy.
        where : str
            Human-readable location of the params, used in error messages.

        Raises
        ------
        ValueError
            If a nested reference carries params that are not a dict.
        """
        for field, spec in nested_component_fields(component_class.SCHEMA).items():
            strategy = strategy_for(spec.parent)
            ref = params.get(field)
            if not isinstance(ref, dict):
                continue
            component = ref.get(COMPONENT_KEY)
            # An unregistered name is not an error here: validate_nested reports
            # it before the defaults are applied, so the reference is left as is.
            if not component or component not in self._registry:
                continue
            caller_params = self._caller_params(ref, f"{where}.{field}")
            ref[PARAMS_KEY] = strategy.apply_defaults(
                self._registry, component, caller_params
            )

    def _validate_reference(
        self,
        field: str,
        parent: str,
        optional: bool,
        value: Any,
        where: str,
    ) -> None:
        """Validate one nested reference: its shape, its class, then its family checks.

        Parameters
        ----------
        field : str
            The nested field the reference is declared in.
        parent : str
            The family the field declares.
        optional : bool
            Whether the field accepts ``None``; only used to word the error.
        value : Any
            The raw reference.
        where : str
            Human-readable location of the component's params.

        Raises
        ------
        ValueError
            If the reference is malformed, unregistered, of the wrong family or
            carries malformed params.
        """
        if not isinstance(value, dict) or COMPONENT_KEY not in value:
            if optional:
                raise ValueError(
                    f"'{field}' in '{where}' must be a component reference or null."
                )
            raise ValueError(
                f"'{field}' is required in '{where}' and must be a component reference."
            )
        component = value[COMPONENT_KEY]
        ref_where = f"{where}.{field}"
        if not isinstance(component, str):
            raise ValueError(
                f"'component' of '{ref_where}' must be a string, got "
                f"{type(component).__name__}."
            )
        strategy = strategy_for(parent)
        component_class = strategy.resolve_class(
            self._registry, component, f"'{ref_where}'"
        )
        params = value.get(PARAMS_KEY)
        if params is not None and not isinstance(params, dict):
            raise ValueError(
                f"'params' of '{ref_where}' must be a dict, "
                f"got {type(params).__name__}."
            )
        strategy.validate_params(component_class, params, ref_where)

    @staticmethod
    def _caller_params(ref: dict[str, Any], where: str) -> dict[str, Any]:
        """Return the params a reference carries, an absent one counting as empty.

        Parameters
        ----------
        ref : dict[str, Any]
            The nested reference.
        where : str
            Human-readable location of the reference, used in error messages.

        Returns
        -------
        dict[str, Any]
            The reference's params, or an empty dict when it omits them.

        Raises
        ------
        ValueError
            If the params are present but not a dict.
        """
        params = ref.get(PARAMS_KEY)
        if params is None:
            return {}
        if not isinstance(params, dict):
            raise ValueError(
                f"'params' of '{where}' must be a dict, got {type(params).__name__}."
            )
        return params
