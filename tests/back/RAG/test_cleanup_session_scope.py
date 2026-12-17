"""Index cleanup never leaves the session it was asked to clean."""

import logging
import uuid
from typing import Any

from DashAI.back.dependencies.database.models import (
    RAGChunkSet,
    RAGChunkSetDocument,
    RAGEmbeddingMatrix,
    RAGEmbeddingModel,
    RAGPipeline,
    RAGRetriever,
    RAGRetrieverChild,
    RAGSparseRetriever,
)
from DashAI.back.models.RAG.RAG_constants import RAG_PARAM_RETRIEVER_MODEL
from DashAI.back.services.RAG.cleanup_service import (
    CleanupService,
    _retriever_component_name,
)
from tests.back.RAG.conftest import _insert_data_document, _insert_rag_session

CLEANUP_LOGGER = "DashAI.back.services.RAG.cleanup_service"


def test_a_retriever_reference_without_a_component_is_logged(caplog):
    """A retriever reference that names no component yields None, with a warning."""
    with caplog.at_level(logging.WARNING, logger=CLEANUP_LOGGER):
        name = _retriever_component_name({RAG_PARAM_RETRIEVER_MODEL: {"params": {}}})

    assert name is None
    assert "no component" in caplog.text


def test_a_session_without_a_retriever_is_not_logged(caplog):
    """Only a reference that exists but names no component is worth a warning."""
    with caplog.at_level(logging.WARNING, logger=CLEANUP_LOGGER):
        name = _retriever_component_name({})

    assert name is None
    assert caplog.text == ""


def _chunk_set_with_sparse_index(db, session_id, document_id, storage) -> int:
    """Insert a chunk set with one stored chunk folder and a fitted sparse retriever.

    Parameters
    ----------
    db : Session
        Database session to write with.
    session_id : int or None
        Owning session, None for a legacy chunk set.
    document_id : int
        Document the chunk belongs to.
    storage : pathlib.Path
        Folder created as the retriever storage.

    Returns
    -------
    int
        The chunk set id.
    """
    chunk_set = RAGChunkSet(
        signature=uuid.uuid4().hex, parameters={}, session_id=session_id
    )
    db.add(chunk_set)
    db.flush()
    # Two sessions may reference the same content-addressed folder, so the
    # second call finds this one already created: sharing must be idempotent.
    chunk_folder = storage.parent / f"{storage.name}_chunks" / str(document_id)
    chunk_folder.mkdir(parents=True, exist_ok=True)
    db.add(
        RAGChunkSetDocument(
            chunk_set_id=chunk_set.id,
            document_id=document_id,
            path=str(chunk_folder),
            n_chunks=1,
        )
    )
    pipeline = RAGPipeline(
        session_id=session_id if session_id is not None else 0, name=""
    )
    db.add(pipeline)
    db.flush()
    bridge = RAGRetriever(class_name="BM25Retriever", pipeline_id=pipeline.id)
    db.add(bridge)
    db.flush()
    storage.mkdir(parents=True, exist_ok=True)
    db.add(
        RAGSparseRetriever(
            bridge_id=bridge.id,
            chunk_set_id=chunk_set.id,
            class_name="BM25Retriever",
            parameters={},
            storage_folder=str(storage),
        )
    )
    db.commit()
    return chunk_set.id


def test_invalidating_a_session_leaves_other_sessions_alone(orm_db, tmp_path, client):
    first = _insert_rag_session(orm_db, "scope_a")
    second = _insert_rag_session(orm_db, "scope_b")
    document = _insert_data_document(orm_db, tmp_path / "docs", "shared.txt", ["s"])
    first_set = _chunk_set_with_sparse_index(
        orm_db, first.id, document.id, tmp_path / "a"
    )
    second_set = _chunk_set_with_sparse_index(
        orm_db, second.id, document.id, tmp_path / "b"
    )

    CleanupService(
        orm_db, client.app.container["component_registry"]
    ).invalidate_session_artifacts(first.id)

    assert orm_db.get(RAGChunkSet, first_set) is None
    assert orm_db.get(RAGChunkSet, second_set) is not None
    assert not (tmp_path / "a").exists()
    assert (tmp_path / "b").exists()
    assert not (tmp_path / "a_chunks").exists()
    assert (tmp_path / "b_chunks").exists()


def test_legacy_chunk_sets_are_the_ones_without_a_session(orm_db, tmp_path, client):
    owner = _insert_rag_session(orm_db, "scope_owner")
    document = _insert_data_document(orm_db, tmp_path / "docs", "c.txt", ["c"])
    legacy_set = _chunk_set_with_sparse_index(
        orm_db, None, document.id, tmp_path / "legacy"
    )
    owned_set = _chunk_set_with_sparse_index(
        orm_db, owner.id, document.id, tmp_path / "owned"
    )

    assert (
        CleanupService(
            orm_db, client.app.container["component_registry"]
        ).invalidate_legacy_artifacts()
        == 1
    )

    assert orm_db.get(RAGChunkSet, legacy_set) is None
    assert orm_db.get(RAGChunkSet, owned_set) is not None
    assert not (tmp_path / "legacy").exists()
    assert (tmp_path / "owned").exists()
    assert not (tmp_path / "legacy_chunks").exists()
    assert (tmp_path / "owned_chunks").exists()


def test_a_shared_sparse_folder_survives_until_the_last_reference(
    orm_db, tmp_path, client
):
    """Content-addressed folders are only removed with their last row."""
    first = _insert_rag_session(orm_db, "shared_sparse_a")
    second = _insert_rag_session(orm_db, "shared_sparse_b")
    document = _insert_data_document(orm_db, tmp_path / "docs", "shared.txt", ["s"])
    storage = tmp_path / "shared_sparse"
    first_set = _chunk_set_with_sparse_index(orm_db, first.id, document.id, storage)
    second_set = _chunk_set_with_sparse_index(orm_db, second.id, document.id, storage)
    service = CleanupService(orm_db, client.app.container["component_registry"])

    service.invalidate_session_artifacts(first.id)

    assert orm_db.get(RAGChunkSet, first_set) is None
    assert orm_db.query(RAGSparseRetriever).count() == 1
    assert storage.exists(), "the folder is still referenced by the second session"

    service.invalidate_session_artifacts(second.id)

    assert orm_db.get(RAGChunkSet, second_set) is None
    assert orm_db.query(RAGSparseRetriever).count() == 0
    assert not storage.exists(), "the last reference released the folder"


def test_composite_cleanup_keeps_a_shared_sparse_folder(orm_db, tmp_path, client):
    """A composite's child must not delete another session's shared folder."""
    first = _insert_rag_session(orm_db, "shared_composite_a")
    second = _insert_rag_session(orm_db, "shared_composite_b")
    document = _insert_data_document(orm_db, tmp_path / "docs", "shared.txt", ["s"])
    storage = tmp_path / "shared_composite_sparse"
    first_set = _chunk_set_with_sparse_index(orm_db, first.id, document.id, storage)
    _chunk_set_with_sparse_index(orm_db, second.id, document.id, storage)

    detail = orm_db.query(RAGSparseRetriever).filter_by(chunk_set_id=first_set).one()
    child_bridge = orm_db.get(RAGRetriever, detail.bridge_id)
    parent = RAGRetriever(
        class_name="ParallelRetriever", pipeline_id=child_bridge.pipeline_id
    )
    orm_db.add(parent)
    orm_db.flush()
    orm_db.add(
        RAGRetrieverChild(parent_id=parent.id, child_id=child_bridge.id, child_order=0)
    )
    orm_db.commit()

    reference = {
        "component": "ParallelRetriever",
        "params": {
            "children": [{"component": detail.class_name, "params": detail.parameters}]
        },
    }
    CleanupService(
        orm_db, client.app.container["component_registry"]
    ).cleanup_orphaned_resources(first.id, {RAG_PARAM_RETRIEVER_MODEL: reference}, None)
    orm_db.flush()

    assert orm_db.get(RAGRetriever, parent.id) is None
    assert orm_db.query(RAGSparseRetriever).count() == 1
    assert storage.exists(), "the second session still references the folder"


def _embedding_matrix_state(db, session_id, document_id, storage) -> list[Any]:
    """Insert one embedding model and two matrix rows sharing one folder."""
    chunk_set = RAGChunkSet(
        signature=uuid.uuid4().hex, parameters={}, session_id=session_id
    )
    db.add(chunk_set)
    other_set = RAGChunkSet(
        signature=uuid.uuid4().hex, parameters={}, session_id=session_id
    )
    db.add(other_set)
    db.flush()
    model = RAGEmbeddingModel(class_name="SentenceTransformerEmbedding", parameters={})
    db.add(model)
    db.flush()
    storage.mkdir(parents=True, exist_ok=True)
    first = RAGEmbeddingMatrix(
        document_id=document_id,
        chunk_set_id=chunk_set.id,
        embedding_model_id=model.id,
        storage_folder=str(storage),
        matrix_shape=[2, 4],
    )
    second = RAGEmbeddingMatrix(
        document_id=document_id,
        chunk_set_id=other_set.id,
        embedding_model_id=model.id,
        storage_folder=str(storage),
        matrix_shape=[2, 4],
    )
    db.add_all([first, second])
    db.commit()
    return [first, second]


def test_a_shared_embedding_folder_survives_until_the_last_row(
    orm_db, tmp_path, client
):
    """The folder guard reports a live reference until every row is excluded."""
    session = _insert_rag_session(orm_db, "shared_dense")
    document = _insert_data_document(orm_db, tmp_path / "docs", "dense.txt", ["d"])
    storage = tmp_path / "shared_embeddings"
    first, second = _embedding_matrix_state(orm_db, session.id, document.id, storage)
    service = CleanupService(orm_db, client.app.container["component_registry"])

    assert service._embedding_folder_in_use(str(storage), exclude_ids=[first.id])
    assert not service._embedding_folder_in_use(
        str(storage), exclude_ids=[first.id, second.id]
    )
    assert not service._embedding_folder_in_use(str(tmp_path / "unused"))
