"""Contracts for ``HONORS_TOP_K`` and the composite child-parent rule.

These tests cover the class-definition checks (a concrete retriever must
declare ``HONORS_TOP_K``; a concrete composite must declare ``CHILD_PARENT``),
the ``top_k`` filtering done by ``CompositeRetriever.retrieve_child``, and the
child-parent check that runs in the constructor and in ``add``.
"""

import pytest

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import (
    RAGReferenceValidationError,
    RAGRetrieverEmptyChildrenError,
    RAGRetrieverError,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.composite.agentic_reranker_retriever import (
    AgenticRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_single_retriever import (
    AgenticSingleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.mmr_reranker_retriever import (
    MMRRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.sequential_retriever import (
    SequentialRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult


class _HonoringLeaf(BaseRetriever):
    """Leaf that applies the size override and records what it was given."""

    HONORS_TOP_K = True

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.received: list = []

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None):
        self.received.append(top_k)
        return RetrievalResult([], self.build_trace_node([]))


class _IgnoringLeaf(BaseRetriever):
    """Leaf that does not apply a size override; it rejects one if given."""

    HONORS_TOP_K = False

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.received: list = []

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None):
        self._check_top_k_honored(top_k)
        self.received.append(top_k)
        return RetrievalResult([], self.build_trace_node([]))


class _Parent(CompositeRetriever):
    """Composite whose children must be plain retrievers."""

    CHILD_PARENT = BaseRetriever
    HONORS_TOP_K = True

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None):
        return RetrievalResult([], self.build_trace_node([]))


class _IgnoringScorer(_IgnoringLeaf, ChunkScorer):
    """Chunk scorer that does not apply a size override."""

    def score_chunks(self, chunk_ids, query):
        return []

    @property
    def retrieval_top_k(self) -> int:
        return 1


class _ScorerParent(CompositeRetriever):
    """Composite whose children must be chunk scorers."""

    CHILD_PARENT = ChunkScorer
    HONORS_TOP_K = False

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None):
        return RetrievalResult([], self.build_trace_node([]))


class _Scorer(_HonoringLeaf, ChunkScorer):
    """Minimal chunk scorer, so it satisfies the ChunkScorer parent."""

    def score_chunks(self, chunk_ids, query):
        return []

    @property
    def retrieval_top_k(self) -> int:
        return 1


class _BroadScorer(_Scorer):
    """Scorer whose candidate count is larger, so it can lead a cascade."""

    @property
    def retrieval_top_k(self) -> int:
        return 5


class TestHonorsTopKDeclaration:
    def test_a_concrete_retriever_without_honors_top_k_is_rejected(self):
        with pytest.raises(TypeError, match="HONORS_TOP_K"):

            class _Undeclared(BaseRetriever):
                DESCRIPTION = MultilingualString(
                    en="Test retriever.",
                    es="Recuperador de prueba.",
                    pt="Recuperador de teste.",
                    de="Testabrufer.",
                    zh="测试检索器。",
                )

                def retrieve(self, query: str, top_k: int | None = None):
                    return RetrievalResult([], self.build_trace_node([]))

    def test_a_retriever_that_ignores_top_k_rejects_an_override(self):
        leaf = _IgnoringLeaf()

        with pytest.raises(RAGRetrieverError):
            leaf.retrieve("q", top_k=3)

    def test_a_retriever_that_ignores_top_k_accepts_no_override(self):
        leaf = _IgnoringLeaf()

        leaf.retrieve("q")

        assert leaf.received == [None]

    def test_the_real_mmr_reranker_declares_that_it_ignores_top_k(self):
        assert MMRRerankerRetriever.HONORS_TOP_K is False
        assert ParallelRetriever.HONORS_TOP_K is False
        assert SequentialRetriever.HONORS_TOP_K is False


class TestRetrieveChildFiltersTopK:
    def test_a_size_request_reaches_a_child_that_honors_it(self):
        honoring = _HonoringLeaf()
        parent = _Parent(children=[honoring])

        parent.retrieve_child(honoring, "q", 3)

        assert honoring.received == [3]

    def test_a_size_request_to_a_child_that_ignores_it_is_refused(self):
        ignoring = _IgnoringLeaf()
        parent = _Parent(children=[_HonoringLeaf()])

        with pytest.raises(RAGRetrieverError, match="cannot honor"):
            parent.retrieve_child(ignoring, "q", 3)

        assert ignoring.received == []

    def test_no_override_is_passed_through_as_none(self):
        honoring = _HonoringLeaf()
        ignoring = _IgnoringLeaf()
        parent = _Parent(children=[honoring])

        parent.retrieve_child(honoring, "q", None)
        parent.retrieve_child(ignoring, "q", None)

        assert honoring.received == [None]
        assert ignoring.received == [None]


class TestCHILDPARENTDeclaration:
    def test_a_concrete_composite_without_child_parent_is_rejected(self):
        with pytest.raises(TypeError, match="CHILD_PARENT"):

            class _NoParent(CompositeRetriever):
                HONORS_TOP_K = True

                DESCRIPTION = MultilingualString(
                    en="Test retriever.",
                    es="Recuperador de prueba.",
                    pt="Recuperador de teste.",
                    de="Testabrufer.",
                    zh="测试检索器。",
                )

                def retrieve(self, query: str, top_k: int | None = None):
                    return RetrievalResult([], self.build_trace_node([]))


class TestChildParentRuleInConstructorAndAdd:
    def test_the_constructor_rejects_a_child_outside_the_parent(self):
        with pytest.raises(RAGReferenceValidationError):
            _ScorerParent(children=[_IgnoringLeaf()])

    def test_the_error_is_also_a_value_error(self):
        assert issubclass(RAGReferenceValidationError, ValueError)

    def test_add_rejects_a_child_outside_the_parent(self):
        parent = _ScorerParent(children=[_Scorer()])

        with pytest.raises(RAGReferenceValidationError):
            parent.add(_IgnoringLeaf())

    def test_add_accepts_a_child_inside_the_parent(self):
        parent = _ScorerParent(children=[_Scorer()])

        parent.add(_Scorer())

        assert len(parent._children) == 2


class TestCompositesRefuseSizeRequests:
    def test_parallel_refuses_a_size_request(self):
        parallel = ParallelRetriever(
            children=[_HonoringLeaf()], merge_strategy="round_robin"
        )

        with pytest.raises(RAGRetrieverError):
            parallel.retrieve("q", top_k=3)

    def test_sequential_refuses_a_size_request(self):
        first = _BroadScorer()
        sequential = SequentialRetriever(children=[first, _Scorer()])

        with pytest.raises(RAGRetrieverError):
            sequential.retrieve("q", top_k=3)

        assert first.received == []


def _concrete_classes(base):
    """Yield every concrete DashAI subclass of ``base``, depth first."""
    for sub in base.__subclasses__():
        yield from _concrete_classes(sub)
        is_concrete = not getattr(sub.retrieve, "__isabstractmethod__", False)
        if is_concrete and sub.__module__.startswith("DashAI."):
            yield sub


class TestEveryNonHonoringRetrieverRefusesTopK:
    def test_each_concrete_non_honoring_retriever_refuses_an_override(self):
        classes = [c for c in _concrete_classes(BaseRetriever) if not c.HONORS_TOP_K]
        names = {c.__name__ for c in classes}

        assert {
            "MMRRerankerRetriever",
            "ParallelRetriever",
            "SequentialRetriever",
            "AgenticSingleRetriever",
            "AgenticRerankerRetriever",
            "AgenticEnsembleRetriever",
        } <= names
        for cls in classes:
            retriever = object.__new__(cls)
            with pytest.raises(RAGRetrieverError):
                retriever.retrieve("q", top_k=3)


class TestHonorsTopKMustBeDeclaredByTheDefiner:
    def test_an_override_without_its_own_declaration_is_rejected(self):
        with pytest.raises(TypeError, match="_Overrides defines retrieve"):

            class _Overrides(_HonoringLeaf):
                def retrieve(self, query: str, top_k: int | None = None):
                    return RetrievalResult([], self.build_trace_node([]))


class TestAgenticLoopsRecordTheAppliedSize:
    def test_a_child_that_honors_top_k_applies_the_request(self):
        assert _Scorer().effective_size(5) == 5

    def test_a_child_that_ignores_top_k_applies_none(self):
        assert _IgnoringScorer().effective_size(5) is None
        assert _Scorer().effective_size(None) is None

    def test_an_agentic_child_that_ignores_top_k_is_accepted_at_construction(self):
        AgenticSingleRetriever.check_child_class(0, _IgnoringScorer)
        AgenticRerankerRetriever.check_child_class(0, _IgnoringScorer)


class _TupleLeaf(BaseRetriever):
    """Leaf that breaks the retrieve contract by returning a bare tuple."""

    HONORS_TOP_K = False

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None):
        return [], {}


class TestRetrieveChildValidatesResult:
    def test_a_child_returning_a_tuple_is_rejected_with_its_class_and_type(self):
        parent = _Parent(children=[_HonoringLeaf()])

        with pytest.raises(
            RAGRetrieverError,
            match=r"_TupleLeaf\.retrieve\(\) must return a RetrievalResult, got tuple",
        ):
            parent.retrieve_child(_TupleLeaf(), "q", None)


class TestSequentialFirstChild:
    def test_retrieve_with_no_children_raises_empty_children_error(self):
        retriever = SequentialRetriever(children=[_BroadScorer(), _Scorer()])
        retriever._children.clear()

        with pytest.raises(
            RAGRetrieverEmptyChildrenError,
            match="has no children",
        ):
            retriever.retrieve("q")
