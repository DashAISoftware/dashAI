"""normalize stored run parameters that scikit-learn rejects

Revision ID: 6ac09b35144b
Revises: c7d2e4f6a8b1
Create Date: 2026-12-21 10:00:00

The scikit-learn wrappers used to hide their parameters from scikit-learn, so
``fit`` validated nothing. Two of the old schema defaults were values
scikit-learn rejects, and runs trained with them:

- Decision tree classifier ``min_samples_split=1``. The schema now asks for at
  least 2, and the tree splits exactly as it did: scikit-learn builds it with
  ``max(min_samples_split, 2 * min_samples_leaf)``, which is never below 2.
- SVC ``degree`` as a float (``1.0``). The schema now asks for an integer, and
  libsvm truncated the float to an integer, so ``int(degree)`` gives the same
  kernel.

The wrappers now let scikit-learn validate, so a stored run with either value
would fail when trained again. This migration rewrites those values in
``run.parameters`` to the equivalent valid ones: the bare value and the
``fixed_value``, ``lower_bound`` and ``upper_bound`` of a search envelope, at
the top level of the model's parameters and in every nested ``{"component",
"params"}`` reference (the classifier of a bag-of-words model, also in the
form's ``params.comp`` shape).

Downgrade does nothing: the rewritten values were valid before this revision.
The model names are copied here, not imported, so this revision keeps its
meaning if a model changes later. The session package import applies the same
rules to the runs of an old package (``models/scikit_learn/legacy_parameters``),
and a test checks that the two agree.
"""

import json
from typing import Any, Sequence, Tuple, Union

import sqlalchemy as sa
from alembic import op

revision: str = "6ac09b35144b"
down_revision: Union[str, None] = "c7d2e4f6a8b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DECISION_TREE = "DecisionTreeClassifier"
SVC = "SVC"

#: The keys of a search envelope that hold a value of the parameter.
_ENVELOPE_VALUES = ("fixed_value", "lower_bound", "upper_bound")


def _load_json(raw: Any) -> Any:
    """Return a JSON value stored in a SQLite JSON column."""
    if isinstance(raw, (str, bytes, bytearray)):
        return json.loads(raw)
    return raw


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


_NORMALIZERS = {
    DECISION_TREE: ("min_samples_split", _min_samples_split),
    SVC: ("degree", _degree),
}


def _normalize_value(value: Any, normalize) -> Tuple[Any, bool]:
    """Normalize a bare value or each value of a search envelope."""
    if isinstance(value, dict):
        inner = value.get("properties") if len(value) == 1 else None
        target = inner if isinstance(inner, dict) else value
        changed = False
        for key in _ENVELOPE_VALUES:
            if key in target:
                new = normalize(target[key])
                if new != target[key] or type(new) is not type(target[key]):
                    target[key] = new
                    changed = True
        return value, changed
    new = normalize(value)
    return new, new != value or type(new) is not type(value)


def _normalize_params(model_name: Any, params: Any) -> bool:
    """Normalize one model's parameters in place."""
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


def normalized_run_parameters(model_name: Any, parameters: Any) -> Tuple[Any, bool]:
    """Return a run's parameters with the rejected values normalized.

    Parameters
    ----------
    model_name : Any
        The run's ``model_name``.
    parameters : Any
        The run's stored parameters.

    Returns
    -------
    Tuple[Any, bool]
        The parameters and whether a value changed.
    """
    if not isinstance(parameters, dict):
        return parameters, False
    changed = _normalize_params(model_name, parameters)
    return parameters, _normalize_refs(parameters) or changed


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, model_name, parameters FROM run")).all()
    for row_id, model_name, raw in rows:
        if raw is None:
            continue
        parameters, changed = normalized_run_parameters(model_name, _load_json(raw))
        if changed:
            bind.execute(
                sa.text("UPDATE run SET parameters = :parameters WHERE id = :id"),
                {"parameters": json.dumps(parameters), "id": row_id},
            )


def downgrade() -> None:
    pass
