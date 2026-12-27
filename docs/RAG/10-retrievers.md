# Retrievers: Framework and Unit Retrievers

This page owns the retriever **framework** (the contract, the shared
parameters, identity and persistence, the trace payload and retrieve-then-expand), plus the **unit** retrievers that actually search an index: dense embeddings,
TF-IDF, BM25 and the cross-encoder re-ranker.

Composite retrievers (sequential, parallel, MMR, agentic) are in
[`11-composite-and-agentic-retrievers.md`](./11-composite-and-agentic-retrievers.md)
and are mentioned here only where the contract requires it. The optional pool
re-ranker lives in
[`12-query-transformation.md`](./12-query-transformation.md); the UI that renders
traces in
[`19-frontend-documents-and-trace.md`](./19-frontend-documents-and-trace.md).

| Path                        | Contents |
| --------------------------- | -------- |
| `retrievers/base_retriever.py` | `BaseRetriever`: contract, expansion, schema summary |
| `retrievers/unit_retriever.py` | `UnitRetriever`: leaf base, child API, `_check_infra` |
| `retrievers/capabilities.py` | `ChunkScorer` and `ChunkVectorScorer` (§9) |
| `retrievers/retrieval_expansion.py` | shared schema and constants (the window and merge helpers are in `base_retriever.py`) |
| `retrievers/retrieval_result.py` | `RetrievalResult`, `TraceNode`, `TraceExtension` and the per-technique TypedDicts |
| `retrievers/trace_utils.py` | `chunk_ref`, the reference join key |
| `retrievers/persistence.py` | `SparsePersistence`, `DensePersistence` |
| `retrievers/persistence_signature.py` | the query-time-free identity of a configuration |
| `models/RAG/component_references.py` | class lookup and subclass checks for references (`resolve_component_class`, `resolve_subclass`, `component_is_subclass_of`, `map_params`); outside `retrievers/` |
| `retrievers/retriever_factory.py` | `RetrieverFactory` (Phase 1, no I/O) |
| `retrievers/similarity/` | `BaseSimilarityMetric` + cosine / euclidean / manhattan |
| `retrievers/dense/`, `sparse/`, `cross_encoder/` | the unit retrievers of §6–§8 |
| `retrievers/enums.py` | `MergeStrategy` (parallel retriever only) |

Load-bearing invariants of the layer:

1. `retrieve()` returns a `RetrievalResult`: the chunks and a typed `TraceNode`.
2. A chunk's reference is `f"{chunk.document_id}_{chunk.document_position}"`,
   and that same string keys the pipeline's `Dict` output row.
3. Query-time parameters never enter a retriever's persistence identity.
4. Distances are the ranking score: **lower is more relevant** everywhere.
5. `inject_infra()` runs after schema validation, never inside `__init__`.

---

## 1. The retriever contract

### 1.1 Two roles

`BaseRetriever(ConfigObject, ABC)` (`retrievers/base_retriever.py`) implements
the *Component* role of the GoF Composite pattern; its two direct subclasses are
the other two roles.

```mermaid
classDiagram
    direction TB
    class BaseRetriever
    class UnitRetriever
    class SparseRetriever
    class TFIDFRetriever
    class BM25Retriever
    class DenseEmbeddingRetriever
    class CompositeRetriever
    class CrossEncoderRetriever
    class SentenceTransformerCrossEncoder
    class ChunkScorer
    class ChunkVectorScorer
    class MMRRerankerRetriever
    BaseRetriever <|-- UnitRetriever
    BaseRetriever <|-- CompositeRetriever
    UnitRetriever <|-- SparseRetriever
    SparseRetriever <|-- TFIDFRetriever
    SparseRetriever <|-- BM25Retriever
    UnitRetriever <|-- DenseEmbeddingRetriever
    CompositeRetriever <|-- CrossEncoderRetriever
    CrossEncoderRetriever <|-- SentenceTransformerCrossEncoder
    CompositeRetriever <|-- MMRRerankerRetriever
    BaseRetriever <|-- ChunkScorer
    ChunkScorer <|-- ChunkVectorScorer
    ChunkVectorScorer <|-- TFIDFRetriever
    ChunkVectorScorer <|-- BM25Retriever
    ChunkVectorScorer <|-- DenseEmbeddingRetriever
    ChunkVectorScorer <|-- CrossEncoderRetriever
    ChunkScorer <|-- MMRRerankerRetriever
    class SequentialRetriever
    CompositeRetriever <|-- SequentialRetriever
    ChunkScorer <|-- SequentialRetriever
    class AgenticRerankerRetriever
    ChunkScorer <|-- AgenticRerankerRetriever
```

`UnitRetriever` is the leaf: "A unit retriever cannot contain children; it is
the leaf node in the Composite design pattern. Concrete subclasses must be
either sparse or dense retrievers." `CompositeRetriever` holds `children` and is
documented in [`11`](./11-composite-and-agentic-retrievers.md). Every concrete
retriever that can score a pool it did not retrieve also inherits `ChunkScorer`,
and one that also returns a vector per chunk inherits `ChunkVectorScorer` (§9).
Both are `BaseRetriever` subtypes, so the class hierarchy is what marks a scorer.

Component metadata: `TYPE = "Retriever"`, `COLOR = "#9C27B0"`,
`ICON = "Search"`, and multilingual `DISPLAY_NAME`, `DESCRIPTION`,
`CATEGORY` is set by the family base classes: `BaseRetriever` ("Other retrievers"),
`SparseRetriever` ("Keyword retrievers"), `DenseEmbeddingRetriever` ("Dense
retrievers"), `CompositeRetriever` ("Composite retrievers") and `LLMJudgedComposite`
("LLM retrievers", inherited by the agentic classes). `get_metadata()` is a classmethod the registry
calls at registration time; it returns `{"icon", "category"}` plus
`"representation"` when `REPRESENTATION` is not `None` and
`"schema_summary_parameters"` when `_get_main_parameters()` is non-empty.

`REPRESENTATION: ClassVar[MultilingualString | None] = None` holds a per-class
template with these placeholders: `{param}` resolves to a direct parameter (a
component reference renders as the nested **class name**), `{nested.param}`
resolves inside the referenced component. The frontend tolerates missing values;
the backend only renders the template for the trace (§4.4).

### 1.2 Lifecycle

```text
__init__(**kwargs) → inject_infra(...) → init_model() → retrieve(query) → close()
```

`RetrieverFactory.create` validates the configuration against the class schema
(`SCHEMA.model_validate`), fills the nested component references, constructs the
instance, injects the infrastructure, and then stores a deep copy of the raw
configuration with `set_trace_params`. The setup service calls `init_model()`
after the factory returns, and the pipeline calls `close()` when the retrieval
stage ends.

`BaseRetriever.__init__` sets `_db_id = None`, `_trace_params = {}`,
`chunks = None` and `documents = {}`. It pops `enable_retrieve_then_expand`
(default `False`) and `expand_window` (default `3`), stores both as attributes so
they never reach `self.params`, and finally sets `self.params = kwargs`, the
technique-specific parameters only. The constructor does not validate these
values: the schema does, and the constructor assumes validated input.

`init_model()` is called by the setup service **after** `inject_infra()`.
Subclasses restore saved state or compute initial state. The base raises
`NotImplementedError` (see §1.5). `close()` is the lifecycle hook called by the
pipeline when the retrieval stage ends. The default does nothing; subclasses
holding a model override it and must keep the call idempotent.

### 1.3 `retrieve`

```python
@abstractmethod
def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
```

Every concrete retriever implements this signature. `top_k=None` means the
configured size. A class applies a non-`None` override only when it declares
`HONORS_TOP_K = True`; any other class raises `RAGRetrieverError` when it is given
one (§2.4).

`retrieve()` returns a frozen `RetrievalResult` (`retrievers/retrieval_result.py`)
with two fields:

* `chunks: List[Chunk]`, ordered by relevance (ascending distance). Unit
  retrievers return the live corpus `Chunk` objects, unless retrieve-then-expand
  replaced them with windows.
* `trace: TraceNode`, the JSON-serializable node describing this run.

A `TraceNode` always carries `name` (the class name), `chunks` (the references
`"<document_id>_<position>"`, in retrieval order) and `schema_summary`. It carries
`description` and `representation` when the class has them. Techniques add their
own keys through a `TraceExtension` (the full key list is in §4.1). The node is
built by `BaseRetriever.build_trace_node(chunks, extension)`. A composite ends
`retrieve` through `CompositeRetriever._result`, which nests its children's nodes
under `children`. An extension may not name a canonical key: that raises
`ValueError`.

Every retriever returns its chunks through `_finalize_retrieval`, which merges
overlapping chunks and applies retrieve-then-expand (§5).

### 1.4 `inject_infra`

```python
def inject_infra(self, env_RAG_path, chunks, persistence,
                 documents: Dict[int, SourceDocument] | None = None) -> None
```

Assigns `env_RAG_path`, `chunks` (`Dict[int, Dict[int, Chunk]]`: document id,
then document position), `_persistence`, `documents or {}`, then runs
`_validate_chunks_dict()`, which raises `ValueError` with exactly these messages:

| Condition | Message |
| --------- | ------- |
| not a dict | `"Chunks must be a dictionary."` |
| doc key not int | `"Document ID {doc_id} must be an integer."` |
| inner value not dict | `"Chunks for document ID {doc_id} must be a dictionary."` |
| chunk key not int | `"Chunk ID {chunk_id} in document ID {doc_id} must be an integer."` |
| not a `Chunk` | `"Chunk {chunk_id} in document ID {doc_id} must be an instance of Chunk."` |
| `chunk.document_id != doc_id` | `"Chunk {chunk_id} document_id {a} != doc ID {b}."` |

`UnitRetriever.inject_infra` first type-checks
`isinstance(persistence, (SparsePersistence, DensePersistence))` and otherwise
raises `TypeError(f"Expected SparsePersistence or DensePersistence, got {type(persistence).__name__}")`,
then delegates to the base, so the corpus validation still runs. Composites
accept `persistence=None`: a composite has no fitted state of its own.
`persistence` is also a read/write property over `_persistence`.

### 1.5 Children, save/load, ids

| Member | `BaseRetriever` | `UnitRetriever` | `CompositeRetriever` |
| ------ | --------------- | --------------- | -------------------- |
| `add(child)` | `NotImplementedError` | `TypeError` "… is a unit retriever and cannot contain children." | appends |
| `remove(child)` | `NotImplementedError` | same `TypeError` | `list.remove` |
| `get_children()` | `[]` | `[]` | `list(self._children)` |
| `init_model()` | `NotImplementedError` | overridden by `TFIDFRetriever`, `BM25Retriever`, `DenseEmbeddingRetriever`, `CrossEncoderRetriever` | explicit no-op |
| `save(filename="")` | `NotImplementedError` | sparse overrides; the cross-encoder overrides and raises `NotImplementedError`; dense inherits the base | explicit no-op |
| `load(filename="")` | `NotImplementedError` | sparse overrides return `bool`; the cross-encoder overrides and raises `NotImplementedError` (its concrete subclass overrides it again); dense inherits the base | explicit no-op |

A unit never gets a `children` key in its schema summary, because `get_children()`
returns `[]`. The sparse overrides of `save()` and `load()` take no `filename`, and
`load()` returns `bool`: `init_model` uses it as `if not self.load(): self._fit()`.
That signature differs from the base's, so a caller holding a `BaseRetriever`
cannot rely on the base signature for sparse retrievers.

The sparse family implements `save()` and `load()`. `CrossEncoderRetriever`
overrides both only to refuse them (its model is not persisted), and its
sentence-transformer subclass overrides `load()` to initialise the model; that
subclass's `inject_infra` calls `load()`, and so does `init_model`, which it
inherits from `CrossEncoderRetriever`. `DenseEmbeddingRetriever`
implements neither: its state is the embedding matrices and the vector index,
written through `prepare_save` and `save_rows` (§3.6).

`get_id()`/`set_id(id)` manage the database id; `set_id` is one-shot and raises
`RAGWorkflowError(f"ID is already set to {self._db_id}, cannot reassign to {id}.")`
on a second call.

### 1.6 `retrieval_top_k`, `score_chunks`, `_check_infra`

```python
@property
def retrieval_top_k(self) -> int:
    # Maximum number of chunks this retriever returns.
```

`BaseRetriever.retrieval_top_k` is not abstract. Its body raises
`NotImplementedError`, and every concrete retriever overrides it. Unit retrievers
return `self._top_k`. `ParallelRetriever` returns the sum of its children's values,
`SequentialRetriever` returns its last child's value, the agentic loops return
their `max_chunks`, and the other composites return their own configured value.

`score_chunks(chunk_ids, query)` is not declared on `BaseRetriever`. It is
abstract only on `ChunkScorer` (§9), so a retriever that does not score has no
such method.

`UnitRetriever._check_infra()` raises when the infrastructure is missing. Dense
retrieval and scoring call it first:

```python
if self._persistence is None:
    raise RAGRetrieverError(
        f"{self.__class__.__name__}: infrastructure not injected. "
        "Call inject_infra() before retrieve().")
```

Sharp edge: `UnitRetriever` does not initialise `_persistence` in `__init__`, so
calling `retrieve()` before `inject_infra()` raises `AttributeError`, not this
error.

### 1.7 Schema summary

`get_schema_summary()` returns a recursive, JSON-serializable description. Every
trace node carries it as `schema_summary`. The agentic evaluator's catalog is
`RetrieverCatalog = Dict[int, SchemaSummary]`, which maps 1-based indices to
summaries (`retrievers/agentic_evaluation_contract.py`).

```python
{"class": type(self).__name__,
 "params": {label: json_safe(value), ...},   # unresolved and None omitted
 "children": [<SchemaSummary>, ...]}          # only when children exist
```

Each `(label, dotted_path)` comes from the class's `_get_main_parameters()` (the
base returns `{}`). `get_schema_summary_parameters()` returns a copy of that
mapping, and the frontend receives it as `schema_summary_parameters`. Paths resolve
only against the raw configuration snapshot that `RetrieverFactory.create` stored
with `set_trace_params` (a deep copy kept in `_trace_params`). A retriever built
without the factory has no snapshot, so all of its placeholders are unresolved.

`_resolve_parameter` reads the first segment from the snapshot and walks each
further segment through component references (their `params`) and plain dicts.
A path that ends on a component reference is rendered as that component's class
name. Values pass through `_json_safe` (enums become their `.value`, tuples become
lists). Composite children are summarised through `get_children()`. Recursion
stops at `_MAX_SCHEMA_SUMMARY_DEPTH = 32`, where a node reports no `children`.

---

## 2. Parameters every retriever shares

### 2.1 Retrieve-then-expand

The only schema genuinely shared by every retriever is
`RetrievalExpansionSchema` (`retrievers/retrieval_expansion.py`):

| Field | Type | Placeholder | Class default |
| ----- | ---- | ----------- | ------------- |
| `enable_retrieve_then_expand` | `StrictBool` | `False` | `False` |
| `expand_window` | `int_field(ge=1, le=32, strict=True)` | `3` | `3` |

Aliases: "Retrieve then expand" / "Expansion window" (en/es/pt/de/zh). The
`expand_window` description states the semantics outright: "Total number of
chunks in the expanded window, the retrieved one included. Odd values are centred
exactly on the retrieved chunk; even values keep the extra chunk after it.
Windows never leave the document, and overlapping windows merge into one
concatenated chunk."

Both fields carry class-level defaults, which is what makes them optional in a
payload; `placeholder=` only seeds the generated form. The field types are strict: the flag is
`StrictBool`, and the window is `int_field(ge=1, le=32, strict=True)`. There is no
custom validator; a value of the wrong type is rejected by pydantic's own
validation error.

The rationale: a lax pydantic model would accept `"false"`, `0` or `None` for the
flag, turn `True` into `1`, truncate `3.0` or parse `"3"`. The schema is the only
gate: the retriever constructor assumes validated input and does not check these
values again.

Every retriever schema inherits `RetrievalExpansionSchema`, whose
`model_config = ConfigDict(extra="forbid")` applies to all of them. A parameter the
schema does not declare is a configuration error, never silently dropped.

Constants: `ENABLE_FIELD = "enable_retrieve_then_expand"`,
`WINDOW_FIELD = "expand_window"`, `DEFAULT_ENABLE_RETRIEVE_THEN_EXPAND = False`,
`DEFAULT_EXPAND_WINDOW = 3`, `MAX_EXPAND_WINDOW = 32`,
`EXPANDED_CHUNK_SEPARATOR = " "`. The cap "bounds how much prompt context a
window may add, which the session's context budget multiplies out".

### 2.2 `top_k`

`top_k` is **not** on the base class; each concrete retriever declares it (or
derives it), all with the same seed of `5`:

| Class | Declaration | Effective bound |
| ----- | ----------- | --------------- |
| `DenseEmbeddingRetriever` | `int_field(gt=0)` | ≥ 1 |
| `TFIDFRetriever`, `BM25Retriever` | `int_field(ge=1)` | ≥ 1 |
| `MMRRerankerRetriever` | `int_field(gt=0)` | ≥ 1 |
| `SentenceTransformerCrossEncoderRetriever` | `int_field(gt=0)` | ≥ 1 |

`gt=0` and `ge=1` are equivalent for integers; both spellings exist. Composites
without their own `top_k` derive it (parallel: sum of children; sequential: last
child). Only the schema validates it: a per-call override is not checked by unit
retrievers (see §12.2). Whether a retriever applies an override at all is declared
by `HONORS_TOP_K` (§2.4).

### 2.3 `NON_PERSISTENT_PARAMS`

```python
NON_PERSISTENT_PARAMS: ClassVar[Tuple[str, ...]] = (ENABLE_FIELD, WINDOW_FIELD)
```

These "act only at query time and never change what is stored for this retriever.
They are left out of its persistence signature, so changing them reuses the
fitted state instead of re-indexing." Subclasses extend the tuple:

| Class | Adds |
| ----- | ---- |
| `UnitRetriever`, `CompositeRetriever` | base only |
| `DenseEmbeddingRetriever` | `top_k` |
| `TFIDFRetriever`, `BM25Retriever` | `similarity_function`, `top_k` |
| `CrossEncoderRetriever` | `top_k` |
| `SentenceTransformerCrossEncoderRetriever` | `model_name` |
| `ParallelRetriever` | `merge_strategy` |
| `MMRRerankerRetriever` | `mmr_lambda`, `top_k` |
| `LLMJudgedComposite` | `function_call_max_trials`, `prompt`, `llm_model` |
| `AgenticRetriever` | `max_iters`, `max_chunks` (plus the `LLMJudgedComposite` keys) |
| `AgenticRerankerRetriever` | `k1`, `top_k` (plus the `LLMJudgedComposite` keys) |

Two comments state the reason. Dense: "`top_k` is applied to the search results at
query time. The vector database stays in the signature, resolved through its own
declaration: its query-time knobs (and, in memory, its metric) are left out there."
BM25: "The distance metric and `top_k` are applied at
query time; the vectorizer and the BM25 weights shape the fitted matrix."
Persisting a query-time knob would make "tuning a query-time knob force a
re-index".

### 2.4 `HONORS_TOP_K`

`HONORS_TOP_K` is a class attribute that states whether a retriever's `retrieve()`
applies the `top_k` override its caller passes. Declare it in the body of the class
that defines `retrieve`:

```python
class MyRetriever(UnitRetriever, ChunkScorer):
    HONORS_TOP_K = True  # retrieve() applies the top_k argument it receives
```

* `True`: `retrieve()` applies a non-`None` `top_k` to its output size.
* `False`: the retriever owns its output size. A non-`None` `top_k` raises
  `RAGRetrieverError`.

The built-in retrievers declare the following (each value is the one in the class
body of the class that defines `retrieve`):

| Retriever | Defined in | `HONORS_TOP_K` |
| --------- | ---------- | -------------- |
| `TFIDFRetriever` | `retrievers/sparse/tfidf_retriever.py` | `True` |
| `BM25Retriever` | `retrievers/sparse/bm25_retriever.py` | `True` |
| `DenseEmbeddingRetriever` | `retrievers/dense/dense_embedding_retriever.py` | `True` |
| `CrossEncoderRetriever` (and `SentenceTransformerCrossEncoderRetriever`) | `retrievers/cross_encoder/cross_encoder_retriever.py` | `True` |
| `MMRRerankerRetriever` | `retrievers/composite/mmr_reranker_retriever.py` | `False` |
| `SequentialRetriever` | `retrievers/composite/sequential_retriever.py` | `False` |
| `ParallelRetriever` | `retrievers/composite/parallel_retriever.py` | `False` |
| `AgenticSingleRetriever` | `retrievers/composite/agentic_single_retriever.py` | `False` |
| `AgenticEnsembleRetriever` | `retrievers/composite/agentic_ensemble_retriever.py` | `False` |
| `AgenticRerankerRetriever` | `retrievers/composite/agentic_reranker_retriever.py` | `False` |

**Enforcement.**

1. *Class definition.* `BaseRetriever.__init_subclass__` raises `TypeError` when
   the class that defines `retrieve` does not declare `HONORS_TOP_K` in its own
   body. An inherited value does not count, and an intermediate class whose
   `retrieve` is still abstract is not checked. The same hook requires a
   `DESCRIPTION` somewhere below `BaseRetriever`.
2. *Refusal.* `BaseRetriever._check_top_k_honored(top_k)` raises `RAGRetrieverError`
   when a non-`None` override reaches a retriever whose `HONORS_TOP_K` is `False`.
   Parallel, Sequential, MMR and the agentic classes call it first. The agentic
   loops refuse an override on their own `retrieve`.
3. *Forwarding.* `CompositeRetriever.retrieve_child(child, query, top_k)` forwards a
   size only to a child whose `HONORS_TOP_K` is `True`. For any other child it
   raises `RAGRetrieverError`, so a size is never dropped silently. The built-in
   composites refuse their own override before forwarding, so this check is the
   second line of defence.
4. *Agentic loops treat the size as a hint.* The loops pass each child
   `child.effective_size(requested)` (`BaseRetriever.effective_size`). That returns
   the request when the child honors `HONORS_TOP_K`, and `None` otherwise, which
   means the child applies its own configured size. The loops record both values:
   - `AgenticSingleRetriever` round entries hold `requested_top_k` and
     `applied_top_k` (in `rounds`).
   - `AgenticEnsembleRetriever` consultation entries hold `requested_top_k` and
     `applied_top_k` (in each round's `calls`).
   - `AgenticRerankerRetriever` writes only `applied_top_k` on its own node: its
     request is its own `k1`, and the node records the size the child applied for
     it.

The pipeline calls `retrieve(query)` without an override, so only composites pass
one.

**Plugin authors** declare `HONORS_TOP_K` in the body of their own class, next to
`retrieve`. The definition raises `TypeError` at import time otherwise.

---

## 3. Identity and persistence

### 3.1 The signature algorithm

`persistence_signature(model_class, params, registry)`
(`retrievers/persistence_signature.py`) returns the configuration minus the
class's `NON_PERSISTENT_PARAMS`, resolved recursively:

1. The ignored keys are the nearest `NON_PERSISTENT_PARAMS` declaration in the
   class's MRO. Each class's own `__dict__` is read (`NON_PERSISTENT_ATTRIBUTE`).
   "A class without a declaration (converters, similarity functions, language
   models) keeps all of its parameters, because nothing is known to be query-time
   only."
2. For each `key` in `sorted(mapping)`, skip `key` when it is in the ignored tuple
   **at that level only**, and store `value_signature(mapping[key])`.
3. `value_signature` dispatch, in order:
   * `is_component_ref(value)`: replace `params` with
     `persistence_signature(nested_class, params, registry)`, where the nested
     class's own declaration applies. Other keys of the reference are kept and
     sorted.
   * `dict`: recurse with no exclusions, keys sorted.
   * `list`: a new list, **order preserved**.
   * anything else: unchanged.
4. An unknown component name raises
   `RAGComponentNotFoundError(f"Component '{name}' not found in registry")`, from
   `resolve_component_class` (`models/RAG/component_references.py`). A value that is not a
   `{component, params}` reference raises
   `ValueError(f"Expected a {{component, params}} reference, got {reference!r}.")`
   from `reference_signature`.

The result is a new mapping; the input is never mutated. Determinism is the point:
"Mappings are returned with their keys sorted at every level, while lists keep
their order. The signature is compared as JSON text by the database natural-key
lookups, so two configurations that differ only in key order must serialise
identically." The dispatch does not canonicalise tuples, sets or enum values: an
`Enum` parameter is passed through, so its `repr` participates in the JSON text.

Because the dense retriever's `vector_database` is a nested component reference,
the vector database's own `NON_PERSISTENT_PARAMS` decide which of its parameters
enter the signature (§6).

### 3.2 Where it is used

```text
params → persistence_signature(...) → identity
identity ─┬─► rag_sparse_retriever / rag_dense_retriever natural-key lookup
          ├─► sparse artifact folder hash
          └─► persisted `parameters` column of the detail row
```

`RetrieverSetupService.setup_unit()` computes `identity_params` and uses it for the
cache lookup and the persisted row, while the live model is still built from the
**full** params, "so toggling them never forces a re-index". The dense path keys
the embedding-model row with the embedding reference's own
`reference_signature(...)["params"]`: "Query-time/speed knobs (e.g. `batch_size`)
must not key the embedding row, or changing them would re-embed every document."
`cleanup_service` and `index_status_service` reuse the same helpers.

### 3.3 Database natural keys

| Table | Columns | Constraint |
| ----- | ------- | ---------- |
| `rag_retriever` (bridge) | `id`, `class_name`, `pipeline_id` (FK `rag_pipeline.id`, CASCADE) | none (one row per persisted retriever) |
| `rag_sparse_retriever` | `id`, `bridge_id` (FK `rag_retriever.id`), `chunk_set_id` (FK `rag_chunk_set.id`), `class_name`, `parameters` (JSON), `storage_folder` | `UniqueConstraint("class_name", "parameters", "chunk_set_id", name="uix_rag_sparse_retriever")` |
| `rag_dense_retriever` | as sparse, plus `embedding_model_id` (FK `rag_embedding_model.id`) and a nullable `vector_index_folder` | `UniqueConstraint("class_name", "parameters", "chunk_set_id", "embedding_model_id", name="uix_rag_dense_retriever")` |
| `rag_retriever_child` | `id`, `parent_id`, `child_id` (both FK `rag_retriever.id`), `child_order` | `UniqueConstraint("parent_id", "child_order", name="uix_retriever_child_order")` |

`rag_retriever` is the canonical identity row for every retriever, unit or
composite; it has **no unique constraint**, so deduplication happens in the
sub-tables or, for composites, in `save_composite`, which returns the existing
root when the pipeline already holds the same class over the same ordered child
ids. `parameters` stores the persistence signature, not the raw configuration.

Broad lookups (`find_sparse`, `find_dense`) sort the dict first
(`dict(sorted(parameters.items()))`) and filter by
`(class_name, parameters, chunk_set_id)`; the dense lookup relies on
`chunk_set_id` to disambiguate because two dense configurations over one chunk
set differ in `parameters` anyway (the embedding reference is part of the
signature). Related: `rag_embedding_model` is unique on
`("class_name", "parameters")` (`uix_rag_embedding_model_class_params`) and is
the row `reference_signature` keys; `rag_embedding_matrix` stores one row per
`(document_id, chunk_set_id, embedding_model_id)` with `storage_folder` and
`matrix_shape` (`JSON NOT NULL`).

### 3.4 Content-addressed folders

```text
RAG root/
├── sparse_retrievers/
│   └── sparse_retriever_id-<16 hex>/
│       ├── tfidf_vectorizer.pkl  | bm25_vectorizer.pkl
│       ├── tf_idf_matrix.pkl     | bm25_tf_matrix.pkl, bm25_matrix.pkl
│       └── matrix_row_to_chunk_id.pkl | bm25_row_to_chunk_id.pkl
├── embeddings/
│   └── doc_id-<doc>__content-<16 hex>__embedding_model_id-<id>/
│       └── embeddings.npy
└── vector_indexes/
    └── vector_index-<16 hex>/          # only for a vector database that persists its index
```

The folder names are declared in `services/RAG/storage_layout.py`
(`SPARSE_RETRIEVERS_DIRNAME = "sparse_retrievers"`, `EMBEDDINGS_DIRNAME =
"embeddings"`, `VECTOR_INDEXES_DIRNAME = "vector_indexes"`). The prefixes and file
names live with their family: `SPARSE_FOLDER_PREFIX = "sparse_retriever_id-"`
(`sparse/sparse_retriever.py`), `EMBEDDINGS_FILENAME = "embeddings.npy"` and
`VECTOR_INDEX_DIR_PREFIX = "vector_index-"` (`dense/dense_embedding_retriever.py`).
`identity_token` (`models/RAG/utils.py`) is the first `IDENTITY_TOKEN_LENGTH = 16`
hex characters of the SHA-256 of `json.dumps(payload, sort_keys=True)`.

Sparse identity (`SparseRetriever.build_persistence`):

```python
identity = identity_token({
    "class_name": cls.__name__,
    "params": dict(sorted(persistence_signature(cls, params, service.registry).items())),
    "corpus": build_corpus_content_hash(service.chunks),
    "chunking": service.chunking_key,
})
folder = service.artifact_folder(SPARSE_RETRIEVERS_DIRNAME,
                                 f"{SPARSE_FOLDER_PREFIX}{identity}")
```

`build_corpus_content_hash` (`services/RAG/utils.py`) is a SHA-256 over, per
document in ascending id order and per chunk in ascending position order,
`json.dumps({"document_id", "document_position", "hash"}, sort_keys=True)` plus
`b"\n"`. Chunk database ids are excluded: they are per-session rowids that
"identify nothing about the content". `Chunk.hash` is `sha256(text)`.

Embedding matrices (`DenseEmbeddingRetriever._matrix_dir_for`):

```python
content_key = identity_token({
    "corpus": build_corpus_content_hash({doc_id: document_chunks}),
    "chunking": service.chunking_key,
})
folder = DenseEmbeddingRetriever.matrix_dir_name(doc_id, content_key, embedding_model_id)
# doc_id-{doc_id}__content-{content_key}__embedding_model_id-{embedding_model_id}
```

with a legacy fallback: while the content folder holds no `embeddings.npy`, the
old `doc_id-{doc}__chunk_set_id-{set}__embedding_model_id-{id}` folder
(`LEGACY_MATRIX_DIR_FORMAT`) is used if it does hold one, "so the first answer
after an upgrade does not embed the documents again".

The vector index (`DenseEmbeddingRetriever._vector_index_dir`) is addressed by the
chunk set id, the corpus hash, the chunking key, the embedding model id and the
vector database's persistence signature. It is `None` when the vector database does
not persist its index (`PERSISTS_INDEX`). Unlike the matrices, it is not shared
between sessions: its rows are addressed by the chunk set's ordinals.

Invalidation is **by identity only**: different corpus, chunking key, class or
persisted parameters ⇒ different folder ⇒ refit. There is no version field, no
mtime check and no schema stamp.

### 3.5 Row → chunk rebinding

The artifacts store ids, not text, so a folder written by one session can be
loaded by another.

**Sparse.** The persisted map is `{matrix_row: Chunk.id}`. `load()` accepts it only
when `_row_map_matches_corpus` confirms it equals `row_map_for_corpus()`, which maps
each row to `chunk.id` over `_ordered_chunks()`: chunks ordered by document id
ascending, then position ascending. On a match, `init_model()` sets
`_chunk_lookup = _chunks_by_id()`, binding those ids to **this** session's `Chunk`
objects, so "the chunk text is read from the chunk set rather than kept in the
retriever files". A mismatch logs and refits.

**Dense.** There is no persisted row map. `init_vector_index()` builds
`_chunk_key_by_id` (chunk id to `(document id, position)`) from the current corpus,
and the rows follow `(document id asc, position asc)`, the order the writer used.
A saved index is loaded when the persistence's index folder holds a completed one
(`load_vector_index`). Its stored `(document id, position)` keys must equal the rows
of the current chunk set, or `RAGVectorIndexLoadError` is raised. A folder with no
completed index makes the retriever build one from the stacked `embeddings.npy`
matrices. Two sessions over the same corpus therefore line up row
for row.

Because row order is contractual, any new retriever must reproduce it; changing
it would silently mis-associate vectors with chunks across sessions.

### 3.6 Persistence objects and writers

```python
@dataclass
class SparsePersistence:
    model_dir: str | None          # None ⇒ no dump ⇒ train from scratch

@dataclass
class DensePersistence:
    matrix_dirs: dict[int, str]    # document_id → folder holding embeddings.npy
    embedding_model_id: int | None
    vector_index_dir: str | None = None   # None ⇒ the database keeps no index on disk

@dataclass
class CompositePersistence:
    ...                            # no fields: composites persist nothing of their own
```

`SparsePersistence` and `DensePersistence` (`retrievers/persistence.py`) take their
fields without defaults. `SparsePersistence(model_dir=None)` is the "must fit"
signal. `CompositePersistence` declares no fields, and composites receive `None`.

| Artifact | Written by |
| -------- | ---------- |
| Sparse `.pkl` set | `SparseRetriever.prepare_save`, which calls the family's `save()` (`TFIDFRetriever` or `BM25Retriever`) when `needs_save()`, or when the folder is missing |
| Per-document `embeddings.npy` | `DenseEmbeddingRetriever.compute_missing_embeddings` (atomic; run by `init_model`) |
| Vector index | `DenseEmbeddingRetriever._build_index` through `save_vector_index`, when the vector database persists its index |
| `rag_retriever` + detail rows | `RetrieverSetupService._save_unit` through each family's `save_rows` (`DenseEmbeddingRetriever.save_rows` writes `rag_dense_retriever`, including `vector_index_folder`); composites through `RetrieverDBService.save_composite` |
| `rag_embedding_matrix` rows | `DenseEmbeddingRetriever.save_rows`, one row per document, with `matrix_shape` |

Each family's `prepare_save` writes its artifacts inside the same savepoint as its
rows. A failure runs the family's `discard_unsaved`, which removes only what the
attempt wrote (for dense, the vector index folder and the matrix folders it
computed; matrices that were already on disk are kept).

---

## 4. The trace contract

### 4.1 The trace node

`BaseRetriever.build_trace_node(chunks, extension)` builds the node. Every
retriever calls it, directly or through `CompositeRetriever._result`. The node is
the TypedDict `TraceNode` (`retrievers/retrieval_result.py`), and its
technique-specific keys are described by `TraceExtension`.

1. An extension may not name a canonical key. The canonical keys are
   `_CANONICAL_TRACE_KEYS`: `name`, `chunks`, `description`, `representation` and
   `schema_summary`. Naming one raises `ValueError`.
2. `node = {"name": type(self).__name__, "chunks": [chunk_ref(c) for c in chunks]}`.
3. `description` is added when `get_description()` returns a value: the localized
   `DESCRIPTION` the class inherits or declares, with empty languages dropped.
4. `representation` is added when `render_representation()` renders at least one
   language (§4.3).
5. `schema_summary` is always added (§1.7).
6. `node.update(extension)`: the technique keys come last, in the caller's order.

| Key | Present when |
| --- | ------------ |
| `name` | always: the class name |
| `chunks` | always: refs in retrieval order |
| `schema_summary` | always |
| `description` | the class has a `DESCRIPTION` with at least one non-empty language |
| `representation` | `REPRESENTATION` renders at least one language |
| `children` | composites only: the child trace nodes, in execution order |
| `applied_top_k` | `AgenticRerankerRetriever`: the size its child applied |
| `rounds` | the agentic loops: one `AgenticRound` per round (doc 11, §12) |
| `scores` | the cross-encoder, only when it re-scored (`ScoreEntry` list) |
| `selection` | `AgenticRerankerRetriever`: its `RerankSelection` summary |
| `pool` | the pipeline's pool reranker: the refs of every candidate it received |

Agentic round entries (`AgenticRound`) and the ensemble's consultation entries
(`ConsultationEntry`) also carry `requested_top_k` and `applied_top_k`, as described
in §2.4.

### 4.2 `chunk_ref` and the join

```python
def chunk_ref(chunk: Chunk) -> str:
    return f"{chunk.document_id}_{chunk.document_position}"
```

The module docstring calls it the **single source of truth**: the pipeline keys
its chunk map by the exact same string, "so the frontend can join a trace
reference to a chunk's text/record without duplicating the chunk payload. The
join is a LEFT-OUTER lookup: trace nodes may reference chunks that did not
survive to the pipeline's final chunk map … so a missing reference resolves to
nothing and is not an error."

For an expanded unit the ref is that of its **first covered chunk**: expansion
keeps `id`, `page` and `document_position` of the first covered chunk, and only
`text` / `source_positions` cover the window. The references map (`Dict` row):

```json
{ "12_3": { "document_id": 12, "document_name": "report.pdf",
            "document_position": 3, "text": "...", "page": 2,
            "source_positions": null } }
```

### 4.3 Representation rendering

`render_representation()` renders the class's `REPRESENTATION` template in every
language it declares (`get_representation()`). Placeholders resolve through
`_resolve_parameter` against the configuration snapshot (§1.7). Rules:

* `_PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")`: placeholders are dotted paths.
* A placeholder that does not resolve renders as the language's missing-value
  text. `_MISSING_VALUE` is a `MultilingualString` (`en` "not set", `es` "sin
  definir", `pt` "não definido", `de` "nicht gesetzt", `zh` "未设置"), so each
  language uses its own word.
* A template without placeholders is returned as is. A template whose placeholders
  all fail to resolve yields nothing for that language. When no language renders,
  the key is omitted and the frontend falls back to the description.
* A resolved scalar (`str`, `int`, `float`, `bool`) renders through `str()`, and an
  empty string counts as unresolved. A component reference renders as the
  component's class name. Lists, dicts and `None` are unresolved, and a present
  `None` is indistinguishable from a missing parameter.
* A path walks through component references (into their `params`) and through
  plain nested dicts.

### 4.4 The pipeline trace

`RAGPipeline.multi_query_retrieval` builds a **list**:

```json
[ {"query": "...", "retriever": { /* root node */ }},
  {"stage": "rerank", "reranker": { /* node, pool=[refs] */ }} ]
```

One `{query, retriever}` entry per query, in order; the trailing rerank entry
exists only when the transformation stage carries a re-ranker and there are at
least two queries. How `TraceChunksPanel` renders these keys, and how it treats
missing refs, is in
[`19-frontend-documents-and-trace.md`](./19-frontend-documents-and-trace.md).

---

## 5. Retrieve-then-expand

### 5.1 Placement

"Retrieval returns isolated chunks, so an answer that spans a chunk boundary
loses part of its context. Retrieve-then-expand keeps the retrieval untouched
and widens only the **output** of each retriever layer." Three consequences: rank
order is decided before expansion, so expansion never promotes an unranked chunk;
the number of returned **units** can be lower than `top_k` after merging; and,
because nothing indexed changes, the options are excluded from the persistence
identity (§2.3).

```mermaid
flowchart TD
    A["retrieve() final chunk list"] --> B{"enabled and<br/>expand_window > 1?"}
    B -- no --> C["return chunks unchanged"]
    B -- yes --> D["_apply_retrieval_expansion(chunks)"]
```

`_apply_retrieval_expansion` is the only expansion primitive; retrievers call it
through `_finalize_retrieval`, which merges overlaps before and after it, so no
retriever returns repeated text. It resolves a
window per chunk from its `document_position` (ignoring any `source_positions`
it already carries), merges overlapping windows of the same document into one
unit placed at the earliest retrieved order.

Malformed state is an error, never a silent skip. `RAGRetrieverError` is raised
when the retriever has no chunk store (`inject_infra` was not called) while there
are chunks to expand, and when a retrieved chunk's document or position is not in
the chunk store. An empty chunk list is returned as is.

### 5.2 Window bounds

```python
total = len(positions)
if total <= window_size:
    return positions[0], positions[-1]
start_position = max(positions[0], position - (window_size - 1) // 2)
start = min(bisect_left(positions, start_position), total - window_size)
return positions[start], positions[start + window_size - 1]
```

`(window_size - 1) // 2` floors, giving the documented rule:

| `window_size` | Offset before anchor | Extra chunk |
| ------------- | -------------------- | ----------- |
| 1 | 0 | none (anchor only) |
| 2 | 0 | after |
| 3 | 1 | symmetric |
| 4 | 1 | after |
| 5 | 2 | symmetric |

On positions `0..9` with anchor `4`: window 3 covers `3,4,5`, window 4 covers
`3,4,5,6`, window 5 covers `2,3,4,5,6`. Windows clamp at both ends; the
`min(..., total - window_size)` clamp shifts the start back so the window stays
full at the end of a document. Positions may have gaps: the start is resolved in
position space and mapped back through `bisect_left`.

### 5.3 Merging: overlap, order, rebuild

`_merge_by_range(chunks, range_of)` is the one merge primitive. Expansion and the
overlap collapse both use it:

1. An empty input is returned unchanged. Otherwise the chunk store is read, and
   every chunk must be in it: a missing document or position raises
   `RAGRetrieverError`.
2. For each chunk, `range_of(chunk, positions)` gives the inclusive
   `(start, end)` document-position range it covers. Expansion uses
   `_window_bounds`, centred on the chunk's position. `collapse_overlapping_chunks`
   uses the chunk's `source_positions` when it has them, and otherwise its own
   position.
3. Ranges are grouped per document and sorted by start. A range joins the current
   group when its start is at or before the group's end, so the two **share at
   least one position**. Adjacent ranges do not merge.
4. Each group is rebuilt from the stored chunks inside its range by
   `_build_expanded_chunk` (§5.4). The rebuilt chunk takes the earliest retrieval
   order of the chunks it merged, and the output keeps retrieval order.

Two non-obvious results: a merged unit can appear before the chunk that triggered
it, because it takes the earliest contributing index; and a group of one stored
chunk is the corpus object itself. `collapse_overlapping_chunks` returns its input
unchanged when no two chunks of one document overlap.

### 5.4 `_build_expanded_chunk` and `source_positions`

```python
# _merge_by_range picks the stored chunks whose positions fall in the merged range,
# then _build_expanded_chunk(document_id, selected) returns:
first = selected[0]
if len(selected) == 1:
    return first                       # the stored chunk object itself
return Chunk(id=first.id, document_id=document_id,
             document_position=first.document_position,
             text=EXPANDED_CHUNK_SEPARATOR.join(c.text for c in selected),
             page=first.page,
             source_positions=tuple(c.document_position for c in selected))
```

* `id`, `page` and `document_position` describe the **first covered** chunk;
  `text` and `source_positions` describe the window.
* `source_positions is None` means "stored chunk"; a tuple records the positions
  a unit covers (used for the prompt label and the trace).
* A one-chunk window returns the corpus object itself (identity preserved,
  `source_positions` stays `None`), so callers must not assume a synthetic
  object.
* The separator is a single space.

### 5.5 Multi-query retrieval

```python
for query in queries:
    result = self.retriever.retrieve(query)          # RetrievalResult
    retrieved_lists.append(result.chunks)
    trace.append({"query": query, "retriever": result.trace})
merged = merge_round_robin(retrieved_lists)
if len(queries) < 2:
    return merged, trace
return self._rerank_pool(merged, trace, original_message)
```

`merge_round_robin` interleaves the per-query lists (first of every list, then
the second of every list) keyed by `(document_id, document_position)`; a repeated
key is skipped (first wins). The merged list then goes through
`retriever.collapse_overlapping_chunks`, which merges units that overlap with
different anchors, so the same text never reaches the prompt twice.

### 5.6 Interaction with re-rankers

Expansion is applied after the ranking decision at all three re-rank points:

1. **Composite child re-rankers** (cross-encoder, MMR, agentic) select their
   final `top_k` and then call `_finalize_retrieval` on that selection.
2. **`ChunkScorer.rerank_chunks`** scores every pool chunk through its own id
   and truncates to `retrieval_top_k`; an expanded unit is scored through the id
   of its first covered chunk.
3. **The pipeline's pool re-ranker** runs after the merge, only with ≥2 queries,
   re-orders the pool against the original message, and emits
   `{"stage": "rerank", "reranker": node}` with `pool=[refs]`.

A re-ranker can shrink the pool and expansion can then widen what survives, so
the final unit count need not equal any `top_k`.

---

## 6. Dense retrieval

### 6.1 `DenseEmbeddingRetriever`

`DenseEmbeddingRetriever(UnitRetriever, ChunkScorer)` in
`retrievers/dense/dense_embedding_retriever.py` declares
`PERSISTENCE_TYPE = DensePersistence`, which is what the setup service and the
factory use to hand it its persistence.

| Param | Type | Notes |
| ----- | ---- | ----- |
| `embedding_model` | `component_field(parent="TextEmbeddingConverter")` | encodes chunks (role `passage`) and queries (role `query`) |
| `vector_database` | `component_field(parent="BaseVectorDatabase")` | holds the chunk vectors and answers the nearest-neighbour search (§6.2) |
| `top_k` | `int_field(gt=0)` | placeholder `5` |
| `enable_retrieve_then_expand`, `expand_window` | inherited | §2.1 |

`NON_PERSISTENT_PARAMS = UnitRetriever.NON_PERSISTENT_PARAMS + (TOP_K_FIELD,)`.
The retrieve-then-expand options are already in the base tuple. The distance metric
is not a parameter of the retriever: it belongs to the vector database (§6.2).

Construction pops and checks the converter (`TypeError("Expected TextEmbeddingConverter instance, got X")`)
and the database (`require_vector_database`, `TypeError("Expected BaseVectorDatabase instance, got X")`),
calls the base, pops `top_k` into `_top_k`, and rewrites both references in
`params`: `embedding_model` becomes `{component, params}` with the sorted converter
parameters, and `vector_database` becomes the database's `get_reference()`. The
sorted form keeps the persistence signature independent of key order.

### 6.2 Two layers

1. **Embedding layer**: a `TextEmbeddingConverter` (`converters/hugging_face/text_embedding/base.py`).
   It owns loading, tokenisation and vector generation, and loads its checkpoint
   lazily on the first `encode`.
2. **Vector layer**: a `BaseVectorDatabase` (`retrievers/vector_database/`). It holds
   one vector per chunk and answers nearest-neighbour queries. Vectors are
   addressed by the chunk id the retriever hands in, which is an ordinal of the
   current chunk set. Ids are never written to disk: a persisted index stores only
   its structure and receives the ids again when it is loaded.

Registered vector databases:

| Class | `PERSISTS_INDEX` | Query-time parameters (`NON_PERSISTENT_PARAMS`) |
| ----- | ---------------- | ----------------------------------------------- |
| `InMemoryVectorDatabase` | `False` | `similarity_metric` |
| `FAISSFlatVectorDatabase` | `True` | none |
| `FAISSHNSWVectorDatabase` | `True` | `ef_search` (build parameters `m`, `ef_construction`) |
| `FAISSIVFVectorDatabase` | `True` | `nprobe` (build parameter `nlist`) |

Each database declares a `METRIC_CAPABILITY`, which its `similarity_metric` field
is typed by, so the form offers only compatible metrics and the constructor
rejects the rest. The three metrics are components with a `SKLEARN_METRIC` and a
FAISS metric kind:

| Metric | `SKLEARN_METRIC` | FAISS metric kind |
| ------ | ---------------- | ----------------- |
| `CosineSimilarity` | `"cosine"` | inner product |
| `EuclideanSimilarity` | `"euclidean"` | L2 |
| `ManhattanSimilarity` | `"manhattan"` | L1 |

`BaseSimilarityMetric.distances(queries, vectors)` returns
`pairwise_distances(queries, vectors, metric=SKLEARN_METRIC)`, a dense
`(len(queries), len(vectors))` matrix. `require_similarity_metric` raises
`TypeError("Expected BaseSimilarityMetric instance, got X")` for anything else.

`score()` of a database returns exact distances to the given candidates, "even on an
approximate index: the candidates are given, so there is nothing to search for".
Ids the database does not hold are omitted.

### 6.3 Building the index

`init_model()` runs `compute_missing_embeddings()`, then `init_vector_index()`.

`compute_missing_embeddings()`, per document in ascending id order:

1. skip when `matrix_dirs.get(doc_id)` is `None` or the document has no chunks
   (a scanned PDF with no text, for example);
2. skip when `{matrix_dir}/embeddings.npy` exists: **file presence is the only
   "already embedded" marker**;
3. encode the chunk texts in ascending position with role `passage`;
4. `os.makedirs(matrix_dir, exist_ok=True)`;
5. write with `atomic_open(matrix_path, "wb")` and `np.save`. The write is atomic
   because "a half-written matrix left behind by a killed indexing job would be
   skipped forever and break every later load".

The matrix folders this instance creates are recorded in `written_matrix_dirs`, so
a failed setup can remove them (§3.6).

`init_vector_index()`:

1. `_collect_index_rows()` walks the documents in ascending id order, skipping
   documents without chunks. For each chunk it records the row `(chunk.id,
   (document id, position))` and fills `_chunk_key_by_id`. A document with chunks but
   no matrix folder or file raises `RAGEmbeddingLoadError`: embedding runs before
   indexing, so a missing matrix would leave its chunks silently unretrievable.
2. With no rows, nothing is built, and the retriever stays unindexed.
3. Otherwise the saved index is loaded when the database persists one (§3.5).
   Without one, `_build_index` loads each matrix and checks that it is two-dimensional,
   has a row per chunk of its document, and has the same dimension as the others
   (`RAGEmbeddingLoadError` otherwise). Only the total row count is compared by the
   database, so a surplus in one document and a shortfall in another would otherwise
   shift every later row onto the wrong chunk. The matrices are stacked in row order,
   passed to `vector_database.build(ids, matrix)`, and the index is saved when the
   database persists one.

`_require_index()` runs before each query. After `close()` it loads the index again,
from the saved index or from the matrices. If no index exists it raises
`RAGRetrieverError("Vector index not initialized.")`.

### 6.4 Query time

```python
self._check_infra()
self._require_index()
k = top_k if top_k is not None else self._top_k
query_embedding = self.embedding_model.encode([query], role=QUERY)[0]
results = []
for chunk_id, _ in self.vector_database.search(query_embedding, k):
    doc_id, chunk_key = self._chunk_key_by_id[chunk_id]
    results.append(self._require_chunks()[doc_id][chunk_key])
results = self._finalize_retrieval(results)
return RetrievalResult(results, self.build_trace_node(results))
```

The trace carries refs only: a leaf retriever adds no `scores`. `score_chunks`
encodes the query and returns `vector_database.score(chunk_ids, query_embedding)`.
Each call re-embeds the query, so `rerank_chunks` pays one extra encode.
`get_chunk_vectors(chunk_ids)` calls `_require_index()` and returns
`vector_database.get_vectors(chunk_ids)`. It does not call `_check_infra()`.

### 6.5 Errors

| Situation | Exception |
| --------- | --------- |
| `retrieve` before `inject_infra` | `AttributeError`: `_persistence` is set only by `inject_infra` (§1.6) |
| no index (empty corpus, or no document produced a matrix) | `RAGRetrieverError("Vector index not initialized.")` |
| a document with chunks has no matrix | `RAGEmbeddingLoadError` |
| a matrix is not two-dimensional, has the wrong row count, or a different dimension | `RAGEmbeddingLoadError` |
| a saved index was built over different chunks | `RAGVectorIndexLoadError` |
| wrong converter, database or metric | `TypeError` (§6.1, §6.2) |

### 6.6 Persistence and lifecycle

The dense retriever has no `save()` or `load()` (§1.5). Its on-disk state is the
per-document `embeddings.npy` files and, when the database persists its index, the
vector index folder. The setup service writes both (§3.6).

`embedding_model_id` is stored with the detail row and keys the matrix folders. The
vectors on disk are not checked against the configured model, so a wrong pairing
surfaces only as a dimension mismatch, if at all.

`close()` closes the converter when it is `Closeable`, closes the vector database,
and marks the index released. The next query then reloads the index, so a retriever
can be closed between queries.

---

## 7. Sparse retrieval

### 7.1 `SparseRetriever`

`SparseRetriever(UnitRetriever)` in `retrievers/sparse/sparse_retriever.py` is the
abstract base for keyword/term-frequency retrievers. It is not a `ChunkScorer`
itself; the concrete classes add `ChunkVectorScorer`. Module constant
`SIMILARITY_FUNCTION_FIELD = "similarity_function"`. The dense retriever has no such
key: its metric belongs to its vector database (§6.2).

| Member | Behaviour |
| ------ | --------- |
| `self._state_loaded` | `False` until a successful `load()`; drives `needs_save()` |
| `_chunks_by_id()` | flattens `self.chunks` to `{chunk.id: Chunk}` |
| `_ordered_chunks()` | `[chunk for doc_id in sorted(chunks) for _, chunk in sorted(chunks[doc_id].items())]` |
| `row_map_for_corpus()` | `{row: chunk.id}` over `_ordered_chunks()` |
| `needs_save()` | `not self._state_loaded` |
| `_row_map_matches_corpus(m)` | `m == self.row_map_for_corpus()` (whole-mapping equality) |

The converter object is **not** pickled: only `converter.vectorizer` (the fitted
scikit-learn object), the matrix or matrices and the row map. On load the
retriever mutates the injected converter in place
(`self._converter.vectorizer = vectorizer; self._converter.fitted = True`).

Each artefact is written with its own `atomic_open`, i.e. **file-level**
atomicity only: a crash between two writes can leave a new vectorizer next to an
old matrix. `pickle.load` is unauthenticated: a `.pkl` in the content-addressed
folder executes arbitrary code on load; a corrupt file instead hits the broad
`except Exception`, is logged, and forces a refit.

### 7.2 TF-IDF

`TFIDFRetriever(SparseRetriever, ChunkVectorScorer)` adds
`NON_PERSISTENT_PARAMS = base + ("similarity_function", "top_k")` with the
comment "The distance metric and `top_k` are applied at query time; only the
vectorizer shapes the fitted matrix."

| Param | Type | Placeholder |
| ----- | ---- | ----------- |
| `vectorizer` | `component_field(parent="TFIDFConverter")` | `{"component": "TFIDFConverter", "params": {"max_features": None}}` |
| `similarity_function` | `component_field(parent="BaseSimilarityMetric")` | `CosineSimilarity` |
| `top_k` | `int_field(ge=1)` | `5` |
| shared expansion | §2.1 | |

Construction pops `self._converter`, `self._similarity_metric`, `self._top_k`;
afterwards `self.params == {}`. The vectorizer is duck-typed (no `isinstance`),
so a wrong object fails later with `AttributeError` inside `fit_matrix`.

`init_model()` = `if not self.load(): self._fit()`, then
`self._chunk_lookup = self._chunks_by_id()`. `_fit()`:

```python
self._state_loaded = False
self.matrix_row_to_chunk_id = self.row_map_for_corpus()
chunk_texts = [chunk.text for chunk in self._ordered_chunks()]
self._tf_idf_matrix = self._converter.fit_matrix(chunk_texts)   # csr
```

`fit_matrix` = `vectorizer.fit_transform(texts).tocsr()` plus `fitted = True`.
The sklearn `TfidfVectorizer` is built with `max_features` (converter default
`1000`; the retriever placeholder overrides it to `None`, i.e. keep every term),
`lowercase=True`, `strip_accents=None`, `analyzer="word"`, optional English or
custom stop words, `ngram_range=(1, 1)`, `min_df=float(0.0)`,
`max_df=float(1.0)` (the `float()` cast is deliberate: an int would be read by
sklearn as a document *count*), `norm="l2"`, `use_idf=True`, `smooth_idf=True`,
`sublinear_tf=False`.

Query time:

```python
self._check_infra()
k = top_k if top_k is not None else self._top_k
query_vector = self._converter.transform_matrix([query])        # 1 × vocab, csr
distances = self._similarity_metric.distances(
    query_vector, self._tf_idf_matrix).flatten()
top_indices = np.argsort(distances)[:k]
results = [self._chunk_lookup[self.matrix_row_to_chunk_id[idx]] for idx in top_indices]
results = self._finalize_retrieval(results)
return RetrievalResult(results, self.build_trace_node(results))
```

With `norm="l2"` rows the default cosine distance is `1 − q·d`. An empty query
becomes an all-zero row, so every chunk is at distance `1.0` and the result is
row order truncated to `k`.

Persisted files: `tfidf_vectorizer.pkl` (fitted `TfidfVectorizer`),
`tf_idf_matrix.pkl` (`csr_matrix`, `(n_chunks, vocab)`),
`matrix_row_to_chunk_id.pkl` (`{row: Chunk.id}`). `save()` raises
`ValueError("Cannot save TFIDFRetriever: persistence.model_dir is None.")` when
there is no folder. `load()` returns `False` (and the caller refits) when the
folder is `None`, unpickling fails (logged `"Error loading TFIDF state: %s"`), or
the row map does not match the corpus (logged `"Persisted TF-IDF state does not
describe the current corpus; refitting from the injected chunks."`).

### 7.3 BM25

`BM25Retriever(SparseRetriever, ChunkVectorScorer)` adds
`NON_PERSISTENT_PARAMS = base + ("similarity_function", "top_k")` with "The
distance metric and `top_k` are applied at query time; the vectorizer and the
BM25 weights shape the fitted matrix."

| Param | Type / range | Placeholder |
| ----- | ------------ | ----------- |
| `vectorizer` | `component_field(parent="BagOfWordsConverter")` | `{"component": "BagOfWordsConverter", "params": {"max_features": None}}` |
| `k1` | `float_field(ge=0.0)` | `1.5` |
| `b` | `float_field(ge=0.0, le=1.0)` | `0.75` |
| `delta` | `float_field(ge=0.0)` | `0.0` |
| `similarity_function` | `component_field(parent="BaseSimilarityMetric")` | `CosineSimilarity` |
| `top_k` | `int_field(ge=1)` | `5` |

`k1`, `b` and `delta` are plain floats in the payload (not component
references), stored as attributes and exposed by `_get_main_parameters()` as
`k1`, `b`, `similarity_function`, `top_k`.

`_fit()`:

```python
self._tf_matrix = self._converter.fit_matrix(chunk_texts)  # CountVectorizer counts
tf = self._tf_matrix.copy()
n_docs = tf.shape[0]
doc_lengths = np.array(tf.sum(axis=1)).flatten()
avgdl = np.mean(doc_lengths)
doc_freq = np.array((tf > 0).sum(axis=0)).flatten()
idf = np.log((n_docs - doc_freq + 0.5) / (doc_freq + 0.5) + 1.0)
idf += self.delta
idf[idf < 0] = 0
# per non-zero term of each row:
length_norm = 1 - self.b + self.b * (doc_lengths[i] / avgdl)
numerator = tf_val * (self.k1 + 1)
denominator = tf_val + self.k1 * length_norm
bm25[i, col] = idf[col] * numerator / denominator
```

In formula form, per chunk `d` and term `t` (`N` chunks, `df(t)` document
frequency, `|d|` raw token count, `avgdl` the mean):

```text
BM25(t, d) = idf'(t) · (tf(t,d)·(k1+1)) / (tf(t,d) + k1·(1 − b + b·|d|/avgdl))
idf'(t)    = max(0, ln(1 + (N − df(t) + 0.5)/(df(t) + 0.5)) + delta)
```

`delta` is added **after** the logarithm (BM25+/BM25L style) and the result is
clipped at zero. The construction is a pure-Python double loop over non-zeros
(the dominant indexing cost for large corpora), and `tf` and `bm25` are both
resident while it runs.

Stored state: `_tf_matrix` (raw counts, csr), `_bm25_matrix` (fitted weights,
csr), `matrix_row_to_chunk_id`, and the fitted `CountVectorizer` inside the
converter. Persisted files: `bm25_vectorizer.pkl`, `bm25_tf_matrix.pkl`,
`bm25_matrix.pkl`, `bm25_row_to_chunk_id.pkl`. Failure modes mirror TF-IDF:
`ValueError("Cannot save BM25Retriever: persistence.model_dir is None.")`,
`"Error loading BM25 state: %s"`, `"Persisted BM25 state does not describe the
current corpus; refitting from the injected chunks."`.

### 7.4 What the similarity function does

The stored matrix is a **vector representation** of the corpus, and ranking is
the generic metric distance between the query vector and each row. That is what
lets BM25 share the same plumbing, metric component and `ChunkScorer` interface
as TF-IDF and dense.

For BM25 the consequence is worth stating plainly: the query is vectorised with
plain `CountVectorizer.transform`, i.e. **raw term counts, not IDF-weighted**.
Scoring is `pairwise_distances(count_vector, bm25_weighted_rows)`; with the
default cosine metric that is `1 − cos(q_counts, bm25_row)`. BM25 weights act as
corpus-side term importances while query term importance is just the count;
nothing computes the classical
`Σ_t idf(t)·tf·(k1+1)/(tf + k1·(1−b+b·|d|/avgdl))` dot product directly. The
docstring is explicit that the goal is "Computes BM25-weighted term-frequency
vectors and retrieves via pairwise distance".

`get_chunk_vectors` returns the **weighted** rows (`.toarray()`), the right space
for MMR diversity on this retriever, at the cost of densifying a full-vocabulary
vector per requested chunk.

### 7.5 When a sparse retriever refits

| Change | Effect |
| ------ | ------ |
| corpus content, chunking configuration, retriever class | new folder ⇒ refit |
| vectorizer parameters, `k1`, `b`, `delta` | part of the signature ⇒ new folder |
| `top_k`, `similarity_function`, expansion options | excluded ⇒ **no refit** |
| folder present but unpicklable, or row map ≠ corpus | logged, refit |
| folder present and row map matches | load; `needs_save()` is `False`, so the folder is not rewritten |

---

## 8. Cross-encoder re-ranking

### 8.1 Contract

`CrossEncoderRetriever(CompositeRetriever, ChunkVectorScorer, ABC)`. A cross-encoder
runs one joint transformer pass per `(query, document)` pair, so it cannot score
the corpus; it is a **re-ranker**: a fast child (BM25, TF-IDF, dense) fetches a
candidate set and the cross-encoder re-scores and re-orders it.

The split is deliberate: the **ranker (child)** decides how many candidates are
fetched, through its own `top_k`; the **reranker (this class)** re-scores them
and returns the top `top_k`. "It has no `retrieval_factor` or any other knob that
expands the candidate set."

`CHILD_PARENT = BaseRetriever`: any retriever may be the child, because the child
only supplies candidates through `retrieve`. `HONORS_TOP_K = True` (§2.4): the
override sets the final size. `NON_PERSISTENT_PARAMS = base + ("top_k",)`:
"Re-ranking selects the final `top_k` at query time; the cross-encoder model has no
persisted state, so only the child is persisted." `_get_main_parameters()` is
`{"top_k": "top_k"}`.

The cross-encoder scores through its own model, so its `score_chunks` (§8.6) does
not go through a child. Persistence is not supported: `save()` raises
`NotImplementedError`, explaining that the model is downloaded on demand. The base
`load()` also raises `NotImplementedError`. `init_model()` calls `self.load()`, and the
concrete subclass overrides `load()` to initialise its model.

### 8.2 `retrieve()`

```python
if not self._children:
    raise RAGRetrieverEmptyChildrenError(f"{type(self).__name__} requires exactly one child retriever.")
child = self._children[0]
effective_k = top_k if top_k is not None else self._top_k
if not isinstance(effective_k, int) or effective_k < 1:
    raise RAGRetrieverError(f"top_k must be an integer >= 1, got {effective_k!r}.")
child_result = self.retrieve_child(child, query, None)
candidates = child_result.chunks
if len(candidates) <= effective_k:
    return self._result(candidates, [child_result.trace])
scores = self._cross_score(query, candidates)
scored = list(zip(candidates, scores, strict=True))
scored.sort(key=lambda x: x[1], reverse=True)
results = [chunk for chunk, _ in scored[:effective_k]]
return self._result(
    results, [child_result.trace], {TRACE_SCORES: self._score_trace(scored)}
)

```

* The child is called **without** a `top_k` override, so its own `top_k` sets the
  candidate size.
* **Short-circuit:** at most `effective_k` candidates ⇒ nothing is re-scored and
  the trace has **no `scores` key**.
* `zip(..., strict=True)` turns a `_cross_score` returning the wrong number of
  scores into a `ValueError` instead of a silent truncation.
* `sort(reverse=True)` is stable, so equal scores keep the child's order.
* `bool` passes `isinstance(x, int)`, so `top_k=True` is accepted as `1`.
* "Exactly one child" is enforced only as *non-empty*; extra children are ignored
  (`_children[0]`). The schema (`max_items=1`) is the real guard.

### 8.3 The 17 models and `score_index`

`CROSS_ENCODER_MODELS` is keyed by Hugging Face id; every entry declares
`max_length: 512`, plus documentation-only `languages` and `description`.

| Group | Models |
| ----- | ------ |
| MS MARCO | `cross-encoder/ms-marco-MiniLM-L-6-v2` (schema default), `…-L-12-v2`, `…-L-4-v2`, `cross-encoder/ms-marco-TinyBERT-L-2-v2`, `cross-encoder/ms-marco-electra-base` |
| MS MARCO multilingual | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` |
| STS | `cross-encoder/stsb-roberta-base`, `…-distilroberta-base`, `…-TinyBERT-L-4`, `…-roberta-large` |
| Quora duplicates | `cross-encoder/quora-distilroberta-base`, `…-roberta-base` |
| NLI | `cross-encoder/nli-distilroberta-base`, `…-nli-roberta-base`, `…-nli-deberta-v3-base`, `…-nli-MiniLM2-L6-H768`, `…-nli-deberta-v3-xsmall` |

The five **NLI** entries are the only ones with `"score_index": 1`: their head
returns three logits per pair (contradiction / entailment / neutral), and index
`1` selects entailment. A model returning multi-column scores without a
configured index is a hard error:

```text
RAGRetrieverError("Model '{name}' returned several score columns but no score_index is configured.")
```

The error is raised inside the prediction `try` of `_cross_score` (§8.4), so the
same wrapper re-raises it with the `Cross-encoder prediction failed:` prefix.

`languages` includes the sentinel `"multi"` in the mmarco entry; neither
`languages` nor `description` is read by code.

### 8.4 Loading and scoring

`SentenceTransformerCrossEncoderRetriever` has
`DISPLAY_NAME = "SentenceTransformer Cross-Encoder"`, `COLOR = "#FF5722"`,
`ICON = "Shuffle"` (the only retriever overriding the base colour/icon), and
`REPRESENTATION` renders `model {model_name}, top-k {top_k}` (§4.3).
`NON_PERSISTENT_PARAMS` adds `model_name`: "The cross-encoder only scores chunks
at query time and persists nothing."

| Param | Type | Placeholder |
| ----- | ---- | ----------- |
| `model_name` | `enum_field(enum=CROSS_ENCODER_MODEL_NAMES)` (17 options) | `"cross-encoder/ms-marco-MiniLM-L-6-v2"` |
| `top_k` | `int_field(gt=0)` | `5` |
| `children` | `list_field(component_field(parent="BaseRetriever"), min_items=1, max_items=1)` | `[]` |
| shared expansion | §2.1 | |

`load()` is idempotent, rejects an unknown model
(`RAGRetrieverError("Unknown cross-encoder model '{name}'. Choose one from CROSS_ENCODER_MODELS.")`),
imports `sentence_transformers` and `torch` lazily, and constructs (a construction
failure is re-raised as `RAGRetrieverError("Failed to load cross-encoder model '{name}': {exc}")`):

```python
CrossEncoder(self.model_name, max_length=512, activation_fn=nn.Identity())
```

`activation_fn=nn.Identity()` forces **raw logits**; `SentenceTransformer`'s
`CrossEncoder` would otherwise apply the checkpoint's default activation (sigmoid
for MS MARCO), which compresses scores and destroys ordering resolution.
`max_length` is 512 for all registered models. There is **no device parameter, no
batch-size parameter and no offline/cache path**: the constructor resolves or
downloads from the Hugging Face Hub on first load, and `inject_infra` calls
`load()` eagerly, so setting up a composite that contains a cross-encoder
downloads the checkpoint immediately.

`_cross_score(query, chunks)` builds `(query, chunk.text)` pairs, runs one
`predict(pairs, show_progress_bar=False)`, converts to `np.asarray`, and, when
the result is 2-D, selects `scores[:, score_index]`. Any exception inside that
block is re-raised as `RAGRetrieverError(f"Cross-encoder prediction failed: {exc}")`.
Calling it before `load()` raises `RAGRetrieverError` ("Cross-encoder model not loaded.").

### 8.5 Scores in the trace

`_score_trace(scored)` returns
`[{"ref": "<doc>_<pos>", "score": <raw logit>}, …]`, one entry per scored
candidate, in score order (best first). Every candidate keeps an entry, not only
the winners, so the trace can show the discarded candidates. Each entry's `ref` is
`chunk_ref` of the candidate chunk the child supplied. Retrieval never returns
scores to the caller: the trace is the only score surface.

### 8.6 `score_chunks`

```python
store = self._require_chunks()
if not store:
    raise RAGRetrieverError(
        "Cross-encoder corpus holds no chunks. Call inject_infra() with "
        "the chunk store before score_chunks()."
    )
chunk_map = {chunk.id: chunk for doc in store.values() for chunk in doc.values()}
valid = [(cid, chunk_map[cid]) for cid in chunk_ids if cid in chunk_map]
if not valid:
    return []
scores = self._cross_score(query, [chunk for _, chunk in valid])

distances = [1.0 - float(expit(score)) for score in scores]   # scipy.special.expit
scored = list(zip([cid for cid, _ in valid], distances, strict=True))
scored.sort(key=lambda x: x[1])
return scored
```

`distance = 1 − sigmoid(logit) ∈ (0, 1)`, lower is more relevant, so a
cross-encoder is comparable with the other scorers' distances when used as a pool
re-ranker. Unknown ids are dropped; all-unknown returns `[]`.

`get_chunk_vectors` lends the child's vectors, so a cross-encoder can sit under an
`MMRRerankerRetriever` when its child is a `ChunkVectorScorer` (§9). It raises
`RAGRetrieverEmptyChildrenError` without a child. When the child is not a
`ChunkVectorScorer`, it raises
`RAGRetrieverError(f"Child retriever {ChildCls} returns no chunk vectors.")`. An MMR
parent catches that error and degrades to plain top-k (see §9). It does not require
the chunk store.

### 8.7 No release hook

`CrossEncoderRetriever` does not override `close()`. `CompositeRetriever.close()`
closes every **child** (isolating failures with a warning) and then calls the
base no-op, so the cross-encoder checkpoint itself is **never released by the
retriever lifecycle** and stays resident for the lifetime of the object. Given
the per-stage release model in
[`16-jobs-and-model-lifecycle.md`](./16-jobs-and-model-lifecycle.md), this is the
one retriever whose model is not freed at the end of the retrieval stage; the fix
would be a `close()` that drops `self._ce_model`.

---

## 9. `ChunkScorer`

`ChunkScorer(BaseRetriever, ABC)` (`retrievers/capabilities.py`) is a
`BaseRetriever` subtype. A retriever that can score a pool of chunks it did not
necessarily retrieve derives from it, in addition to its family base. The class
hierarchy is the only way a scorer is recognized: a schema field declared with
`component_field(parent="ChunkScorer")` offers every class whose MRO holds
`ChunkScorer`, and the configuration is checked against the same MRO when it is
validated.

The scorers in the code are `TFIDFRetriever`, `BM25Retriever`,
`DenseEmbeddingRetriever`, `CrossEncoderRetriever` (and its concrete subclass),
`MMRRerankerRetriever`, `SequentialRetriever` and `AgenticRerankerRetriever`. The
other composites are not scorers: `ParallelRetriever`, `AgenticSingleRetriever`
and `AgenticEnsembleRetriever`.

`ChunkVectorScorer(ChunkScorer, ABC)` (same file) narrows the scorer capability to
one that also returns a vector for each chunk it holds. The MMR reranker compares
candidates through these vectors, so its child must be a `ChunkVectorScorer`. The
vector scorers are `TFIDFRetriever`, `BM25Retriever`, `DenseEmbeddingRetriever`
and `CrossEncoderRetriever`, which lends its child's vectors (§8.6). `SequentialRetriever`,
`MMRRerankerRetriever` and `AgenticRerankerRetriever` are scorers but not vector
scorers.

```python
class ChunkScorer(BaseRetriever, ABC):
    @abstractmethod
    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]: ...

    @property
    @abstractmethod
    def retrieval_top_k(self) -> int: ...          # redeclared abstract

    def rerank_chunks(self, chunks: List[Chunk], query: str) -> List[Chunk]: ...

class ChunkVectorScorer(ChunkScorer, ABC):
    @abstractmethod
    def get_chunk_vectors(self, chunk_ids: List[int]) -> np.ndarray: ...
```

**The contract.** `score_chunks` gives **every candidate it holds** a distance from
the query, lower meaning more relevant, and the distances are comparable across the
candidates it scores. It returns `(chunk_id, distance)` pairs sorted ascending.
Candidates the scorer does not hold are omitted. The counter-example from the class
docstring: a retriever that fuses several children by averaging their scores is not
a scorer, because each child may score a different subset of the candidates, so the
averages are not comparable and a chunk no child scored has no score at all. That is
why `ParallelRetriever` and the agentic ensemble are not scorers.

**Composite scorers** implement `score_chunks` through the component they name in
their own code:

* `SequentialRetriever`: its last child, which produces the final ranking.
* `MMRRerankerRetriever`: its single child, which must be a `ChunkVectorScorer`
  (`CHILD_PARENT`, checked when the tree is validated).
* `AgenticRerankerRetriever`: its single child.
* `CrossEncoderRetriever`: its own model. It resolves the ids through the injected
  chunk store and converts each logit to the distance `1 - sigmoid(logit)`.

**`rerank_chunks(chunks, query)`** orders an already retrieved pool by this scorer's
distance:

1. An empty pool returns `[]` without calling `score_chunks`.
2. The distinct, non-`None` chunk ids are scored in one `score_chunks` call.
   Expanded chunks are scored through the id of their first covered chunk.
3. Each chunk takes the distance of its id. A chunk with no id, or whose id the
   scorer does not return, is unscorable.
4. Any unscorable chunk raises `RAGRetrieverRerankError(f"{cls} could not score {n} of the {m} pooled chunks; its index does not hold them.")`.
5. The chunks are sorted by `(distance, pool order)`, so ties keep the pool's order,
   and the first `retrieval_top_k` are returned.

The all-or-nothing rule is the important contract: a partially scored pool would
silently rank the unscored chunks last, so it fails loudly instead.

Adding a scorer means subclassing `ChunkScorer` next to its family base,
implementing `score_chunks` and `retrieval_top_k`, and declaring `ChunkScorer` as the
`parent` of every schema field that needs a scorer. A scorer that must also return
vectors subclasses `ChunkVectorScorer` instead, implements `get_chunk_vectors`, and
is declared with `component_field(parent="ChunkVectorScorer")` where vectors are
needed (the MMR child).

---

## 10. Parameter tables for the unit retrievers

"Placeholder" is the value the generated form seeds; a field without a
class-level default is **required** in a payload. The two shared expansion fields
(`enable_retrieve_then_expand` = `False`, `expand_window` = `3`, `1…32`) appear on
every row set and are omitted from the per-retriever tables.

| Retriever | Param | Type | Default / placeholder | Notes |
| --------- | ----- | ---- | --------------------- | ----- |
| Dense | `embedding_model` | component (`TextEmbeddingConverter`) | `ParaphraseMultilingualMiniLML12V2Embedding` | required; shapes identity |
| Dense | `vector_database` | component (`BaseVectorDatabase`) | `InMemoryVectorDatabase`, metric `CosineSimilarity` | required; the index the vectors are searched in (§6.2) |
| Dense | `top_k` | int | `5` | `gt=0`; override unvalidated |
| TF-IDF | `vectorizer` | component (`TFIDFConverter`) | `{"params": {"max_features": None}}` | fitted; shapes identity |
| TF-IDF | `similarity_function` | component (`BaseSimilarityMetric`) | `CosineSimilarity` | query-time |
| TF-IDF | `top_k` | int | `5` | `ge=1` |
| BM25 | `vectorizer` | component (`BagOfWordsConverter`) | `{"params": {"max_features": None}}` | fitted; shapes identity |
| BM25 | `k1` | float | `1.5` | `≥ 0.0`; shapes identity |
| BM25 | `b` | float | `0.75` | `0.0…1.0`; shapes identity |
| BM25 | `delta` | float | `0.0` | `≥ 0.0`; shapes identity |
| BM25 | `similarity_function` | component (`BaseSimilarityMetric`) | `CosineSimilarity` | query-time |
| BM25 | `top_k` | int | `5` | `ge=1` |
| Cross-encoder | `model_name` | enum (17 ids) | `cross-encoder/ms-marco-MiniLM-L-6-v2` | required; non-persistent |
| Cross-encoder | `top_k` | int | `5` | `gt=0`; final size after re-ranking |
| Cross-encoder | `children` | list of `BaseRetriever` refs | `[]` | `min_items=1`, `max_items=1`; the child's `top_k` sets the candidate count |

What shapes the fitted state versus what is query-time only:

| Retriever | Persisted (identity) | Query-time only |
| --------- | -------------------- | --------------- |
| Dense | `embedding_model` (class + its own signature), `vector_database` (class + its signature without query-time parameters) | `top_k`, expansion |
| TF-IDF | `vectorizer` (class + parameters) | `similarity_function`, `top_k`, expansion |
| BM25 | `vectorizer`, `k1`, `b`, `delta` | `similarity_function`, `top_k`, expansion |
| Cross-encoder | nothing (only the child is persisted) | `model_name`, `top_k`, expansion |

---

## 11. `RetrieverFactory` and where setup happens

`retrievers/retriever_factory.py` builds retriever instances from the component
registry. It does no I/O: the chunk store, the persistence and the nested-component
resolver are supplied to it.

```python
RetrieverFactory(registry, RAG_path, chunks, documents=None, persistence_resolver=None)
    .create(component_name, params, persistence=None) -> RetrieverFactoryResult
```

`RetrieverFactoryResult` is a frozen dataclass with one field, `model: BaseRetriever`.

`create()`:

1. `params = normalize_payload(params)` unwraps the frontend `{"properties": …}`
   envelope into canonical `{component, params}` references.
2. `trace_params = copy.deepcopy(params)` is taken before construction consumes the
   nested references and the composite's `children`.
3. `_class_of(component_name)` resolves the class through `resolve_component_class`,
   which raises `RAGComponentNotFoundError` for an unknown name.
4. `model_class.build_with(self, params, persistence)` dispatches on the family: a
   unit calls `create_unit`, and a composite calls `create_composite`.
5. `result.model.set_trace_params(trace_params)` stores the snapshot that schema
   summaries and representations read (§1.7).

`create_unit(model_class, params, persistence)`:

1. `unit_persistence_type` returns the class's `PERSISTENCE_TYPE`. A class without
   one raises `RAGRetrieverError`.
2. `persistence` must be an instance of that type. Otherwise the call raises
   `RAGRetrieverMissingParameterError`.
3. `validate_rag_component_class` validates the configuration against the class's
   own `SCHEMA`. A class without one raises `ComponentSchemaError`, which the factory
   maps to `RAGReferenceValidationError`.
4. `_build_own_fields` replaces the references with live instances, the class is
   constructed, and `inject_infra(RAG_path, chunks, persistence, documents)` runs.

`create_composite(model_class, params, persistence)`:

1. `validate_composite` checks the schema and then `validate_children`, which
   enforces the child-class rules (§2.4 and [`11`](./11-composite-and-agentic-retrievers.md)).
   It returns the validated object, which is used once.
2. `_create_child` builds each child from `composite_child_configs(params)`. A child
   that is not a component reference raises `RAGRetrieverMissingParameterError`.
3. `assemble_composite(model_class, validated, children, llm_resolver=None, persistence=None)`
   builds the nested `llm_model` and `prompt` references with `build_component_fields`,
   constructs `model_class(**own_params, children=children)`, and injects the
   infrastructure. Its errors are mapped as follows: an unregistered component
   becomes `RAGComponentNotFoundError`, a family mismatch becomes
   `RAGRetrieverEvaluationError`, and any other field error becomes
   `RAGReferenceValidationError`.

`RetrieverSetupService` drives setup through the same family dispatch. `setup()`
normalises the payload, resolves the class and calls `model_class.setup_with(self, params)`,
which reaches `setup_unit` or `setup_composite`.

| Method | What happens |
| ------ | ------------ |
| `setup_unit(model_class, params)` | Computes `identity_params = persistence_signature(...)`. `model_class.load_cached(...)` returns a cached instance or `None`. Otherwise, inside a savepoint, it runs `build_persistence`, then `build_model` (the factory's `create`, which does no I/O), then `initialize_model` (`init_model()`). A failure runs `_discard_after_failure`. `persist_model` then writes the rows through `_save_unit`. |
| `setup_composite(model_class, params)` | Requires at least one child (`RAGRetrieverEmptyChildrenError`). Validates once with `validate_composite`, sets up each child through `_setup_child`, and assembles the composite with `assemble_composite` and the database-backed `_resolve_retrieval_llm`. It stores the bridge row through `_composite_bridge` and calls `set_id`. Composites are never cached as objects. |
| `restore_unit(model_class, record, persistence, model_params)` | Rebuilds a cached unit from its database row; `load_cached` uses it. |

When setup runs, and what invalidates an index, is documented in
[`09-session-lifecycle-and-indexing.md`](./09-session-lifecycle-and-indexing.md);
chunking and embedding storage in
[`13-chunking-and-embeddings.md`](./13-chunking-and-embeddings.md); job and model
lifecycle in
[`16-jobs-and-model-lifecycle.md`](./16-jobs-and-model-lifecycle.md).

---

## 12. Reference

### 12.1 Design decisions

| Decision | Why |
| -------- | --- |
| One `retrieve()` returning a `RetrievalResult` | composites nest their children's results without adapters, and the trace travels with the chunks it describes |
| Trace refs keyed `"<doc>_<pos>"` | the pipeline and the frontend join trace to text without duplicating payloads |
| Expansion as a final post-process | widening must not disturb ranking, and it stays out of the identity |
| Query-time knobs in `NON_PERSISTENT_PARAMS` | tuning one must not force a re-index |
| Sorted mappings in the signature | the DB compares the signature as JSON text |
| Content-addressed folders | two sessions over one corpus share one fitted state |
| Rows stored, not objects | a shared artifact is rebound to the current session's chunks; text stays in the chunk set |
| Row order `(doc asc, pos asc)` | deterministic across sessions; anything else mis-associates vectors and chunks |
| `ChunkScorer` as a subtype, not name lists | `component_field(parent="ChunkScorer")` resolves by MRO |
| Scorers must be comparable | averaging children over disjoint candidate subsets is not a ranking |
| All-or-nothing rerank | a partial pool would silently rank unscored chunks last |
| Child `top_k` owns the candidate set | the cross-encoder costs one forward pass per candidate |
| `activation_fn=nn.Identity()` | raw logits preserve ordering; the default sigmoid compresses it |
| NLI `score_index=1` | three-logit heads must collapse to entailment |
| `top_k` declared per class | composites derive it, so a single base field would be wrong |
| `HONORS_TOP_K` declared in the class body, with no default | a size override is either applied or refused, and no class guesses which |
| Schema validators are the only gate | the constructor assumes validated input, so invalid values never reach it |

### 12.2 Sharp edges

1. `UnitRetriever._check_infra` raises `RAGRetrieverError`, but `_persistence` is not
   initialised in `__init__`, so `retrieve()` before `inject_infra()` raises
   `AttributeError` first.
2. `UnitRetriever.inject_infra` rejects a persistence of the wrong type with
   `TypeError`; the chunk store is checked by `_validate_chunks_dict`, which raises
   `ValueError`.
3. Unit retrievers do not validate a `top_k` override: only the schema validates the
   configured value. The cross-encoder checks its override (`top_k must be an
   integer >= 1`).
4. A dense retriever's `DensePersistence.embedding_model_id` is not checked against
   the vectors on disk: a wrong model/vector pairing surfaces only as a dimension
   mismatch, if at all.
5. Sparse refit is decided by `{row: chunk.id}` equality, which cannot detect a
   same-length corpus whose text changed within a chunk while ids still line up;
   the folder hash normally catches that first.
6. Sparse artifacts give file-level atomicity only; `.pkl` files are
   unauthenticated, so loading a tampered folder executes arbitrary code.
7. The cross-encoder model is not released: neither `CrossEncoderRetriever` nor its
   concrete subclass overrides `close()` for it.
8. A broken `get_schema_summary()` fails `retrieve()` even when retrieval succeeded,
   because the trace is built inside `retrieve()`.
9. `persistence_signature` does not canonicalise tuples, sets or enums; an enum
   parameter's `repr` participates in the JSON text.
10. A `None` parameter and a missing one render the same missing-value text (§4.3).
11. `strip_expansion_options` (`retrieval_expansion.py`) has no production caller; the
    tests use it, and production identity stripping is done by `persistence_signature`.

### 12.3 Where to change what

| Goal | File |
| ---- | ---- |
| Add a shared retriever parameter | `retrieval_expansion.py` (or a new schema mixin) + `NON_PERSISTENT_PARAMS` if query-time |
| Change expansion defaults or limits | `retrieval_expansion.py` (`DEFAULT_EXPAND_WINDOW`, `MAX_EXPAND_WINDOW`) |
| Change window or merge semantics | `base_retriever.py` (`_window_bounds`, `_merge_by_range`, `_build_expanded_chunk`) |
| Add a trace key | the concrete `retrieve()`, through the `extension` argument of `build_trace_node`; the key's TypedDict in `retrieval_result.py`; then the frontend in `19` |
| Change trace node building or representation rendering | `base_retriever.py` (`build_trace_node`, `render_representation`), `retrieval_result.py` (TypedDicts), `trace_utils.py` (`chunk_ref`) |
| Change identity rules | `persistence_signature.py` plus each class's `NON_PERSISTENT_PARAMS` |
| Change folder names or hash inputs | the family's `build_persistence` (`sparse/sparse_retriever.py`, `dense/dense_embedding_retriever.py`), `services/RAG/storage_layout.py`, `models/RAG/utils.py` (`identity_token`), `services/RAG/utils.py` (`build_corpus_content_hash`) |
| Change DB natural keys | `dependencies/database/models.py` (constraints) and `services/RAG/retriever_db_service.py` (lookups) |
| Add a similarity metric | subclass `BaseSimilarityMetric` with `SKLEARN_METRIC` (and the FAISS metric kind if a FAISS database should accept it, `similarity/compatibility.py`), add its schema, and register it |
| Add a vector database | subclass `BaseVectorDatabase` with `METRIC_CAPABILITY`, `PERSISTS_INDEX` and `NON_PERSISTENT_PARAMS`, and register it |
| Add an embedding model | a `TextEmbeddingConverter` subclass, registered with the text-embedding converters (`TEXT_EMBEDDING_CONVERTERS`) |
| Add a dense or sparse technique | subclass `UnitRetriever`/`SparseRetriever`, implement `retrieve`, `init_model` and `HONORS_TOP_K`, add `ChunkScorer` if it can score a pool (and `ChunkVectorScorer` if it also returns vectors), extend `NON_PERSISTENT_PARAMS`, and register it |
| Add a cross-encoder checkpoint | `CROSS_ENCODER_MODELS` (+ `score_index` for multi-logit heads) |
| Change `ChunkScorer` semantics | `capabilities.py`: every scorer inherits the change |

### 12.4 Error-message index

```text
"{cls}: infrastructure not injected. Call inject_infra() before retrieve()."   RAGRetrieverError
"Expected SparsePersistence or DensePersistence, got {type}"                   TypeError
"Chunks must be a dictionary."                                                 ValueError
"Document ID {id} must be an integer."                                         ValueError
"Chunks for document ID {id} must be a dictionary."                            ValueError
"Chunk ID {id} in document ID {doc} must be an integer."                       ValueError
"Chunk {id} in document ID {doc} must be an instance of Chunk."                ValueError
"Chunk {id} document_id {a} != doc ID {b}."                                    ValueError
"ID is already set to {id}, cannot reassign to {new}."                         RAGWorkflowError
"Trace node keys {keys} are canonical and cannot be overridden by an extension." ValueError
"Expected a {component, params} reference, got {value}."                       ValueError
"Component '{name}' not found in registry"                                     RAGComponentNotFoundError
"A DensePersistence is required for {cls} but none was provided."              RAGRetrieverMissingParameterError
"A SparsePersistence is required for {cls} but none was provided."             RAGRetrieverMissingParameterError
"{cls} does not apply a top_k override; it sizes its own output (got top_k={k})." RAGRetrieverError
"{cls} cannot honor a top_k override, so {parent} cannot forward a size request to it." RAGRetrieverError
"{cls} defines retrieve but does not declare the attribute HONORS_TOP_K in its own body" TypeError
"Vector index not initialized."                                                RAGRetrieverError
"Expected TextEmbeddingConverter instance, got {type}"                         TypeError
"Expected BaseVectorDatabase instance, got {type}"                             TypeError
"Expected BaseSimilarityMetric instance, got {type}"                           TypeError
"{cls} requires exactly one child retriever."                                  RAGRetrieverEmptyChildrenError
"top_k must be an integer >= 1, got {k}."                                      RAGRetrieverError
"{cls} could not score {n} of the {m} pooled chunks; its index does not hold them." RAGRetrieverRerankError
```

The two expansion fields have no custom message: a wrong type or an out-of-range
`expand_window` is reported by pydantic's validation error.

### 12.5 Tests that pin this layer

| Suite | Covers |
| ----- | ------ |
| `tests/back/RAG/test_retriever_expansion.py` | windows, merging, cardinality |
| `tests/back/RAG/test_retriever_identity.py` | `persistence_signature` stability |
| `tests/back/RAG/test_retriever_trace.py` | node keys, refs, left-outer join |
| `tests/back/RAG/test_retriever_schema_summary.py` | summary recursion and depth bound |
| `tests/back/RAG/test_retriever_representation.py` | templates and fallbacks |
| `tests/back/RAG/test_retriever_top_k_and_child_parent.py` | `HONORS_TOP_K` and the composite child-parent rule |
| `tests/back/RAG/test_dense_retriever_id_space.py` | `Chunk.id` vs document position |
| `tests/back/RAG/test_sparse_retriever_state.py` | row map, save/load, refit |
| `tests/back/RAG/test_similarity_metrics.py` | cosine / euclidean / manhattan |
| `tests/back/RAG/test_cross_encoder_retriever.py` | short-circuit, ordering, trace scores |
| `tests/back/RAG/test_retrieval_pool.py` | pool identity and `ChunkScorer` semantics |
| `tests/back/RAG/test_retriever_scorer_contracts.py` | `ChunkScorer` / `ChunkVectorScorer` membership, and the composite child-parent rules that depend on them |

Running a single suite, and what each one asserts, is documented in
[`18-testing-and-debugging.md`](./18-testing-and-debugging.md).
