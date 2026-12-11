"""The migration bounds stored GGUF context windows by the native window."""

import importlib.util
import inspect
import json
from datetime import datetime
from pathlib import Path

import sqlalchemy as sa
from alembic import command

from DashAI.back.models.hugging_face import (
    llama_model,
    mistral_model,
    mixtral_model,
    phi_4_mini_instruct_model,
    qwen_model,
    smol_lm_model,
)
from DashAI.back.models.hugging_face.gguf_text_generation_base import (
    MAX_CONTEXT_WINDOW,
    GGUFTextGenerationModel,
)
from tests.back.migrations.test_add_column_roles_to_model_session import (
    _alembic_config,
)

REVISION = "ea38d4ac8efc"
BASE_REVISION = "0aa5ec15b699"
NOW = datetime(2026, 12, 11, 9, 0, 0)

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[3]
    / "DashAI"
    / "alembic"
    / "versions"
    / f"{REVISION}_bound_stored_gguf_context_windows.py"
)


def _migration():
    spec = importlib.util.spec_from_file_location("bound_windows", _MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ref(component, **params):
    return {"component": component, "params": params}


def _insert_session(conn, session_id, model_name, workflow_name, parameters):
    conn.execute(
        sa.text(
            "INSERT INTO generative_session (id, created, last_modified, "
            "task_name, model_name, parameters, name, workflow_name) VALUES "
            "(:id, :now, :now, 'TextToTextGenerationTask', :model_name, "
            ":parameters, :name, :workflow_name)"
        ),
        {
            "id": session_id,
            "now": NOW,
            "model_name": model_name,
            "parameters": json.dumps(parameters),
            "name": f"session-{session_id}",
            "workflow_name": workflow_name,
        },
    )


def _parameters(engine):
    with engine.connect() as conn:
        rows = conn.execute(
            sa.text("SELECT id, parameters FROM generative_session")
        ).all()
    return {
        row_id: json.loads(raw) if isinstance(raw, str) else raw for row_id, raw in rows
    }


def test_upgrade_bounds_windows_above_the_native_one(tmp_path):
    db_path = tmp_path / "test.db"
    cfg = _alembic_config(db_path)
    command.upgrade(cfg, BASE_REVISION)
    engine = sa.create_engine(f"sqlite:///{db_path}")

    rag_011 = {
        "documents": [1],
        "generation_model": _ref(
            "SmolLM2_360MInstruct",
            context_window=10000,
            max_tokens=1000,
            temperature=0.7,
            device="CPU",
        ),
        "retriever_model": _ref(
            "AgenticSingleRetriever",
            children=[_ref("BM25Retriever", top_k=5)],
            llm_model=_ref("Qwen3_8B", context_window=65536, max_tokens=300),
        ),
        "query_transformation": _ref(
            "LLMQueryDecomposer",
            llm_model=_ref("SmolLM2_17BInstruct", context_window=8192),
        ),
    }
    rag_qwen = {
        "documents": [1],
        "generation_model": _ref(
            "Qwen25_05BInstruct", context_window=10000, max_tokens=1000
        ),
    }
    with engine.begin() as conn:
        _insert_session(
            conn,
            1,
            "SmolLM2_17BInstruct",
            "InferenceWorkflow",
            {"context_window": 16384, "max_tokens": 9000, "temperature": 0.2},
        )
        _insert_session(
            conn,
            2,
            "Llama31_8BInstruct",
            "InferenceWorkflow",
            {"context_window": 65536, "max_tokens": 2048},
        )
        _insert_session(conn, 3, "SmolLM2_360MInstruct", "RAGWorkflow", rag_011)
        _insert_session(conn, 4, "Qwen25_05BInstruct", "RAGWorkflow", rag_qwen)
        conn.execute(
            sa.text(
                "INSERT INTO parameter_history (id, session_id, parameters, "
                "modified_at, model_name) VALUES (1, 3, :parameters, :now, "
                "'SmolLM2_360MInstruct')"
            ),
            {"parameters": json.dumps(rag_011), "now": NOW},
        )

    command.upgrade(cfg, REVISION)

    stored = _parameters(engine)
    assert stored[1] == {
        "context_window": 8192,
        "max_tokens": 8192,
        "temperature": 0.2,
    }
    assert stored[2] == {"context_window": 65536, "max_tokens": 2048}
    generation = stored[3]["generation_model"]["params"]
    assert generation == {
        "context_window": 8192,
        "max_tokens": 1000,
        "temperature": 0.7,
        "device": "CPU",
    }
    agentic_llm = stored[3]["retriever_model"]["params"]["llm_model"]["params"]
    assert agentic_llm == {"context_window": 32768, "max_tokens": 300}
    transformation_llm = stored[3]["query_transformation"]["params"]["llm_model"]
    assert transformation_llm["params"] == {"context_window": 8192}
    assert stored[4] == rag_qwen

    with engine.connect() as conn:
        history = conn.execute(
            sa.text("SELECT parameters FROM parameter_history WHERE id = 1")
        ).scalar_one()
    assert json.loads(history) == rag_011

    command.downgrade(cfg, BASE_REVISION)
    assert _parameters(engine)[1]["context_window"] == 8192


def test_the_windows_match_the_model_schemas():
    windows = {}
    for module in (
        llama_model,
        mistral_model,
        mixtral_model,
        phi_4_mini_instruct_model,
        qwen_model,
        smol_lm_model,
    ):
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(cls, GGUFTextGenerationModel)
                and cls is not GGUFTextGenerationModel
                and cls.__module__ == module.__name__
            ):
                limit = cls.SCHEMA.MAX_CONTEXT_WINDOW
                if limit < MAX_CONTEXT_WINDOW:
                    windows[name] = limit

    assert windows == _migration().NATIVE_CONTEXT_WINDOWS
