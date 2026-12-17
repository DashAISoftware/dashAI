"""Vector databases: contract, metric compatibility, persistence and retriever use.

Every database must answer like the in-memory one, which is exact brute force, so
the parity tests build the approximate indexes wide enough to be exact on the
small corpora used here.
"""

import numpy as np
import pytest

from DashAI.back.dependencies.config_builder import get_initial_components
from DashAI.back.dependencies.registry import ComponentRegistry
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGEmbeddingLoadError,
    RAGRetrieverError,
    RAGVectorDatabaseError,
    RAGVectorIndexLoadError,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import DensePersistence
from DashAI.back.models.RAG.retrievers.persistence_signature import (
    persistence_signature,
)
from DashAI.back.models.RAG.retrievers.similarity import (
    BaseSimilarityMetric,
    CosineSimilarity,
    EuclideanSimilarity,
    FAISSCompatibleMetric,
    InMemoryVectorDBCompatibleMetric,
    ManhattanSimilarity,
)
from DashAI.back.models.RAG.retrievers.vector_database import (
    FAISSFlatVectorDatabase,
    FAISSHNSWVectorDatabase,
    FAISSIVFVectorDatabase,
    InMemoryVectorDatabase,
)
from DashAI.back.models.RAG.retrievers.vector_database.index_storage import (
    KEYS_FILENAME,
    load_vector_index,
    save_vector_index,
)
from DashAI.back.services.RAG.retriever_setup_service import RetrieverSetupService
from tests.back.RAG.test_dense_retriever_id_space import _KeywordEmbedding
from tests.back.RAG.vector_database_refs import (
    in_memory_database,
    vector_database_ref,
)

DIMENSION = 12
N_VECTORS = 60
FIRST_ID = 1000
N_NEIGHBOURS = 5

METRICS = (CosineSimilarity, EuclideanSimilarity, ManhattanSimilarity)

#: Every database with parameters that make its search exact on the test corpus.
DATABASES = (
    (InMemoryVectorDatabase, {}),
    (FAISSFlatVectorDatabase, {}),
    (
        FAISSHNSWVectorDatabase,
        {"m": 16, "ef_construction": 200, "ef_search": 500},
    ),
    (FAISSIVFVectorDatabase, {"nlist": 4, "nprobe": 4}),
)
FAISS_DATABASES = DATABASES[1:]


@pytest.fixture(scope="module", name="registry")
def fixture_registry():
    return ComponentRegistry(initial_components=get_initial_components())


@pytest.fixture(name="corpus")
def fixture_corpus():
    rng = np.random.default_rng(7)
    vectors = rng.normal(size=(N_VECTORS, DIMENSION))
    ids = np.arange(FIRST_ID, FIRST_ID + N_VECTORS)
    query = rng.normal(size=DIMENSION)
    return ids, vectors, query


def _database(database_class, params, metric_class):
    return database_class(similarity_metric=metric_class(), **params)


def _built(database_class, params, metric_class, corpus):
    ids, vectors, _ = corpus
    database = _database(database_class, params, metric_class)
    database.build(ids, vectors)
    return database


# --------------------------------------------------------------------------- #
# Metric compatibility
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "capability", [InMemoryVectorDBCompatibleMetric, FAISSCompatibleMetric]
)
def test_the_shipped_metrics_inherit_every_capability(capability):
    for metric_class in METRICS:
        assert issubclass(metric_class, capability)


@pytest.mark.parametrize(
    ("database_class", "capability"),
    [
        (InMemoryVectorDatabase, InMemoryVectorDBCompatibleMetric),
        (FAISSFlatVectorDatabase, FAISSCompatibleMetric),
        (FAISSHNSWVectorDatabase, FAISSCompatibleMetric),
        (FAISSIVFVectorDatabase, FAISSCompatibleMetric),
    ],
)
def test_the_metric_field_offers_only_the_databases_capability(
    database_class, capability
):
    """The field's parent is the capability, so the form lists compatible metrics."""
    prop = database_class.get_schema()["properties"]["similarity_metric"]

    assert prop["parent"] == capability.__name__
    assert prop["placeholder"] == {"component": "CosineSimilarity", "params": {}}


@pytest.mark.parametrize(
    ("capability", "expected"),
    [
        (InMemoryVectorDBCompatibleMetric, {"Cosine", "Euclidean", "Manhattan"}),
        (FAISSCompatibleMetric, {"Cosine", "Euclidean", "Manhattan"}),
    ],
)
def test_the_registry_lists_the_metrics_of_a_capability(registry, capability, expected):
    children = registry.get_child_components(capability.__name__, recursive=True)

    assert {child["name"].removesuffix("Similarity") for child in children} == expected


def test_a_metric_without_the_faiss_capability_is_rejected_by_faiss():
    class InMemoryOnlyMetric(BaseSimilarityMetric, InMemoryVectorDBCompatibleMetric):
        SKLEARN_METRIC = "cosine"

    in_memory_database(InMemoryOnlyMetric())
    with pytest.raises(TypeError, match="FAISSCompatibleMetric"):
        FAISSFlatVectorDatabase(similarity_metric=InMemoryOnlyMetric())


def test_a_metric_without_the_in_memory_capability_is_rejected_in_memory():
    class FaissOnlyMetric(BaseSimilarityMetric, FAISSCompatibleMetric):
        SKLEARN_METRIC = "cosine"

    with pytest.raises(TypeError, match="InMemoryVectorDBCompatibleMetric"):
        InMemoryVectorDatabase(similarity_metric=FaissOnlyMetric())


def test_a_database_needs_a_metric_component():
    with pytest.raises(TypeError):
        InMemoryVectorDatabase(similarity_metric="cosine")
    with pytest.raises(TypeError):
        InMemoryVectorDatabase()


def test_a_metric_reference_is_resolved_by_the_database(registry):
    """The registry instantiates one level, so the database resolves its metric."""
    from kink import di
    from kink.errors.service_error import ServiceError

    try:
        previous = di["component_registry"]
    except ServiceError:
        previous = None
    di["component_registry"] = registry
    try:
        database = InMemoryVectorDatabase(
            similarity_metric={"component": "ManhattanSimilarity", "params": {}}
        )
    finally:
        if previous is None:
            del di._services["component_registry"]
        else:
            di["component_registry"] = previous

    assert database.similarity_metric == "ManhattanSimilarity"


# --------------------------------------------------------------------------- #
# Contract: every database answers like the exact in-memory one
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("metric_class", METRICS)
@pytest.mark.parametrize(("database_class", "params"), FAISS_DATABASES)
def test_search_matches_the_exact_search(database_class, params, metric_class, corpus):
    _, vectors, query = corpus
    expected = _built(InMemoryVectorDatabase, {}, metric_class, corpus).search(
        query, N_NEIGHBOURS
    )

    found = _built(database_class, params, metric_class, corpus).search(
        query, N_NEIGHBOURS
    )

    assert [chunk_id for chunk_id, _ in found] == [chunk_id for chunk_id, _ in expected]
    np.testing.assert_allclose(
        [distance for _, distance in found],
        [distance for _, distance in expected],
        atol=1e-4,
    )
    assert vectors.shape[0] == N_VECTORS


@pytest.mark.parametrize("metric_class", METRICS)
@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_search_is_ascending_and_capped_at_the_corpus(
    database_class, params, metric_class, corpus
):
    _, _, query = corpus
    database = _built(database_class, params, metric_class, corpus)

    found = database.search(query, N_VECTORS + 20)
    distances = [distance for _, distance in found]

    assert len(found) <= N_VECTORS
    assert distances == sorted(distances)


@pytest.mark.parametrize("metric_class", METRICS)
@pytest.mark.parametrize(("database_class", "params"), FAISS_DATABASES)
def test_score_matches_the_exact_score(database_class, params, metric_class, corpus):
    _, _, query = corpus
    wanted = [FIRST_ID + 9, FIRST_ID + 3, FIRST_ID + 40, 5]
    expected = _built(InMemoryVectorDatabase, {}, metric_class, corpus).score(
        wanted, query
    )

    scored = _built(database_class, params, metric_class, corpus).score(wanted, query)

    assert [chunk_id for chunk_id, _ in scored] == [
        chunk_id for chunk_id, _ in expected
    ]
    assert 5 not in dict(scored)
    np.testing.assert_allclose(
        [distance for _, distance in scored],
        [distance for _, distance in expected],
        atol=1e-4,
    )


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_score_of_unknown_ids_is_empty(database_class, params, corpus):
    _, _, query = corpus
    database = _built(database_class, params, CosineSimilarity, corpus)

    assert database.score([1, 2], query) == []


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_get_vectors_returns_the_requested_rows_in_order(
    database_class, params, corpus
):
    ids, vectors, _ = corpus
    database = _built(database_class, params, EuclideanSimilarity, corpus)

    returned = database.get_vectors([FIRST_ID + 4, FIRST_ID + 1, 7])

    np.testing.assert_allclose(returned, vectors[[4, 1]], atol=1e-5)
    assert ids[0] == FIRST_ID


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_get_vectors_of_unknown_ids_raises(database_class, params, corpus):
    database = _built(database_class, params, CosineSimilarity, corpus)

    with pytest.raises(ValueError, match="were found"):
        database.get_vectors([1, 2])


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_build_rejects_misaligned_or_repeated_input(database_class, params, corpus):
    ids, vectors, _ = corpus
    database = _database(database_class, params, CosineSimilarity)

    with pytest.raises(ValueError, match="line up"):
        database.build(ids[:-1], vectors)
    with pytest.raises(ValueError, match="distinct"):
        database.build(np.zeros(N_VECTORS, dtype=int), vectors)
    with pytest.raises(ValueError, match="non-empty"):
        database.build(ids[:0], vectors[:0])


def test_a_faiss_cosine_zero_vector_gets_distance_one():
    """A zero vector has no direction; scikit-learn gives it distance one too."""
    vectors = np.array([[1.0, 0.0], [0.0, 0.0], [0.0, 1.0]])
    database = FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity())
    database.build(np.arange(3), vectors)

    found = dict(database.search(np.array([1.0, 0.0]), 3))

    assert found[1] == pytest.approx(1.0)
    assert found[0] == pytest.approx(0.0, abs=1e-6)


# --------------------------------------------------------------------------- #
# FAISS index parameters
# --------------------------------------------------------------------------- #


def test_ivf_needs_as_many_chunks_as_clusters(corpus):
    ids, vectors, _ = corpus
    database = FAISSIVFVectorDatabase(
        similarity_metric=CosineSimilarity(), nlist=N_VECTORS + 1, nprobe=1
    )

    with pytest.raises(RAGVectorDatabaseError, match="at least"):
        database.build(ids, vectors)


def test_ivf_cannot_probe_more_clusters_than_it_has():
    with pytest.raises(ValueError, match="cannot exceed"):
        FAISSIVFVectorDatabase(similarity_metric=CosineSimilarity(), nlist=2, nprobe=3)


# --------------------------------------------------------------------------- #
# Persisting the index
# --------------------------------------------------------------------------- #


def _keys(ids):
    return np.stack([np.ones_like(ids), np.arange(len(ids))], axis=1)


def test_in_memory_does_not_persist_its_index(tmp_path, corpus):
    database = _built(InMemoryVectorDatabase, {}, CosineSimilarity, corpus)

    assert InMemoryVectorDatabase.PERSISTS_INDEX is False
    with pytest.raises(NotImplementedError):
        database.save(str(tmp_path))


@pytest.mark.parametrize("metric_class", METRICS)
@pytest.mark.parametrize(("database_class", "params"), FAISS_DATABASES)
def test_a_saved_index_answers_like_the_one_it_was_saved_from(
    tmp_path, database_class, params, metric_class, corpus
):
    ids, _, query = corpus
    database = _built(database_class, params, metric_class, corpus)
    save_vector_index(database, str(tmp_path), _keys(ids))

    restored = _database(database_class, params, metric_class)
    assert load_vector_index(restored, str(tmp_path), _keys(ids), ids) is True

    assert restored.search(query, N_NEIGHBOURS) == database.search(query, N_NEIGHBOURS)
    assert restored.score(ids[:5].tolist(), query) == database.score(
        ids[:5].tolist(), query
    )
    np.testing.assert_allclose(
        restored.get_vectors(ids[:3].tolist()), database.get_vectors(ids[:3].tolist())
    )


def test_a_loaded_index_takes_the_ids_of_the_current_chunk_set(tmp_path, corpus):
    """The ids are ordinals of the chunk set, so they are supplied on every load."""
    ids, _, query = corpus
    database = _built(FAISSFlatVectorDatabase, {}, CosineSimilarity, corpus)
    save_vector_index(database, str(tmp_path), _keys(ids))
    shifted = ids + 500

    restored = FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity())
    load_vector_index(restored, str(tmp_path), _keys(ids), shifted)

    assert [chunk_id - 500 for chunk_id, _ in restored.search(query, 3)] == [
        chunk_id for chunk_id, _ in database.search(query, 3)
    ]


def test_a_folder_without_keys_is_no_index(tmp_path, corpus):
    """The keys are written last, so an interrupted save leaves no usable index."""
    ids, _, _ = corpus
    database = _built(FAISSFlatVectorDatabase, {}, CosineSimilarity, corpus)
    database.save(str(tmp_path))

    restored = FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity())

    assert load_vector_index(restored, str(tmp_path), _keys(ids), ids) is False
    assert not (tmp_path / KEYS_FILENAME).exists()


def test_an_index_over_other_chunks_is_never_loaded(tmp_path, corpus):
    ids, _, _ = corpus
    database = _built(FAISSFlatVectorDatabase, {}, CosineSimilarity, corpus)
    save_vector_index(database, str(tmp_path), _keys(ids))
    other = _keys(ids)
    other[3, 1] += 100

    restored = FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity())

    with pytest.raises(RAGVectorIndexLoadError, match="different chunks"):
        load_vector_index(restored, str(tmp_path), other, ids)


def test_a_corrupt_index_file_raises(tmp_path, corpus):
    ids, _, _ = corpus
    database = _built(FAISSFlatVectorDatabase, {}, CosineSimilarity, corpus)
    save_vector_index(database, str(tmp_path), _keys(ids))
    (tmp_path / "index.faiss").write_bytes(b"not an index")

    restored = FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity())

    with pytest.raises(RAGVectorIndexLoadError, match="Failed to load"):
        load_vector_index(restored, str(tmp_path), _keys(ids), ids)


def test_an_index_with_another_vector_count_raises(tmp_path, corpus):
    ids, _, _ = corpus
    database = _built(FAISSFlatVectorDatabase, {}, CosineSimilarity, corpus)
    database.save(str(tmp_path))

    restored = FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity())

    with pytest.raises(RAGVectorIndexLoadError, match="holds"):
        restored.load(str(tmp_path), ids[:-1])


# --------------------------------------------------------------------------- #
# Persistence signature
# --------------------------------------------------------------------------- #


def _dense_params(database_ref):
    return {
        "embedding_model": {"component": "AllMiniLML6V2Embedding", "params": {}},
        "vector_database": database_ref,
        "top_k": 5,
    }


def _signature(registry, database_ref):
    return persistence_signature(
        DenseEmbeddingRetriever, _dense_params(database_ref), registry
    )


def test_changing_the_in_memory_metric_keeps_the_signature(registry):
    cosine = _signature(registry, vector_database_ref(metric="CosineSimilarity"))
    euclidean = _signature(registry, vector_database_ref(metric="EuclideanSimilarity"))

    assert cosine == euclidean


def test_changing_the_faiss_metric_changes_the_signature(registry):
    """The FAISS index is built with the metric, so a new metric is a new index."""
    cosine = _signature(
        registry, vector_database_ref("FAISSFlatVectorDatabase", "CosineSimilarity")
    )
    euclidean = _signature(
        registry, vector_database_ref("FAISSFlatVectorDatabase", "EuclideanSimilarity")
    )

    assert cosine != euclidean


def test_the_vector_database_choice_is_part_of_the_signature(registry):
    in_memory = _signature(registry, vector_database_ref())
    faiss = _signature(registry, vector_database_ref("FAISSFlatVectorDatabase"))

    assert in_memory != faiss


@pytest.mark.parametrize(
    ("component", "query_param", "index_param"),
    [
        (
            "FAISSHNSWVectorDatabase",
            {"ef_search": 10},
            {"m": 16, "ef_construction": 100},
        ),
        ("FAISSIVFVectorDatabase", {"nprobe": 2}, {"nlist": 4}),
    ],
)
def test_query_time_knobs_keep_the_signature_and_index_knobs_change_it(
    registry, component, query_param, index_param
):
    base = {"ef_construction": 100, "m": 16, "ef_search": 10, "nlist": 4, "nprobe": 2}
    base = {
        key: value
        for key, value in base.items()
        if key in {**query_param, **index_param}
    }

    def ref(**changes):
        return vector_database_ref(component, **{**base, **changes})

    query_name = next(iter(query_param))
    index_name = next(iter(index_param))

    assert _signature(registry, ref()) == _signature(
        registry, ref(**{query_name: base[query_name] + 5})
    )
    assert _signature(registry, ref()) != _signature(
        registry, ref(**{index_name: base[index_name] + 1})
    )


# --------------------------------------------------------------------------- #
# The dense retriever on a vector database
# --------------------------------------------------------------------------- #

WORDS = ["zero", "one", "two", "three"]


def _retriever(tmp_path, database, index_dir=None, document_ids=(1,)):
    chunks = {}
    matrix_dirs = {}
    next_id = 100
    embedding = _KeywordEmbedding(WORDS)
    for document_id in document_ids:
        document_chunks = {}
        for position, word in enumerate(WORDS):
            document_chunks[position] = Chunk(
                next_id, document_id, position, f"{word} text"
            )
            next_id += 1
        chunks[document_id] = document_chunks
        matrix_dirs[document_id] = str(tmp_path / f"matrix_{document_id}")
    persistence = DensePersistence(
        matrix_dirs=matrix_dirs, embedding_model_id=1, vector_index_dir=index_dir
    )
    retriever = DenseEmbeddingRetriever(
        embedding_model=embedding, vector_database=database, top_k=2
    )
    retriever.inject_infra(str(tmp_path), chunks, persistence)
    return retriever


def test_the_retriever_reports_its_vector_database_in_its_params():
    retriever = DenseEmbeddingRetriever(
        embedding_model=_KeywordEmbedding(WORDS),
        vector_database=FAISSHNSWVectorDatabase(
            similarity_metric=EuclideanSimilarity(),
            m=8,
            ef_construction=50,
            ef_search=20,
        ),
        top_k=2,
    )

    assert retriever.params["vector_database"] == {
        "component": "FAISSHNSWVectorDatabase",
        "params": {
            "ef_construction": 50,
            "ef_search": 20,
            "m": 8,
            "similarity_metric": {"component": "EuclideanSimilarity", "params": {}},
        },
    }
    retriever.set_trace_params({"vector_database": retriever.params["vector_database"]})
    assert retriever.get_schema_summary()["params"]["similarity_metric"] == (
        "EuclideanSimilarity"
    )


def test_the_retriever_rejects_something_that_is_not_a_vector_database():
    with pytest.raises(TypeError, match="BaseVectorDatabase"):
        DenseEmbeddingRetriever(
            embedding_model=_KeywordEmbedding(WORDS),
            vector_database=CosineSimilarity(),
            top_k=2,
        )


def test_retrieving_before_the_index_exists_raises(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database())

    with pytest.raises(RAGRetrieverError, match="not initialized"):
        retriever.retrieve("two")


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_the_retriever_answers_the_same_on_every_database(
    tmp_path, database_class, params
):
    database = database_class(similarity_metric=CosineSimilarity(), **params)
    index_dir = str(tmp_path / "index") if database_class.PERSISTS_INDEX else None
    retriever = _retriever(tmp_path, database, index_dir=index_dir)
    retriever.init_model()

    retrieved = retriever.retrieve("two")
    results = retrieved.chunks
    trace = retrieved.trace

    assert results[0].text == "two text"
    assert trace["chunks"][0] == "1_2"
    assert [score for _, score in retriever.score_chunks([100, 102], "two")] == sorted(
        score for _, score in retriever.score_chunks([100, 102], "two")
    )
    assert retriever.get_chunk_vectors([102]).shape == (1, len(WORDS))


def test_a_faiss_retriever_saves_its_index_and_reloads_it_without_the_matrices(
    tmp_path,
):
    index_dir = str(tmp_path / "index")
    first = _retriever(
        tmp_path,
        FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity()),
        index_dir=index_dir,
    )
    first.init_model()
    expected = [chunk.id for chunk in first.retrieve("two").chunks]
    assert (tmp_path / "index" / KEYS_FILENAME).is_file()

    (tmp_path / "matrix_1" / "embeddings.npy").rename(tmp_path / "moved.npy")
    reloaded = _retriever(
        tmp_path,
        FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity()),
        index_dir=index_dir,
    )
    (tmp_path / "matrix_1").mkdir(exist_ok=True)
    (tmp_path / "moved.npy").rename(tmp_path / "matrix_1" / "embeddings.npy")
    reloaded.init_vector_index()

    assert [chunk.id for chunk in reloaded.retrieve("two").chunks] == expected


def test_an_index_saved_for_other_chunks_is_not_loaded_by_the_retriever(tmp_path):
    index_dir = str(tmp_path / "index")
    first = _retriever(
        tmp_path,
        FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity()),
        index_dir=index_dir,
    )
    first.init_model()

    other = _retriever(
        tmp_path,
        FAISSFlatVectorDatabase(similarity_metric=CosineSimilarity()),
        index_dir=index_dir,
        document_ids=(1, 2),
    )

    with pytest.raises(RAGVectorIndexLoadError):
        other.init_model()


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_closing_a_database_releases_its_vectors(database_class, params, corpus):
    ids, _, _ = corpus
    database = _built(database_class, params, CosineSimilarity, corpus)

    database.close()
    database.close()

    assert database.size == 0
    assert database.score(ids[:3].tolist(), corpus[2]) == []


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_a_closed_retriever_releases_the_index_and_reloads_it_on_demand(
    tmp_path, database_class, params
):
    database = database_class(similarity_metric=CosineSimilarity(), **params)
    index_dir = str(tmp_path / "index") if database_class.PERSISTS_INDEX else None
    retriever = _retriever(tmp_path, database, index_dir=index_dir)
    retriever.init_model()
    expected = [chunk.id for chunk in retriever.retrieve("two").chunks]

    retriever.close()

    assert database.size == 0
    assert [chunk.id for chunk in retriever.retrieve("two").chunks] == expected
    assert database.size == len(WORDS)


def test_closing_a_retriever_that_never_indexed_does_not_hide_the_error(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database())

    retriever.close()

    with pytest.raises(RAGRetrieverError, match="not initialized"):
        retriever.retrieve("two")


@pytest.mark.parametrize(("database_class", "params"), DATABASES)
def test_a_query_of_another_dimension_is_rejected(database_class, params, corpus):
    database = _built(database_class, params, CosineSimilarity, corpus)
    query = np.ones(DIMENSION + 1)

    with pytest.raises(ValueError, match="dimensions"):
        database.search(query, 3)
    with pytest.raises(ValueError, match="dimensions"):
        database.score([FIRST_ID], query)


def _write_matrix(tmp_path, document_id, matrix):
    folder = tmp_path / f"matrix_{document_id}"
    folder.mkdir(exist_ok=True)
    np.save(folder / "embeddings.npy", matrix)


def test_a_document_with_chunks_but_no_matrix_raises(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database(), document_ids=(1, 2))
    _write_matrix(tmp_path, 1, np.ones((len(WORDS), 3)))

    with pytest.raises(RAGEmbeddingLoadError, match="does not exist"):
        retriever.init_vector_index()


def test_a_document_with_chunks_but_no_matrix_folder_raises(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database())
    retriever._persistence.matrix_dirs.clear()

    with pytest.raises(RAGEmbeddingLoadError, match="no embeddings folder"):
        retriever.init_vector_index()


def test_a_document_without_chunks_needs_no_matrix(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database())
    retriever.chunks[2] = {}
    _write_matrix(tmp_path, 1, np.ones((len(WORDS), 3)))

    retriever.init_vector_index()

    assert retriever._indexed


def test_the_rows_of_each_matrix_must_match_its_chunks(tmp_path):
    """A surplus in one document and a shortfall in another keep the total equal."""
    retriever = _retriever(tmp_path, in_memory_database(), document_ids=(1, 2))
    _write_matrix(tmp_path, 1, np.ones((len(WORDS) + 1, 3)))
    _write_matrix(tmp_path, 2, np.ones((len(WORDS) - 1, 3)))

    with pytest.raises(RAGEmbeddingLoadError, match="rows for"):
        retriever.init_vector_index()


def test_matrices_of_different_dimensions_are_rejected(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database(), document_ids=(1, 2))
    _write_matrix(tmp_path, 1, np.ones((len(WORDS), 3)))
    _write_matrix(tmp_path, 2, np.ones((len(WORDS), 4)))

    with pytest.raises(RAGEmbeddingLoadError, match="dimension"):
        retriever.init_vector_index()


def test_a_matrix_that_is_not_two_dimensional_is_rejected(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database())
    _write_matrix(tmp_path, 1, np.ones(len(WORDS)))

    with pytest.raises(RAGEmbeddingLoadError, match="2-D"):
        retriever.init_vector_index()


def test_a_database_that_does_not_persist_ignores_the_index_folder(tmp_path):
    index_dir = tmp_path / "index"
    retriever = _retriever(tmp_path, in_memory_database(), index_dir=str(index_dir))

    retriever.init_model()

    assert not index_dir.exists()
    assert retriever.retrieve("one").chunks[0].text == "one text"


def test_ids_stay_aligned_across_documents(tmp_path):
    retriever = _retriever(tmp_path, in_memory_database(), document_ids=(1, 2))
    retriever.init_model()

    retrieved = retriever.retrieve("three")
    results = retrieved.chunks

    assert {(chunk.id, chunk.document_id) for chunk in results} >= {
        (103, 1),
        (107, 2),
    }


def test_a_failed_save_removes_the_matrices_the_retriever_computed(tmp_path):
    """Matrices computed by this attempt are removed; no row records them."""
    retriever = _retriever(tmp_path, in_memory_database())
    retriever.init_model()
    matrix_dir = tmp_path / "matrix_1"
    assert (matrix_dir / "embeddings.npy").exists()
    service = RetrieverSetupService(
        db=None,
        registry={},
        env_RAG_path=str(tmp_path),
        chunks={},
        chunk_set_id=1,
        pipeline_id=1,
        chunking_key="test-chunking",
    )

    DenseEmbeddingRetriever.discard_unsaved(service, retriever)

    assert not matrix_dir.exists()


def test_a_failed_save_keeps_a_matrix_that_was_already_on_disk(tmp_path):
    """A matrix another session wrote is shared, so a failure never removes it."""
    matrix_dir = tmp_path / "matrix_1"
    matrix_dir.mkdir()
    np.save(matrix_dir / "embeddings.npy", np.eye(len(WORDS)))
    retriever = _retriever(tmp_path, in_memory_database())
    retriever.init_model()
    service = RetrieverSetupService(
        db=None,
        registry={},
        env_RAG_path=str(tmp_path),
        chunks={},
        chunk_set_id=1,
        pipeline_id=1,
        chunking_key="test-chunking",
    )

    DenseEmbeddingRetriever.discard_unsaved(service, retriever)

    assert (matrix_dir / "embeddings.npy").exists()


def test_a_failed_save_removes_only_the_matrices_this_attempt_wrote(tmp_path):
    """A matrix in the same root that this attempt did not write is never removed."""
    unrelated_dir = tmp_path / "matrix_9"
    unrelated_dir.mkdir()
    np.save(unrelated_dir / "embeddings.npy", np.eye(len(WORDS)))
    retriever = _retriever(tmp_path, in_memory_database())
    retriever.init_model()
    service = RetrieverSetupService(
        db=None,
        registry={},
        env_RAG_path=str(tmp_path),
        chunks={},
        chunk_set_id=1,
        pipeline_id=1,
        chunking_key="test-chunking",
    )

    DenseEmbeddingRetriever.discard_unsaved(service, retriever)

    assert not (tmp_path / "matrix_1").exists()
    assert (unrelated_dir / "embeddings.npy").exists()
