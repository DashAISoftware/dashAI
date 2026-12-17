"""A dense retriever's vector index is saved, reused, and removed with its row.

The index folder belongs to one retriever over one chunk set. The setup service
names it after the chunk set, the embedding model and the vector database's
persistence signature, records it on the dense row, and the cleanup removes it
together with that row.
"""

import uuid
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from DashAI.back.converters.hugging_face.text_embedding.sentence_transformer import (
    AllMiniLML6V2Embedding,
)
from DashAI.back.dependencies.database.models import (
    RAGChunkSet,
    RAGDenseRetriever,
    RAGPipeline,
)
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.retrievers.vector_database.index_storage import (
    KEYS_FILENAME,
)
from DashAI.back.services.RAG.retriever_setup_service import RetrieverSetupService
from DashAI.back.services.RAG.storage_layout import VECTOR_INDEXES_DIRNAME
from tests.back.RAG.conftest import _insert_rag_session
from tests.back.RAG.test_bridge_tree_cleanup import (
    _dense_leaf,
    _invalidate,
    _two_chunk_sets,
)
from tests.back.RAG.test_retriever_identity import (
    _EMBEDDING_PARAMS,
    _registry,
)
from tests.back.RAG.vector_database_refs import vector_database_ref

FLAT = "FAISSFlatVectorDatabase"
HNSW = "FAISSHNSWVectorDatabase"
DOCUMENT_ID = 1
N_CHUNKS = 6
FAKE_DIM = 5
TOP_K = 2


@pytest.fixture(autouse=True)
def _fake_encoder(monkeypatch):
    """Encode texts without a model, so no checkpoint is downloaded."""

    def encode(self, texts, role=None):
        rng_rows = []
        for text in texts:
            seed = sum(ord(char) for char in text)
            rng_rows.append(np.random.default_rng(seed).normal(size=FAKE_DIM))
        return np.asarray(rng_rows)

    monkeypatch.setattr(AllMiniLML6V2Embedding, "encode", encode)


def _corpus():
    return {
        DOCUMENT_ID: {
            position: Chunk(
                id=100 + position,
                document_id=DOCUMENT_ID,
                document_position=position,
                text=f"chunk number {position}",
            )
            for position in range(N_CHUNKS)
        }
    }


def _params(vector_database):
    return {
        "embedding_model": {
            "component": "AllMiniLML6V2Embedding",
            "params": dict(_EMBEDDING_PARAMS),
        },
        "vector_database": vector_database,
        "top_k": TOP_K,
    }


def _service(client, db, rag_path):
    chunk_set = RAGChunkSet(
        signature=uuid.uuid4().hex,
        parameters={},
        session_id=_insert_rag_session(db, f"vector_index_{uuid.uuid4().hex[:6]}").id,
    )
    db.add(chunk_set)
    db.flush()
    pipeline = RAGPipeline(session_id=chunk_set.session_id, name="")
    db.add(pipeline)
    db.commit()
    return RetrieverSetupService(
        db,
        _registry(client),
        str(rag_path),
        _corpus(),
        chunk_set.id,
        pipeline.id,
        "test-chunking",
    )


def _dense_row(db, bridge_id):
    return db.query(RAGDenseRetriever).filter_by(bridge_id=bridge_id).one()


def test_a_faiss_retriever_saves_its_index_and_records_the_folder(
    client: TestClient, tmp_path: Path
):
    with client.app.container["session_factory"]() as db:
        service = _service(client, db, tmp_path)

        result = service.setup(
            "DenseEmbeddingRetriever", _params(vector_database_ref(FLAT))
        )

        folder = Path(result.model.persistence.vector_index_dir)
        assert folder.parent == tmp_path / VECTOR_INDEXES_DIRNAME
        assert (folder / KEYS_FILENAME).is_file()
        assert _dense_row(db, result.db_record_id).vector_index_folder == str(folder)
        assert [chunk.id for chunk in result.model.retrieve("chunk number 3").chunks]


def test_an_in_memory_retriever_keeps_no_index_on_disk(
    client: TestClient, tmp_path: Path
):
    with client.app.container["session_factory"]() as db:
        service = _service(client, db, tmp_path)

        result = service.setup(
            "DenseEmbeddingRetriever", _params(vector_database_ref())
        )

        assert result.model.persistence.vector_index_dir is None
        assert _dense_row(db, result.db_record_id).vector_index_folder is None
        assert not (tmp_path / VECTOR_INDEXES_DIRNAME).exists()


def test_a_cached_faiss_retriever_loads_the_saved_index(
    client: TestClient, tmp_path: Path
):
    """The second setup finds the row and loads the index instead of building it."""
    with client.app.container["session_factory"]() as db:
        service = _service(client, db, tmp_path)
        params = _params(vector_database_ref(FLAT))
        first = service.setup("DenseEmbeddingRetriever", params)
        expected = [c.id for c in first.model.retrieve("chunk number 2").chunks]
        folder = Path(first.model.persistence.vector_index_dir)
        modified = (folder / "index.faiss").stat().st_mtime_ns

        second = service.setup("DenseEmbeddingRetriever", {**params, "top_k": TOP_K})

        assert second.db_record_id == first.db_record_id
        assert (folder / "index.faiss").stat().st_mtime_ns == modified
        assert [
            c.id for c in second.model.retrieve("chunk number 2").chunks
        ] == expected


def test_query_time_knobs_reuse_the_folder_and_index_knobs_move_it(
    client: TestClient, tmp_path: Path
):
    with client.app.container["session_factory"]() as db:
        service = _service(client, db, tmp_path)
        hnsw = {"m": 8, "ef_construction": 40, "ef_search": 16}

        base = service.setup(
            "DenseEmbeddingRetriever", _params(vector_database_ref(HNSW, **hnsw))
        )
        wider = service.setup(
            "DenseEmbeddingRetriever",
            _params(vector_database_ref(HNSW, **{**hnsw, "ef_search": 64})),
        )
        denser = service.setup(
            "DenseEmbeddingRetriever",
            _params(vector_database_ref(HNSW, **{**hnsw, "m": 12})),
        )

        assert wider.db_record_id == base.db_record_id
        assert (
            wider.model.persistence.vector_index_dir
            == base.model.persistence.vector_index_dir
        )
        assert (
            denser.model.persistence.vector_index_dir
            != base.model.persistence.vector_index_dir
        )
        assert wider.model.vector_database.params["ef_search"] == 64


def test_the_index_folder_depends_on_the_chunk_set(client: TestClient, tmp_path: Path):
    """Two chunk sets never share an index, because the ids are chunk-set ordinals."""
    with client.app.container["session_factory"]() as db:
        first = _service(client, db, tmp_path).setup(
            "DenseEmbeddingRetriever", _params(vector_database_ref(FLAT))
        )
        second = _service(client, db, tmp_path).setup(
            "DenseEmbeddingRetriever", _params(vector_database_ref(FLAT))
        )

        assert (
            first.model.persistence.vector_index_dir
            != second.model.persistence.vector_index_dir
        )


# --------------------------------------------------------------------------- #
# Cleanup
# --------------------------------------------------------------------------- #


def _record_index_folder(db, bridge_id, folder: Path) -> None:
    folder.mkdir(parents=True)
    (folder / "index.faiss").write_bytes(b"index")
    _dense_row(db, bridge_id).vector_index_folder = str(folder)
    db.commit()


def test_a_released_dense_leaf_takes_its_index_folder(orm_db, tmp_path, client):
    scenario = _two_chunk_sets(orm_db, tmp_path)
    leaf = _dense_leaf(orm_db, scenario, scenario.doomed_set, "indexed")
    folder = scenario.rag / VECTOR_INDEXES_DIRNAME / "vector_index-abc"
    _record_index_folder(orm_db, leaf.bridge_id, folder)

    _invalidate(orm_db, scenario, scenario.doomed_set, client)
    assert folder.exists(), "folders must outlive the transaction"
    orm_db.commit()

    assert not folder.exists()
    assert scenario.sibling_folder.exists()


def test_an_index_folder_outside_the_storage_roots_is_never_removed(
    orm_db, tmp_path, client
):
    scenario = _two_chunk_sets(orm_db, tmp_path)
    leaf = _dense_leaf(orm_db, scenario, scenario.doomed_set, "elsewhere")
    folder = tmp_path / "somewhere_else" / "vector_index-abc"
    _record_index_folder(orm_db, leaf.bridge_id, folder)

    _invalidate(orm_db, scenario, scenario.doomed_set, client)
    orm_db.commit()

    assert folder.exists()
