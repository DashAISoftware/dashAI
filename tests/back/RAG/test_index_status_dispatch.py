"""Index status picks its persistence lookup from ``PERSISTENCE_TYPE``."""

from typing import Any, Tuple

import pytest

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import RAGRetrieverError
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.services.RAG.index_status_service import IndexStatusService

CHUNK_SET_ID = 7


class _EmptySchema(BaseSchema):
    """Schema of the stub retrievers, which declare no parameters."""


class _DenseStub(UnitRetriever):
    """Unit retriever persisted as a dense row."""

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

    def retrieve(self, query: str, top_k: int | None = None) -> Tuple[list, dict]:
        """Return nothing; only the lookup is under test."""
        return [], self.build_trace_node([])

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []


class _SparseStub(UnitRetriever):
    """Unit retriever persisted as a sparse row."""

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

    def retrieve(self, query: str, top_k: int | None = None) -> Tuple[list, dict]:
        """Return nothing; only the lookup is under test."""
        return [], self.build_trace_node([])

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []


class _UnknownPersistence:
    """A persistence family the index status does not know."""


class _UnknownStub(UnitRetriever):
    """Unit retriever whose persistence family has no lookup."""

    HONORS_TOP_K = True

    SCHEMA = _EmptySchema
    PERSISTENCE_TYPE = _UnknownPersistence

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> Tuple[list, dict]:
        """Return nothing; only the lookup is under test."""
        return [], self.build_trace_node([])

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

    def retrieve(self, query: str, top_k: int | None = None) -> Tuple[list, dict]:
        """Return nothing; only the lookup is under test."""
        return [], self.build_trace_node([])

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []

    @property
    def retrieval_top_k(self) -> int:
        """Return a fixed top-k."""
        return 1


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


def _service(found: object) -> Tuple[IndexStatusService, _RecordingRetrievers]:
    """Build the status service over a plain registry and a recording DB double."""
    registry = {
        cls.__name__: {"class": cls}
        for cls in (_DenseStub, _SparseStub, _UnknownStub, _CompositeStub)
    }
    service = IndexStatusService(db=None, registry=registry)  # type: ignore[arg-type]
    retrievers = _RecordingRetrievers(found)
    service._retrievers = retrievers  # type: ignore[assignment]
    return service, retrievers


def test_a_dense_unit_is_ready_when_a_dense_row_exists():
    service, retrievers = _service(found=object())

    assert service._unit_ready("_DenseStub", {}, CHUNK_SET_ID) is True
    assert retrievers.calls == [("dense", "_DenseStub")]


def test_a_dense_unit_is_not_ready_without_a_dense_row():
    service, retrievers = _service(found=None)

    assert service._unit_ready("_DenseStub", {}, CHUNK_SET_ID) is False
    assert retrievers.calls == [("dense", "_DenseStub")]


def test_a_sparse_unit_looks_up_the_sparse_rows():
    service, retrievers = _service(found=None)

    assert service._unit_ready("_SparseStub", {}, CHUNK_SET_ID) is False
    assert retrievers.calls == [("sparse", "_SparseStub")]


def test_a_composite_is_never_a_blocker_and_is_not_looked_up():
    service, retrievers = _service(found=None)

    assert service._unit_ready("_CompositeStub", {}, CHUNK_SET_ID) is True
    assert retrievers.calls == []


def test_an_unknown_persistence_family_raises_instead_of_passing():
    service, retrievers = _service(found=object())

    with pytest.raises(RAGRetrieverError, match="_UnknownPersistence"):
        service._unit_ready("_UnknownStub", {}, CHUNK_SET_ID)
    assert retrievers.calls == []
