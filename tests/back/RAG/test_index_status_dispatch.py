"""Index status asks each retriever family whether its fitted row exists."""

from typing import Any, Dict, Tuple

import pytest

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGPipelineConfigError,
    RAGReferenceValidationError,
    RAGRetrieverError,
)
from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    COMPONENT_KEY,
    PARAMS_KEY,
    RAG_PARAM_CHUNKING_MODEL,
    RAG_PARAM_DOCUMENTS,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.services.RAG.index_status_service import IndexStatusService

CHUNK_SET_ID = 7


class _EmptySchema(BaseSchema):
    """Schema of the stub retrievers, which declare no parameters."""


class _RecordingRetrievers:
    """Retriever DB double that records the lookups and returns a fixed row."""

    def __init__(self, found: object) -> None:
        self.found = found
        self.calls: list[Tuple[str, str]] = []

    def find_dense(self, class_name: str, parameters: dict, chunk_set_id: int) -> Any:
        """Record a dense lookup."""
        self.calls.append(("dense", class_name))
        return self.found

    def find_sparse(self, class_name: str, parameters: dict, chunk_set_id: int) -> Any:
        """Record a sparse lookup."""
        self.calls.append(("sparse", class_name))
        return self.found


class _DenseStub(UnitRetriever):
    """Unit retriever whose family looks its fitted row up as a dense row."""

    HONORS_TOP_K = True

    SCHEMA = _EmptySchema
    PERSISTENCE_TYPE = DensePersistence

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    @classmethod
    def find_cached(cls, db, identity_params, chunk_set_id):
        """Look up the dense row of this class."""
        return db.find_dense(cls.__name__, identity_params, chunk_set_id)

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only the lookup is under test."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []


class _SparseStub(UnitRetriever):
    """Unit retriever whose family looks its fitted row up as a sparse row."""

    HONORS_TOP_K = True

    SCHEMA = _EmptySchema
    PERSISTENCE_TYPE = SparsePersistence

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    @classmethod
    def find_cached(cls, db, identity_params, chunk_set_id):
        """Look up the sparse row of this class."""
        return db.find_sparse(cls.__name__, identity_params, chunk_set_id)

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only the lookup is under test."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []


class _CompositeStub(CompositeRetriever):
    """Composite retriever, which persists nothing of its own."""

    CHILD_PARENT = BaseRetriever

    HONORS_TOP_K = True

    SCHEMA = _EmptySchema

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only the lookup is under test."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []

    @property
    def retrieval_top_k(self) -> int:
        """Return a fixed top-k."""
        return 1


class _OutsideFamilies(BaseRetriever):
    """A retriever that is neither a composite nor a unit."""

    HONORS_TOP_K = True

    SCHEMA = _EmptySchema

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only the lookup is under test."""
        return RetrievalResult([], self.build_trace_node([]))


class _FailingRetrievers:
    """Retriever DB double whose lookup fails, as a broken database would."""

    def find_dense(self, class_name: str, parameters: dict, chunk_set_id: int) -> Any:
        """Fail the dense lookup."""
        raise RuntimeError("db down")

    def find_sparse(self, class_name: str, parameters: dict, chunk_set_id: int) -> Any:
        """Fail the sparse lookup."""
        raise RuntimeError("db down")


def _service(found: object) -> Tuple[IndexStatusService, _RecordingRetrievers]:
    """Build the status service over a plain registry and a recording DB double."""
    registry = {
        cls.__name__: {"class": cls}
        for cls in (_DenseStub, _SparseStub, _CompositeStub, _OutsideFamilies)
    }
    service = IndexStatusService(db=None, registry=registry)  # type: ignore[arg-type]
    retrievers = _RecordingRetrievers(found)
    service._retrievers = retrievers  # type: ignore[assignment]
    return service, retrievers


def _unit(name: str) -> Dict[str, Any]:
    """Return a stored reference to a stub unit with no parameters."""
    return {COMPONENT_KEY: name, PARAMS_KEY: {}}


def test_a_dense_unit_is_ready_when_a_dense_row_exists():
    service, retrievers = _service(found=object())

    assert service._retriever_ready(_unit("_DenseStub"), CHUNK_SET_ID) is True
    assert retrievers.calls == [("dense", "_DenseStub")]


def test_a_dense_unit_is_not_ready_without_a_dense_row():
    service, retrievers = _service(found=None)

    assert service._retriever_ready(_unit("_DenseStub"), CHUNK_SET_ID) is False
    assert retrievers.calls == [("dense", "_DenseStub")]


def test_a_sparse_unit_looks_up_the_sparse_rows():
    service, retrievers = _service(found=None)

    assert service._retriever_ready(_unit("_SparseStub"), CHUNK_SET_ID) is False
    assert retrievers.calls == [("sparse", "_SparseStub")]


def test_a_composite_is_ready_when_its_children_are_and_persists_nothing():
    service, retrievers = _service(found=object())
    composite = {
        COMPONENT_KEY: "_CompositeStub",
        PARAMS_KEY: {"children": [_unit("_DenseStub"), _unit("_SparseStub")]},
    }

    assert service._retriever_ready(composite, CHUNK_SET_ID) is True
    assert retrievers.calls == [("dense", "_DenseStub"), ("sparse", "_SparseStub")]


@pytest.mark.parametrize("params", [{}, {CHILDREN_KEY: []}])
def test_a_composite_without_children_raises_and_is_not_looked_up(params):
    service, retrievers = _service(found=object())
    composite = {COMPONENT_KEY: "_CompositeStub", PARAMS_KEY: params}

    with pytest.raises(RAGReferenceValidationError):
        service._retriever_ready(composite, CHUNK_SET_ID)
    assert retrievers.calls == []


def test_an_absent_configuration_is_not_ready_and_not_looked_up():
    service, retrievers = _service(found=object())

    assert service._retriever_ready(None, CHUNK_SET_ID) is False
    assert service._retriever_ready({}, CHUNK_SET_ID) is False
    assert retrievers.calls == []


@pytest.mark.parametrize(
    "partial",
    [{COMPONENT_KEY: "_DenseStub"}, {PARAMS_KEY: {}}],
)
def test_a_reference_with_only_one_of_its_keys_raises(partial):
    service, retrievers = _service(found=object())

    with pytest.raises(RAGReferenceValidationError):
        service._retriever_ready(partial, CHUNK_SET_ID)
    assert retrievers.calls == []


@pytest.mark.parametrize(
    "malformed",
    [
        "junk",
        {COMPONENT_KEY: 5, PARAMS_KEY: {}},
        {COMPONENT_KEY: "", PARAMS_KEY: {}},
        {COMPONENT_KEY: "_DenseStub", PARAMS_KEY: "not-a-dict"},
    ],
)
def test_a_malformed_retriever_reference_raises(malformed):
    service, _ = _service(found=object())

    with pytest.raises(RAGReferenceValidationError):
        service._retriever_ready(malformed, CHUNK_SET_ID)


@pytest.mark.parametrize("children", ["not-a-list", ["junk"]])
def test_malformed_composite_children_raise(children):
    service, _ = _service(found=object())
    composite = {COMPONENT_KEY: "_CompositeStub", PARAMS_KEY: {CHILDREN_KEY: children}}

    with pytest.raises(RAGReferenceValidationError):
        service._retriever_ready(composite, CHUNK_SET_ID)


def test_an_unregistered_component_raises_instead_of_reporting_not_ready():
    service, _ = _service(found=None)

    with pytest.raises(RAGComponentNotFoundError):
        service._retriever_ready(_unit("_NotRegistered"), CHUNK_SET_ID)


def test_a_failed_lookup_propagates_instead_of_reporting_not_ready():
    service, _ = _service(found=None)
    service._retrievers = _FailingRetrievers()  # type: ignore[assignment]

    with pytest.raises(RuntimeError, match="db down"):
        service._retriever_ready(_unit("_DenseStub"), CHUNK_SET_ID)


def test_a_retriever_outside_both_families_raises_instead_of_passing():
    service, retrievers = _service(found=object())

    with pytest.raises(RAGRetrieverError, match="_OutsideFamilies"):
        service._retriever_ready(_unit("_OutsideFamilies"), CHUNK_SET_ID)
    assert retrievers.calls == []


def test_a_unit_family_must_declare_its_persistence_operations():
    """A unit family missing a persistence operation cannot be instantiated."""

    class _Incomplete(UnitRetriever):
        HONORS_TOP_K = True
        SCHEMA = _EmptySchema
        PERSISTENCE_TYPE = SparsePersistence
        DESCRIPTION = MultilingualString(
            en="Test retriever.",
            es="Recuperador de prueba.",
            pt="Recuperador de teste.",
            de="Testabrufer.",
            zh="测试检索器。",
        )

        def retrieve(self, query: str, top_k: int | None = None):
            return RetrievalResult([], self.build_trace_node([]))

        def score_chunks(self, chunk_ids: list[int], query: str) -> list:
            return []

    with pytest.raises(TypeError, match="find_cached"):
        _Incomplete()


def test_missing_documents_in_the_session_parameters_fail_loudly():
    with pytest.raises(RAGPipelineConfigError, match=RAG_PARAM_DOCUMENTS):
        IndexStatusService._document_ids({})


def test_documents_that_are_not_a_list_fail_loudly():
    with pytest.raises(RAGPipelineConfigError, match="must be a list"):
        IndexStatusService._document_ids({RAG_PARAM_DOCUMENTS: "3"})


def test_a_chunking_model_without_params_fails_loudly():
    service, _ = _service(found=None)

    with pytest.raises(RAGPipelineConfigError, match=PARAMS_KEY):
        service._pipeline_config({RAG_PARAM_CHUNKING_MODEL: {COMPONENT_KEY: "X"}})


def test_a_chunking_model_not_chosen_yet_has_no_config():
    service, _ = _service(found=None)

    assert service._pipeline_config({RAG_PARAM_CHUNKING_MODEL: None}) is None
