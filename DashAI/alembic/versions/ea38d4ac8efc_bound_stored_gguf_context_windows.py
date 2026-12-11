"""bound stored GGUF context windows by each checkpoint's native window

Revision ID: ea38d4ac8efc
Revises: 0aa5ec15b699
Create Date: 2026-12-11 09:00:00

Every GGUF text-generation checkpoint used to accept a context window of up to
131072 tokens. Each family's schema now caps ``context_window`` and
``max_tokens`` at its native window, so a stored configuration above it no
longer validates and the session fails before it generates anything.

RAG sessions created on 0.11.0 hit this: the backend stored a 10000-token
context window for every generation model, above SmolLM2's 8192. This
migration lowers each stored ``context_window`` and ``max_tokens`` above the
checkpoint's native window to that window, in the session parameters: the
flat parameters of a chat session and every nested ``{"component",
"params"}`` reference of a RAG session (generation model, query
transformation LLM, agentic retriever LLM).

The parameter history and the ``rag_generation_model`` rows are left as they
are. They record past turns, and the next turn stores the bounded
configuration as a new generation model row.

Downgrade does nothing: the bounded values were valid before this revision.
The windows are copied here, not imported, so this revision keeps its meaning
if a schema changes later.
"""

import json
from typing import Any, Dict, Sequence, Tuple, Union

import sqlalchemy as sa
from alembic import op

revision: str = "ea38d4ac8efc"
down_revision: Union[str, None] = "0aa5ec15b699"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

#: Native context window of every checkpoint whose schema caps it below the
#: former 131072-token limit.
NATIVE_CONTEXT_WINDOWS: Dict[str, int] = {
    "SmolLM2_360MInstruct": 8192,
    "SmolLM2_17BInstruct": 8192,
    "Qwen25_05BInstruct": 32_768,
    "Qwen25_15BInstruct": 32_768,
    "Qwen25_3BInstruct": 32_768,
    "Qwen25_7BInstruct": 32_768,
    "Qwen3_8B": 32_768,
    "Mistral7BInstructV03": 32_768,
    "Mixtral8x7BInstructQ4KM": 32_768,
    "Mixtral8x7BInstructQ2K": 32_768,
}

#: Parameters the schemas bound by the native context window.
_BOUNDED_PARAMS = ("context_window", "max_tokens")


def _load_json(raw: Any) -> Any:
    """Return a JSON value stored in a SQLite JSON column."""
    if isinstance(raw, (str, bytes, bytearray)):
        return json.loads(raw)
    return raw


def _bound_params(params: Dict[str, Any], limit: int) -> bool:
    """Lower the bounded parameters of ``params`` to ``limit`` in place.

    Parameters
    ----------
    params : Dict[str, Any]
        One model's parameters.
    limit : int
        The model's native context window.

    Returns
    -------
    bool
        Whether a value changed.
    """
    changed = False
    for key in _BOUNDED_PARAMS:
        value = params.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value > limit:
            params[key] = limit
            changed = True
    return changed


def _bound_refs(value: Any) -> bool:
    """Bound every nested ``{"component", "params"}`` model reference in place.

    Parameters
    ----------
    value : Any
        A stored JSON value, walked through nested dicts and lists.

    Returns
    -------
    bool
        Whether a value changed.
    """
    changed = False
    if isinstance(value, dict):
        limit = NATIVE_CONTEXT_WINDOWS.get(value.get("component"))
        params = value.get("params")
        if limit is not None and isinstance(params, dict):
            changed = _bound_params(params, limit)
        for item in value.values():
            changed = _bound_refs(item) or changed
    elif isinstance(value, list):
        for item in value:
            changed = _bound_refs(item) or changed
    return changed


def _bounded_session_parameters(model_name: Any, parameters: Any) -> Tuple[Any, bool]:
    """Return a session's parameters with every stored window bounded.

    Parameters
    ----------
    model_name : Any
        The session's ``model_name``. A chat session keeps its model's
        parameters flat, at the top level.
    parameters : Any
        The session's stored parameters.

    Returns
    -------
    Tuple[Any, bool]
        The parameters and whether a value changed.
    """
    if not isinstance(parameters, dict):
        return parameters, False
    changed = False
    limit = NATIVE_CONTEXT_WINDOWS.get(model_name)
    if limit is not None and "context_window" in parameters:
        changed = _bound_params(parameters, limit)
    return parameters, _bound_refs(parameters) or changed


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text("SELECT id, model_name, parameters FROM generative_session")
    ).all()
    for row_id, model_name, raw in rows:
        if raw is None:
            continue
        parameters, changed = _bounded_session_parameters(model_name, _load_json(raw))
        if changed:
            bind.execute(
                sa.text(
                    "UPDATE generative_session SET parameters = :parameters "
                    "WHERE id = :id"
                ),
                {"parameters": json.dumps(parameters), "id": row_id},
            )


def downgrade() -> None:
    pass
