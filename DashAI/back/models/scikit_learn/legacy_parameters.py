"""Old run parameters that scikit-learn rejects, as the equivalent valid ones.

Two old schema defaults were values scikit-learn rejects, and runs trained
with them while the wrappers hid their parameters from scikit-learn's check
(see ``library_params``):

- Decision tree classifier ``min_samples_split=1``. scikit-learn builds the
  tree with ``max(min_samples_split, 2 * min_samples_leaf)``, never below 2,
  so 2 splits exactly as 1 did.
- SVC ``degree`` as a float (``1.0``). libsvm truncated it to an integer, so
  ``int(degree)`` gives the same kernel.

Now that scikit-learn validates, a run holding either value fails when it is
trained again. Migration ``6ac09b35144b`` rewrites the stored runs, with its
own copy of these rules so it keeps its meaning if this module changes; the
session package import rewrites the runs of a package exported before it.
"""

import copy
from typing import Any, Tuple

#: The keys of a search envelope that hold a value of the parameter.
_ENVELOPE_VALUES = ("fixed_value", "lower_bound", "upper_bound")


def _min_samples_split(value: Any) -> Any:
    """An integer 1 as the 2 it always meant; anything else as it is.

    A float is a fraction of the samples, and 1.0 is a different value.
    """
    if type(value) is int and value == 1:
        return 2
    return value


def _degree(value: Any) -> Any:
    """A float degree as the integer libsvm truncated it to."""
    if isinstance(value, float):
        return int(value)
    return value


#: Integer fields that were a fraction of the samples, by model. A run stored
#: then keeps its fraction, which scikit-learn still takes.
_FORMER_FRACTIONS = {"GradientBoostingR": ("min_samples_split",)}


def is_former_fraction(model_name: str, key: str, upper_bound: Any) -> bool:
    """Whether a stored search is over a fraction the field no longer takes.

    Parameters
    ----------
    model_name : str
        The model the searched parameter belongs to.
    key : str
        The parameter's name.
    upper_bound : Any
        Where the stored interval ends. A fraction never went above 1.

    Returns
    -------
    bool
        True for an interval of fractions on one of those fields.
    """
    return (
        key in _FORMER_FRACTIONS.get(model_name, ())
        and isinstance(upper_bound, (int, float))
        and upper_bound <= 1
    )


_NORMALIZERS = {
    "DecisionTreeClassifier": ("min_samples_split", _min_samples_split),
    "SVC": ("degree", _degree),
}


def _changed(old: Any, new: Any) -> bool:
    return new != old or type(new) is not type(old)


def _normalize_value(value: Any, normalize) -> Tuple[Any, bool]:
    """Normalize a bare value or each value of a search envelope, in place."""
    if isinstance(value, dict):
        inner = value.get("properties") if len(value) == 1 else None
        target = inner if isinstance(inner, dict) else value
        changed = False
        for key in _ENVELOPE_VALUES:
            if key in target:
                new = normalize(target[key])
                if _changed(target[key], new):
                    target[key] = new
                    changed = True
        return value, changed
    new = normalize(value)
    return new, _changed(value, new)


def _normalize_params(model_name: Any, params: Any) -> bool:
    if model_name not in _NORMALIZERS or not isinstance(params, dict):
        return False
    key, normalize = _NORMALIZERS[model_name]
    if key not in params:
        return False
    params[key], changed = _normalize_value(params[key], normalize)
    return changed


def _normalize_refs(value: Any) -> bool:
    """Normalize every nested ``{"component", "params"}`` reference in place."""
    changed = False
    if isinstance(value, dict):
        if "component" in value:
            changed = _normalize_params(value.get("component"), value.get("params"))
        for item in value.values():
            changed = _normalize_refs(item) or changed
    elif isinstance(value, list):
        for item in value:
            changed = _normalize_refs(item) or changed
    return changed


def normalize_legacy_parameters(model_name: Any, parameters: Any) -> Tuple[Any, bool]:
    """A run's parameters with the old values scikit-learn rejects rewritten.

    Parameters
    ----------
    model_name : Any
        The run's model name.
    parameters : Any
        The run's parameters: bare values, search envelopes (their
        ``fixed_value`` and bounds are rewritten) and nested component
        references, in either of their shapes.

    Returns
    -------
    Tuple[Any, bool]
        A rewritten copy of the parameters (the given value itself when it is
        not a dict) and whether a value changed.
    """
    if not isinstance(parameters, dict):
        return parameters, False
    parameters = copy.deepcopy(parameters)
    changed = _normalize_params(model_name, parameters)
    return parameters, _normalize_refs(parameters) or changed
