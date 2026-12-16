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
| `retrievers/capabilities.py` | `ChunkScorer`, `ScoringChild` |
| `retrievers/retrieval_expansion.py` | shared schema, window/merge helpers, constants |
| `retrievers/retrieval_contracts.py` | payload field names, `unpack_retrieval_result` |
| `retrievers/trace_utils.py` | `chunk_ref`, `retriever_trace`, template rendering |
| `retrievers/persistence.py` | `SparsePersistence`, `DensePersistence` |
| `retrievers/persistence_signature.py` | the query-time-free identity of a configuration |
| `retrievers/ref_utils.py` | `{component, params}` predicate and key names |
| `retrievers/retriever_factory.py` | `RetrieverFactory` (Phase 1, no I/O) |
| `retrievers/similarity/` | `BaseSimilarityMetric` + cosine / euclidean / manhattan |
| `retrievers/dense/`, `sparse/`, `cross_encoder/` | the unit retrievers of §6–§8 |
| `retrievers/enums.py` | `MergeStrategy` (parallel retriever only) |

Load-bearing invariants of the layer:

1. `retrieve()` returns **exactly** a `(List[Chunk], Dict[str, Any])` tuple.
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
    class ChunkScorer {
        <<capability>>
    }
    BaseRetriever <|-- UnitRetriever
    BaseRetriever <|-- CompositeRetriever
    UnitRetriever <|-- SparseRetriever
    SparseRetriever <|-- TFIDFRetriever
    SparseRetriever <|-- BM25Retriever
    UnitRetriever <|-- DenseEmbeddingRetriever
    CompositeRetriever <|-- CrossEncoderRetriever
    CrossEncoderRetriever <|-- SentenceTransformerCrossEncoder
    ChunkScorer <|.. TFIDFRetriever
    ChunkScorer <|.. BM25Retriever
    ChunkScorer <|.. DenseEmbeddingRetriever
    ChunkScorer <|.. CrossEncoderRetriever
```

`UnitRetriever` is the leaf: "A unit retriever cannot contain children; it is
the leaf node in the Composite design pattern. Concrete subclasses must be
either sparse or dense retrievers." `CompositeRetriever` holds `children` and is
documented in [`11`](./11-composite-and-agentic-retrievers.md). Every concrete
retriever also inherits `ChunkScorer` when it can score a pool it did not
retrieve (§9); that is a capability mixin, not a component base type.

Component metadata: `TYPE = "Retriever"`, `COLOR = "#9C27B0"`,
`ICON = "Search"`, and multilingual `DISPLAY_NAME`, `DESCRIPTION`,
`CATEGORY` ("Other retrievers"). `get_metadata()` is a classmethod the registry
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
__init__(**kwargs) → SCHEMA.model_validate → fill_objects → model_class(**resolved)
  → inject_infra(...) → init_model() → retrieve(query) → close()
```

`BaseRetriever.__init__` sets `_db_id = None`, `_trace_params = {}`,
`documents = {}`, then pops `enable_retrieve_then_expand` (default `False`,
rejecting a non-`bool`) and `expand_window` (default `3`, rejecting a bool, a
non-int, or a value outside `[1, 32]`), stores both as attributes so they never
reach `self.params`, and finally sets `self.params = kwargs`, the
technique-specific parameters only.

`init_model()` is "called by the factory **after** `inject_infra()`. Subclasses
restore saved state (`load()`) or compute initial state (`_fit()`,
`_init_embedding()`). Default is a no-op." `close()` is the lifecycle hook
"called by the pipeline when the retrieval stage ends. The default implementation
does nothing; subclasses holding a model override it and must keep the call
idempotent."

### 1.3 `retrieve`

```python
@abstractmethod
def retrieve(self, query, **kwargs) -> Tuple[List[Chunk], Dict[str, Any]]:
```

Every unit retriever narrows this to
`retrieve(self, query: str, top_k: int | None = None)`, where `top_k=None` means
"use the configured value". The docstring is the normative trace contract:

> `trace` is a JSON-serializable trace node describing this retriever's run:
> `{"name": <component class name>, "chunks": [<chunk refs>], "children":
> [<child trace nodes>], ...}` where the chunk refs use the
> `"<document_id>_<position>"` format (the join key with the pipeline's `Dict`
> output row). Composites nest their children's nodes under `children`; unit
> retrievers omit `children`.

`chunks` is ordered by ascending distance. Unit retrievers return the **live
corpus `Chunk` objects** unless retrieve-then-expand replaced them with windows.

`unpack_retrieval_result(result)` is the only sanctioned way to split the tuple:

```python
if (not isinstance(result, tuple) or len(result) != 2
        or not isinstance(result[0], list) or not isinstance(result[1], dict)):
    raise RAGRetrieverError(
        f"retrieve() must return a (List[Chunk], Dict) tuple, got {shape}.")
```

`shape` is `f"a {len(result)}-tuple"` for a tuple of the wrong arity, otherwise
`type(result).__name__`. The guard exists because "a bare list of exactly two
chunks would unpack silently into `(chunks, trace)` and corrupt the trace". It
checks container types, not element types.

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
| `get_children()` | `NotImplementedError` | `[]` | `list(self._children)` |
| `save(filename="")` | empty body | inherited; sparse overrides `save(self)` | n/a |
| `load(filename="")` | empty body | inherited; sparse overrides `load(self) -> bool` | n/a |

Two consequences: a unit never gets a `children` key in its schema summary
(because `get_children()` returns `[]` rather than raising), and the sparse
overrides `save()`/`load()` take no `filename` while `load()` returns `bool`, a
deliberate deviation (`init_model` uses `if not self.load(): self._fit()`) that
is nevertheless an LSP break for callers holding a `BaseRetriever`.

`get_id()`/`set_id(id)` manage the database id; `set_id` is one-shot and raises
`RAGWorkflowError(f"ID is already set to {self._db_id}, cannot reassign to {id}.")`
on a second call.

### 1.6 `score_chunks`, `retrieval_top_k`, `_check_infra`

```python
@abstractmethod
def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
    """(chunk_id, distance) tuples, sorted ascending; lower is more relevant."""

@property
def retrieval_top_k(self) -> int:
    """Maximum number of chunks this retriever returns."""
```

`score_chunks` is abstract even for composites that are not `ChunkScorer`s, so
every concrete retriever must supply it. `retrieval_top_k` is not abstract; its
body raises `NotImplementedError`. Unit values: `self._top_k`. Composite values:
sum of children (parallel), last child (sequential), own cap (MMR, agentic).

`UnitRetriever._check_infra()` guards the top of `retrieve`/`score_chunks`:

```python
if self._persistence is None:
    raise RuntimeError(
        f"{self.__class__.__name__}: infrastructure not injected. "
        "Call inject_infra() before retrieve().")
```

Sharp edge: `BaseRetriever` never initialises `_persistence`, so calling
`retrieve()` before `inject_infra()` raises `AttributeError`, not this error.

### 1.7 Schema summary

`get_schema_summary()` returns a recursive, JSON-serializable description used by
every trace node and by the agentic evaluator's
`RetrieverCatalog = Dict[int, SchemaSummary]` (1-based index → summary):

```python
{"class": type(self).__name__,
 "params": {label: json_safe(value), ...},   # unresolved and None omitted
 "children": [<SchemaSummary>, ...]}          # only when children exist
```

Each `(label, dotted_path)` comes from the class's `_get_main_parameters()`
(base returns `{}`) and is exposed to the frontend as
`schema_summary_parameters`. A path resolves its first segment from
`_trace_params`, then `params`, then `getattr(self, segment)`, then
`getattr(self, "_" + segment)`: the underscore fallback is what makes `top_k`
resolvable, since the public `top_k` is popped during construction. Nested
segments walk `{component, params}` references and dicts. A value that ends on a
reference becomes `value["component"]` (the class name), matching the
representation contract, and is passed through `_json_safe` (enums → `.value`,
tuples → lists). Recursion is bounded by `_MAX_SCHEMA_SUMMARY_DEPTH = 32`; at
that depth a node reports no `children`. Composite children are reached through
`get_children()`; `NotImplementedError` is treated as "no children".
`get_schema_summary_parameters()` returns a **copy** of the mapping.

---

## 2. Parameters every retriever shares

### 2.1 Retrieve-then-expand

The only schema genuinely shared by every retriever is
`RetrievalExpansionSchema` (`retrievers/retrieval_expansion.py`):

| Field | Type | Placeholder | Class default |
| ----- | ---- | ----------- | ------------- |
| `enable_retrieve_then_expand` | `bool_field()` | `False` | `False` |
| `expand_window` | `int_field(ge=1, le=32)` | `3` | `3` |

Aliases: "Retrieve then expand" / "Expansion window" (en/es/pt/de/zh). The
`expand_window` description states the semantics outright: "Total number of
chunks in the expanded window, the retrieved one included. Odd values are centred
exactly on the retrieved chunk; even values keep the extra chunk after it.
Windows never leave the document, and overlapping windows merge into one
concatenated chunk."

Both fields carry class-level defaults, which is what makes them optional in a
payload; `placeholder=` only seeds the generated form. A `mode="before"`
validator per field rejects non-boolean and non-integer input *instead of
coercing*:

```text
ValueError("'enable_retrieve_then_expand' must be a boolean, got {type} {value!r}.")
ValueError("'expand_window' must be an integer, got {type} {value!r}.")
ValueError("'expand_window' must be between 1 and 32, got {value}.")
```

The rationale: pydantic would accept `"false"`, `0` or `None` for the flag and
turn `True` into `1`, truncate `3.0` or parse `"3"`, "so the schema has to
reject them too or a stored configuration would validate and then fail at
construction". The constructor repeats the checks with its own messages:

```text
RAGRetrieverError("'enable_retrieve_then_expand' must be a boolean, got {type} {value!r}.")
RAGRetrieverError("'expand_window' must be an integer in [1, 32], got {value!r}.")
```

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
retrievers (see §12.2).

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
| `DenseEmbeddingRetriever` | `similarity_metric`, `top_k` |
| `TFIDFRetriever`, `BM25Retriever` | `similarity_function`, `top_k` |
| `CrossEncoderRetriever` | `top_k` |
| `SentenceTransformerCrossEncoderRetriever` | `model_name` |
| `ParallelRetriever` | `merge_strategy` |
| `MMRRerankerRetriever` | `mmr_lambda`, `top_k` |
| `AgenticRetriever` | `max_iters`, `max_chunks`, `prompt`, `llm_model` |
| `AgenticRerankerRetriever` | `k1`, `top_k`, `prompt`, `llm_model` |

Two comments state the reason verbatim: dense: "The distance metric and `top_k`
are applied to the stored embeddings at query time; only the embedding model
shapes what is persisted." BM25: "The distance metric and `top_k` are applied at
query time; the vectorizer and the BM25 weights shape the fitted matrix."
Persisting a query-time knob would make "tuning a query-time knob force a
re-index".

---

## 3. Identity and persistence

### 3.1 The signature algorithm

`persistence_signature(model_class, params, registry)` returns the configuration
minus the class's `NON_PERSISTENT_PARAMS`, resolved recursively:

1. `ignored = tuple(getattr(model_class, "NON_PERSISTENT_PARAMS"))` when the
   class declares it (`NON_PERSISTENT_ATTRIBUTE = "NON_PERSISTENT_PARAMS"`),
   else `()`: "a class without a declaration (converters, similarity functions,
   language models) keeps all of its parameters, because nothing is known to be
   query-time only".
2. For each `key` in `sorted(mapping)`, skip `key in ignored` **at that level
   only** and store `value_signature(mapping[key])`.
3. `value_signature` dispatch, in order:
   * `is_component_ref(value)` → replace `params` with
     `persistence_signature(nested_class, params, registry)` using the **nested
     class's own declaration**; other keys of the reference are kept and sorted;
   * `dict` → recurse with no exclusions, keys sorted;
   * `list` → new list, **order preserved**;
   * anything else → unchanged.
4. `_resolve_class` raises
   `RAGComponentNotFoundError(f"Component '{component}' not found in registry")`
   for an unknown name; a reference whose `params` is not a dict raises
   `ValueError(f"The parameters of component '{component}' must be a dict, got {type(params).__name__}.")`.
   `reference_signature` on a non-reference raises
   `ValueError(f"Expected a {{component, params}} reference, got {reference!r}.")`.

The result is a new mapping; the input is never mutated. Determinism is the
point: "Mappings are returned with their keys sorted at every level, while lists
keep their order. The signature is compared as JSON text by the database
natural-key lookups, so two configurations that differ only in key order must
serialise identically." Note the dispatch does not canonicalise tuples, sets or
enum values: an `Enum` parameter is passed through, so its `repr` participates
in the JSON text.

### 3.2 Where it is used

```text
params → persistence_signature(...) → identity
identity ─┬─► rag_sparse_retriever / rag_dense_retriever natural-key lookup
          ├─► sparse artifact folder hash
          └─► persisted `parameters` column of the detail row
```

`RetrieverSetupService.setup()` computes `identity_params` and uses it for the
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
| `rag_dense_retriever` | as sparse, plus `embedding_model_id` (FK `rag_embedding_model.id`) | `UniqueConstraint("class_name", "parameters", "chunk_set_id", "embedding_model_id", name="uix_rag_dense_retriever")` |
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
└── embeddings/
    └── doc_id-<doc>__content-<16 hex>__embedding_model_id-<id>/
        └── embeddings.npy
```

`SPARSE_RETRIEVERS_DIRNAME = "sparse_retrievers"` and
`EMBEDDINGS_DIRNAME = "embeddings"` are in `services/RAG/storage_layout.py`;
`EMBEDDINGS_FILENAME = "embeddings.npy"` is in
`services/RAG/embedding_storage_service.py`.

Sparse identity (`_build_sparse_persistence_for`):

```python
identity = sha256(json.dumps({
    "class_name": model_class.__name__,
    "params": dict(sorted(persistence_signature(...).items())),
    "corpus": build_corpus_content_hash(self._chunks),
    "chunking": self._chunking_key,
}, sort_keys=True))[:16]
folder = os.path.join(env_RAG_path, SPARSE_RETRIEVERS_DIRNAME,
                      f"sparse_retriever_id-{identity}")
```

`build_corpus_content_hash` (`services/RAG/utils.py`) is a SHA-256 over, per
document in ascending id order and per chunk in ascending position order,
`json.dumps({"document_id", "document_position", "hash"}, sort_keys=True)` plus
`b"\n"`. Chunk database ids are excluded: they are per-session rowids that
"identify nothing about the content". `Chunk.hash` is `sha256(text)`.

Embedding matrices (`_build_dense_persistence`):

```python
content_key = sha256(json.dumps({
    "corpus": build_corpus_content_hash({doc_id: document_chunks}),
    "chunking": chunking_key,
}, sort_keys=True))[:16]
folder = f"doc_id-{doc_id}__content-{content_key}__embedding_model_id-{id}"
```

with a legacy fallback: while the content folder holds no `embeddings.npy`, the
old `doc_id-{doc}__chunk_set_id-{set}__embedding_model_id-{id}` folder is used
if it does hold one, "so the first answer after an upgrade does not embed the
documents again".

Invalidation is **by identity only**: different corpus, chunking key, class or
persisted parameters ⇒ different folder ⇒ refit. There is no version field, no
mtime check and no schema stamp.

### 3.5 Row → chunk rebinding

The artifacts store ids, not text, so a folder written by one session can be
loaded by another.

**Sparse.** The persisted map is `{matrix_row: Chunk.id}`. `load()` accepts it
only when `row_map == self.row_map_for_corpus()`, where the latter is
`{row: chunk.id}` over `_ordered_chunks()`: chunks ordered by document id
ascending, then position ascending. On a match, `init_model()` sets
`_chunk_lookup = _chunks_by_id()`, binding those ids to **this** session's
`Chunk` objects; "the chunk text is read from the chunk set rather than kept in
the retriever files". A mismatch logs and refits.

**Dense.** There is no persisted map: `init_similarity_matrix()` rebuilds
`matrix_row_to_chunk_id`, `chunk_id_to_doc_id` and `_chunk_key_by_id` from the
current corpus in the same `(document id asc, position asc)` order the writer
used, then `np.vstack`s the per-document matrices. Two sessions over the same
corpus therefore line up row for row.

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
```

No defaults: both arguments are required. `SparsePersistence(model_dir=None)` is
the documented "must fit" signal. `DensePersistence(matrix_dirs={},
embedding_model_id=0)` is the live "no embedding model resolved" sentinel.

| Artifact | Written by |
| -------- | ---------- |
| Sparse `.pkl` set | `TFIDFRetriever.save` / `BM25Retriever.save`, called by `_save_sparse` when `needs_save() or not model_dir or not isdir(model_dir)` |
| Per-document `embeddings.npy` | `DenseEmbeddingRetriever.compute_missing_embeddings` (atomic) |
| `rag_retriever` + detail rows | `RetrieverDBService` via `_save_dense` / `_save_sparse` / `_save_composite` |
| `rag_embedding_matrix` rows | `_save_dense` (records `matrix_shape` per document) |

`BaseRetriever.save`/`load` are empty stubs. The dense retriever deliberately
does **not** override them: its state is the per-document matrix files, and the
persistence object is supplied by the setup service.

---

## 4. The trace contract

### 4.1 `retriever_trace`

```python
def retriever_trace(model: Any, chunks: List[Chunk], **extras: Any) -> Dict[str, Any]
```

1. Reject extras that shadow a canonical key. `_CANONICAL_KEYS = ("name",
   "chunks", "description", "representation", "schema_summary")`; a violation
   raises `ValueError("Trace node keys 'a', 'b' are canonical and cannot be
   overridden by extras.")`, listing the offending keys in canonical order.
2. `node = {"name": type(model).__name__, "chunks": [chunk_ref(c) for c in chunks]}`
3. Add `"description"` when the class declares its own `DESCRIPTION`.
4. Add `"representation"` when at least one language renders.
5. Add `"schema_summary"` when the model exposes `get_schema_summary()`.
6. `node.update(extras)`: technique keys (`children`, `scores`, `rounds`,
   `pool`, `selection`) are added last, in the caller's order.

| Key | Present when |
| --- | ------------ |
| `name` | always: `type(model).__name__` |
| `chunks` | always: refs in retrieval order |
| `description` | the class declares `DESCRIPTION` in its own `__dict__` |
| `representation` | `REPRESENTATION` renders at least one language |
| `schema_summary` | the model has `get_schema_summary` |
| `children` | composites only (single-child composites included) |
| `scores` | cross-encoder, only when it actually re-scored |
| others | technique-specific; see [`11`](./11-composite-and-agentic-retrievers.md) |

`description` deliberately reads `type(model).__dict__.get("DESCRIPTION")` rather
than `getattr`, "so anonymous test stubs inheriting the generic base description
do not emit one". `_serialize_schema_summary` lets any exception escape: "a
broken summary is a defect of the retriever and fails the trace explicitly", so a
retriever whose summary resolution raises fails `retrieve()` even when retrieval
succeeded.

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

`_render_representation` reads `type(model).get_representation()` and renders each
language template against `model._trace_params`, the deep copy the factory took
before construction consumed it. Rules:

* `_PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")`; placeholders are dotted paths.
* `_MISSING_VALUE = "\u2014"` (em dash) fills an unresolvable placeholder;
  `_LANGUAGES = ("en", "es", "pt", "de", "zh")`.
* A template without placeholders is returned as-is. A template whose
  placeholders **all** fail yields nothing for that language; if every language
  fails, the key is omitted (the frontend then falls back to the description).
* A placeholder may only drill into a component reference; a plain nested dict is
  not traversed. Primitives render via `str()` (`True` → `"True"`, empty string →
  `"\u2014"`, list/dict → `"\u2014"`), and a present-but-`None` parameter is
  indistinguishable from a missing one.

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

### 5.3 Merging: adjacency, order, rebuild

`_merge_chunks(chunks, window_size)`:

1. Return the input unchanged when the injected corpus is empty.
2. Build per document the chunks sorted by `document_position` and their
   positions.
3. Per input chunk, decide the covered range: already expanded
   (`source_positions` truthy) → `(min, max)`, keep the chunk as-is; merge-only
   mode (`window_size is None`) → `(position, position)`, keep it; otherwise look
   the anchor up in the corpus: **not present** → passthrough unchanged;
   present → `_window_bounds`, mark for rebuild.
4. Group ranges per document, sort by start, fold: `candidate.start <=
   current.end` merges (overlap **or adjacency**) extends the end, keeps the
   **earliest retrieval order**, and forces a rebuild because a fixed chunk
   cannot represent the union.
5. Rebuild each merged range, keep the passthrough chunks, and sort by the stored
   first index to restore retrieval order.

Two non-obvious results: adjacent ranges merge into one unit, and a merged unit
inherits the earliest contributing index, so it can appear *before* the chunk
that triggered it.

### 5.4 `_build_expanded_chunk` and `source_positions`

```python
selected = ordered[bisect_left(positions, start) : bisect_right(positions, end)]
if not selected:
    return None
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
    query_chunks, query_node = unpack_retrieval_result(self.retriever.retrieve(query))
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
`retrievers/dense/dense_embedding_retriever.py` is the **only** class treated as
dense by the factory and the setup service
(`issubclass(model_class, DenseEmbeddingRetriever)`), which is what decides the
persistence object it receives.

| Param | Type | Placeholder |
| ----- | ---- | ----------- |
| `embedding_model` | `component_field(parent="TextEmbeddingConverter")` | `ParaphraseMultilingualMiniLML12V2Embedding` |
| `similarity_metric` | `component_field(parent="BaseSimilarityMetric")` | `CosineSimilarity` |
| `top_k` | `int_field(gt=0)` | `5` |
| `enable_retrieve_then_expand` | `bool_field()` | `False` |
| `expand_window` | `int_field(ge=1, le=32)` | `3` |

`NON_PERSISTENT_PARAMS = ("enable_retrieve_then_expand", "expand_window",
"similarity_metric", "top_k")`. Construction pops and checks the converter
(`TypeError(f"Expected TextEmbeddingConverter instance, got {type(embedding_model).__name__}")`),
normalises the metric with `require_similarity_metric`, calls the base, pops
`_top_k`, and rewrites
`params["embedding_model"] = {"component": cls.__name__, "params":
dict(sorted(converter.params.items()))}`; sorted, so the persistence signature
is order independent. `similarity_metric` is not kept in `self.params`; the
read-only property returns the class name (`"CosineSimilarity"`) for the
schema-summary resolver.

### 6.2 Two layers

1. **Embedding layer**: `TextEmbeddingConverter` subclasses in
   `converters/hugging_face/text_embedding/`, registered as
   `TEXT_EMBEDDING_CONVERTERS`. They own loading, tokenisation, pooling, the
   query/passage prompts and vector generation; `SentenceTransformerTextEmbedding`,
   `E5TextEmbedding` and `InstructorTextEmbedding` sit between the base and the
   checkpoint classes. Chunks are encoded with role `passage`, queries with role
   `query`.
2. **Retriever layer**: this class. It owns the corpus matrix, the row maps,
   top-k selection, trace and expansion.

Because the field is a `component_field` on the abstract converter, the embedding
model is chosen at configuration time and any registered embedding component can
be swapped in without touching the retriever.

### 6.3 Building the index

`init_model()` = `compute_missing_embeddings()` then `init_similarity_matrix()`;
the converter loads its checkpoint lazily on first `encode`.

`compute_missing_embeddings()`, per document in ascending id order:

1. skip when `matrix_dirs.get(doc_id)` is `None` or the document has no chunks
   (this is how a scanned PDF with no text is skipped);
2. skip when `{matrix_dir}/embeddings.npy` exists: **file presence is the only
   "already embedded" marker**;
3. encode the chunk texts in ascending position with role `passage`;
4. `os.makedirs(matrix_dir, exist_ok=True)`;
5. `with atomic_open(matrix_path, "wb") as f: np.save(f, embeddings)`.

The write is atomic (`core/atomic.py`: temp file in the same directory, then
`os.replace`) because "a half-written matrix left behind by a killed indexing job
would be skipped forever and break every later load". Passing an open file to
`np.save` avoids a second `.npy` suffix.

`init_similarity_matrix()` resets `similarity_matrix = None` and the three maps
`matrix_row_to_chunk_id`, `chunk_id_to_doc_id`, `_chunk_key_by_id`, then for each
document in ascending id order: skip when there is no folder or no chunks; skip
when `embeddings.npy` is missing (**that document silently contributes no
rows**); record `matrix_row_to_chunk_id[row] = chunk.id`,
`chunk_id_to_doc_id[chunk.id] = doc_id`,
`_chunk_key_by_id[chunk.id] = (doc_id, position)` per position; append
`np.load(matrix_path)`. Finally `similarity_matrix = np.vstack(all_embeddings)`
when the list is non-empty. Row order is `(document id asc, document position
asc)`, "deliberately *not* dict insertion order, so a matrix written by another
session over the same corpus lines up row for row".

### 6.4 Query time and the metric math

```python
self._check_infra()
if self.similarity_matrix is None:
    raise ValueError("Similarity matrix not initialized.")
k = top_k if top_k is not None else self._top_k
query_embedding = self.embedding_model.encode([query], role=QUERY)[0]
distances = self._similarity_metric.distances(
    query_embedding.reshape(1, -1), self.similarity_matrix)[0]
top_indices = np.argsort(distances)[:k]
results = []
for idx in top_indices:
    chunk_id = self.matrix_row_to_chunk_id[idx]
    doc_id, chunk_key = self._chunk_key_by_id[chunk_id]
    results.append(self.chunks[doc_id][chunk_key])
results = self._finalize_retrieval(results)
return results, retriever_trace(self, results)
```

`np.argsort` uses the default (quicksort, not stable), so ties are ordered
implementation-defined rather than by corpus order. The trace carries refs only:
**no scores** for a leaf retriever.

`BaseSimilarityMetric.distances(queries, vectors)` is exactly
`pairwise_distances(queries, vectors, metric=self.SKLEARN_METRIC)` from
`sklearn.metrics.pairwise`, returning a dense `(len(queries), len(vectors))`
matrix even for sparse inputs. With dot product `x·y`, Euclidean norm `‖·‖₂` and
dimensionality `d`:

| Metric | `SKLEARN_METRIC` | Distance |
| ------ | ---------------- | -------- |
| `CosineSimilarity` | `"cosine"` | `1 − (x·y) / (‖x‖₂·‖y‖₂)`: direction only |
| `EuclideanSimilarity` | `"euclidean"` | `√(Σᵢ (xᵢ − yᵢ)²)` |
| `ManhattanSimilarity` | `"manhattan"` | `Σᵢ |xᵢ − yᵢ|` |

All three are components (`TYPE = "SimilarityMetric"`) with an empty `BaseSchema`
subclass and identical multilingual display names. `require_similarity_metric(x)`
raises `TypeError(f"Expected BaseSimilarityMetric instance, got {type(x).__name__}")`
for anything else, explicitly the guard against "the bare metric name a legacy
configuration stored". With the default cosine metric and the converters' default
`normalize=True` (L2 normalisation in float32), the distance is in practice
`1 − q·v`; cosine distance lies in `[0, 2]`, and an all-zero query row gives
`1.0` to every stored row.

### 6.5 Errors and empty index

| Situation | Exception / message |
| --------- | ------------------- |
| `inject_infra` not called | `RuntimeError("{cls}: infrastructure not injected. …")` |
| no matrix (empty corpus, or no document had a matrix) | `ValueError("Similarity matrix not initialized.")` |
| `retrieve` before `init_model` | `AttributeError: … has no attribute 'similarity_matrix'` |
| wrong converter | `TypeError("Expected TextEmbeddingConverter instance, got X")` |
| wrong metric | `TypeError("Expected BaseSimilarityMetric instance, got X")` |
| `get_chunk_vectors` with no matching id | `ValueError("None of the provided chunk_ids [...] were found in the similarity matrix.")` |

`k <= 0` is not rejected (`0` returns `[]`, `-1` drops the last row), and
`k > N` returns all rows.

### 6.6 Scoring, vectors, persistence

`score_chunks` re-encodes the query, inverts `matrix_row_to_chunk_id` to
`{chunk_id: row}`, drops unknown ids and returns `(chunk_id, distance)` sorted
ascending; it re-embeds the query on every call, so `rerank_chunks` pays an
extra encode. `get_chunk_vectors(chunk_ids)` returns the fancy-indexed rows, does
**not** call `_check_infra`, and raises the "None of the provided chunk_ids" error
when nothing matches.

There is no `save`/`load` override: "the dense retriever's entire on-disk state is
the per-document `embeddings.npy`". `embedding_model_id` is never read by the
class (the setup service uses it for `DensePersistence` and
`rag_embedding_matrix`), so there is no compatibility check between the vectors
on disk and the configured model: a wrong pairing surfaces only as a width
mismatch, if at all. `close()` calls the converter's `close`, freeing the
checkpoint so the generator can be loaded next to it. Memory: the whole index is
resident (`N × d` float32 plus `N` map entries), `np.vstack` duplicates the
per-document arrays while building, and there is no ANN index; one
`pairwise_distances` per query, O(N·d).

---

## 7. Sparse retrieval

### 7.1 `SparseRetriever`

`SparseRetriever(UnitRetriever)` in `retrievers/sparse/sparse_retriever.py` is the
abstract base for keyword/term-frequency retrievers. It is not a `ChunkScorer`
itself; the concrete classes add it. Module constant
`SIMILARITY_FUNCTION_FIELD = "similarity_function"` (note the different key from
dense's `similarity_metric`).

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

`TFIDFRetriever(SparseRetriever, ChunkScorer)` adds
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
return results, retriever_trace(self, results)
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

`BM25Retriever(SparseRetriever, ChunkScorer)` adds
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
tf = self._converter.fit_matrix(chunk_texts).copy()      # CountVectorizer counts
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

`CrossEncoderRetriever(CompositeRetriever, ChunkScorer, ABC)`. A cross-encoder
runs one joint transformer pass per `(query, document)` pair, so it cannot score
the corpus; it is a **re-ranker**: a fast child (BM25, TF-IDF, dense) fetches a
candidate set and the cross-encoder re-scores and re-orders it.

The split is deliberate: the **ranker (child)** decides how many candidates are
fetched, through its own `top_k`; the **reranker (this class)** re-scores them
and returns the top `top_k`. "It has no `retrieval_factor` or any other knob that
expands the candidate set."

`NON_PERSISTENT_PARAMS = base + ("top_k",)`: "Re-ranking selects the final
`top_k` at query time; the cross-encoder model has no persisted state, so only
the child is persisted." `_get_main_parameters()` is `{"top_k": "top_k"}` and
`SCORING_CHILD` stays `None` because this scorer has its own model. Persistence is
refused by design (`save`/`load` raise `NotImplementedError` explaining that the
checkpoint is downloaded on demand); `init_model()` calls `self.load()`, and the
concrete subclass overrides only `load()`.

### 8.2 `retrieve()`

```python
if not self._children:
    raise RAGRetrieverEmptyChildrenError(f"{type(self).__name__} requires exactly one child retriever.")
child = self._children[0]
effective_k = top_k if top_k is not None else self._top_k
if not isinstance(effective_k, int) or effective_k < 1:
    raise RAGRetrieverError(f"top_k must be an integer >= 1, got {effective_k!r}.")
candidates, child_node = unpack_retrieval_result(child.retrieve(query))
if len(candidates) <= effective_k:
    results = self._finalize_retrieval(candidates)
    return results, retriever_trace(self, results, children=[child_node])
scores = self._cross_score(query, candidates)
scored = list(zip(candidates, scores, strict=True))
scored.sort(key=lambda x: x[1], reverse=True)
results = [chunk for chunk, _ in scored[:effective_k]]
results = self._finalize_retrieval(results)
return results, retriever_trace(self, results, children=[child_node],
                                scores=self._score_trace(results, scored))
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
RAGRetrieverError("Model '{name}' returned multi-column scores but no score_index is configured.")
```

`languages` includes the sentinel `"multi"` in the mmarco entry; neither
`languages` nor `description` is read by code.

### 8.4 Loading and scoring

`SentenceTransformerCrossEncoderRetriever` has
`DISPLAY_NAME = "SentenceTransformer Cross-Encoder"`, `COLOR = "#FF5722"`,
`ICON = "Shuffle"` (the only retriever overriding the base colour/icon), and
`REPRESENTATION = "model {model_name} · top-k {top_k}"`.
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
imports `sentence_transformers` and `torch` lazily, and constructs:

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
the result is 2-D, selects `scores[:, score_index]`. Failures are wrapped once:
`RAGRetrieverError(f"Cross-encoder prediction failed: {exc}")`.

### 8.5 Scores in the trace

`_score_trace(results, scored)` returns
`[{"ref": "<doc>_<pos>", "score": <raw logit>}, …]`: every scored candidate keeps
an entry (not only the winners, so the trace can show the discarded candidates),
an expanded unit's entry takes the **maximum** score among the candidate positions
it covers (or its own ref when it was a candidate), and insertion order is score
order followed by expanded units whose ref was not a candidate. Without this "the
frontend could not label the units it renders". Retrieval never returns scores to
the caller: the trace is the only score surface.

### 8.6 `score_chunks`

```python
chunks = getattr(self, "chunks", None)
if chunks is None:
    raise RAGRetrieverError("Cross-encoder infrastructure not injected. "
                            "Call inject_infra() before score_chunks().")
...
scores = self._cross_score(query, valid_chunks)
distances = [1.0 - float(expit(score)) for score in scores]   # scipy.special.expit
scored.sort(key=lambda x: x[1])
```

`distance = 1 − sigmoid(logit) ∈ (0, 1)`, lower is more relevant, so a
cross-encoder is comparable with the other scorers' distances when used as a pool
re-ranker. Unknown ids are dropped; all-unknown returns `[]`. `get_chunk_vectors`
is delegated to the single child (so a cross-encoder can itself sit under an
`MMRRerankerRetriever`); without a child it raises
`RAGRetrieverEmptyChildrenError`, and a child without the method raises
`RAGRetrieverError(f"Child retriever {ChildCls} does not support get_chunk_vectors().")`.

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

## 9. The `ChunkScorer` capability

`retrievers/capabilities.py`:

> A capability is a plain ABC mixin, not a registered component base type. A
> retriever has a capability when its class inherits the interface, and the
> component registry resolves a schema field declared with that interface as its
> parent (`component_field(parent="ChunkScorer")`) by walking the class MRO. So
> the choice of which components a field offers is made by the class hierarchy
> and never by a list of names.

Adding a capability = one ABC here, inheriting it in the retrievers that satisfy
its contract, and declaring it as the `parent` of the fields that need it.

A retriever is a chunk scorer when its `score_chunks` gives **every candidate it
holds** a distance from the query, comparable across the candidates it scores, so
scorers can reorder a pool they did not retrieve. Counter-example, from the
docstring: "A retriever that fuses several children by averaging their scores is
not a scorer: each child may score a different subset of the candidates, so the
averages are not comparable and a chunk no child scored has no score at all."

```python
class ScoringChild(Enum):
    FIRST = "first"
    LAST = "last"

class ChunkScorer(ABC):
    SCORING_CHILD: ClassVar[Optional[ScoringChild]] = None
    @abstractmethod
    def score_chunks(self, chunk_ids, query) -> List[Tuple[int, float]]: ...
    def rerank_chunks(self, chunks, query) -> List[Chunk]: ...
```

A **composite scorer** reports the scores of one of its children, so that child
must itself be a scorer; `SCORING_CHILD` names it. A **leaf scorer**, or one that
scores with its own model, leaves it `None`. Current values: `None` for dense,
TF-IDF, BM25 and cross-encoder; `FIRST` for MMR, `AgenticSingleRetriever` and
`AgenticRerankerRetriever`; `LAST` for `SequentialRetriever`.

`rerank_chunks(chunks, query)`:

1. `[]` for an empty pool, without calling `score_chunks`.
2. `covered = self._covered_ids(chunks)`; `distances = self._distances(covered, query)`.
3. Per chunk, `_best_distance(covered[i], distances)`; a `None` increments
   `unscorable`.
4. Any unscorable chunk aborts:
   `RAGRetrieverRerankError(f"{cls} could not score {n} of the {m} pooled chunks; its index does not hold them.")`
5. Sort by `(distance, pool order)` and return the first `self.retrieval_top_k`.

`_covered_ids` maps a plain chunk to `[] if chunk.id is None else [chunk.id]` and
an expanded window to the ids of every stored chunk at its `source_positions`; a
window none of whose positions resolve raises
`RAGRetrieverRerankError(f"{cls} could not resolve the chunks of a window of
document {doc} at positions {sorted(positions)} in its chunk store.")`. A scorer
with no chunk store "cannot resolve a window, so it ranks it by its own id, the id
of the first chunk it covers". `_distances` deduplicates ids in first-appearance
order, returns `{}` without a `score_chunks` call when there is nothing to score,
and otherwise returns `dict(self.score_chunks(unique_ids, query))`.

The all-or-nothing rule is the important contract: a partially scored pool would
silently rank unscored chunks last, so it fails loudly instead.

---

## 10. Parameter tables for the unit retrievers

"Placeholder" is the value the generated form seeds; a field without a
class-level default is **required** in a payload. The two shared expansion fields
(`enable_retrieve_then_expand` = `False`, `expand_window` = `3`, `1…32`) appear on
every row set and are omitted from the per-retriever tables.

| Retriever | Param | Type | Default / placeholder | Notes |
| --------- | ----- | ---- | --------------------- | ----- |
| Dense | `embedding_model` | component (`TextEmbeddingConverter`) | `ParaphraseMultilingualMiniLML12V2Embedding` | required; shapes identity |
| Dense | `similarity_metric` | component (`BaseSimilarityMetric`) | `CosineSimilarity` | required; query-time |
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
| Dense | `embedding_model` (class + its own signature) | `similarity_metric`, `top_k`, expansion |
| TF-IDF | `vectorizer` (class + parameters) | `similarity_function`, `top_k`, expansion |
| BM25 | `vectorizer`, `k1`, `b`, `delta` | `similarity_function`, `top_k`, expansion |
| Cross-encoder | nothing (only the child is persisted) | `model_name`, `top_k`, expansion |

---

## 11. `RetrieverFactory` and where setup happens

`retrievers/retriever_factory.py` is "Pure factory for retriever instances.
Builds retriever models from the component registry. Phase 1 only -- no I/O
(embeddings, similarity matrices)."

```python
RetrieverFactory(registry, RAG_path, chunks, documents=None)
.create(component_name, params, persistence: DensePersistence | SparsePersistence | None = None)
  -> RetrieverFactoryResult(model=...)
```

`create()`:

1. `params = normalize_payload(params)`: unwraps the frontend
   `{"properties": {…}}` envelope into canonical `{component, params}` refs.
2. `trace_params = copy.deepcopy(params)` **before** anything pops `children`
   ("Composite creation pops `children` from the mapping, so snapshot the raw
   configuration first for trace representation rendering").
3. Registry lookup; `KeyError` becomes
   `RAGComponentNotFoundError(f"Component '{component_name}' not found in registry")`.
4. `issubclass(model_class, CompositeRetriever)` selects `_create_composite`
   (recursively creates children, reinstates the instances, resolves
   `COMPONENT_PARAMS` through the pure factories) or `_create_unit`.
5. `result.model.set_trace_params(trace_params)`.

`_create_unit`:

```python
validated = model_class.SCHEMA.model_validate(params)
resolved = fill_objects(validated, self._registry)      # refs → live instances
model = model_class(**resolved)

if issubclass(model_class, DenseEmbeddingRetriever):
    # RAGRetrieverMissingParameterError("A DensePersistence is required …")
    model.inject_infra(self._RAG_path, self._chunks, persistence, self._documents)
elif issubclass(model_class, SparseRetriever):
    # RAGRetrieverMissingParameterError("A SparsePersistence is required …")
    model.inject_infra(self._RAG_path, self._chunks, persistence, self._documents)
else:
    raise RAGRetrieverError(f"Unsupported unit retriever: {model_class.__name__}")
```

The model is constructed *before* the persistence type check, so the
missing-persistence error is raised after `__init__` side effects.
`resolve_component_params(model_class, params, registry, llm_resolver=None)`
resolves only the keys listed in `model_class.COMPONENT_PARAMS` (`llm_model`
through `LLMFactory` or an injected resolver, `prompt` through `PromptFactory`),
type-checking against `TextToTextGenerationTaskModel` / `BasePrompt` and raising
`RAGRetrieverEvaluationError` on mismatch. It matters only for the agentic family
(see [`11`](./11-composite-and-agentic-retrievers.md)); for unit retrievers the
tuple is empty.

`RetrieverSetupService` wraps the factory in three phases:

| Phase | Call | What happens |
| ----- | ---- | ------------ |
| 1 | `build_model(component_name, params, persistence)` | `RetrieverFactory.create` (no I/O) |
| 2 | `initialize_model(model)` | `model.init_model()` (load or fit, embeddings, matrix) |
| 3 | `persist_model(model, name, identity_params)` | `_save_unit` / `_save_composite`, then `model.set_id(bridge_id)` |

`setup()` is cache-first: normalise, compute the persistence signature, try
`_load_unit_from_db(model_class, class_name, identity_params, params)`, return the
loaded model on a hit; otherwise build the persistence object, build, initialise
and persist. Composites go through `_setup_composite`, which always builds fresh
("composites are NOT cached since they are lightweight to reconstruct (children
are individually cached)") and reuses a bridge keyed by
`(class, pipeline, ordered child ids)`.

When this runs, and what invalidates an index, is documented in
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
| One `retrieve()` returning `(chunks, trace)` | composites nest without adapters and the trace travels with the data it describes; "there is no optional/parallel API" |
| `unpack_retrieval_result` guard | a bare 2-item list would unpack as `(chunks, trace)` and corrupt the trace |
| Trace refs keyed `"<doc>_<pos>"` | the pipeline and the frontend join trace to text without duplicating payloads |
| Expansion as a final post-process | widening must not disturb ranking, and it stays out of the identity |
| Query-time knobs in `NON_PERSISTENT_PARAMS` | tuning one must not force a re-index |
| Sorted mappings in the signature | the DB compares the signature as JSON text |
| Content-addressed folders | two sessions over one corpus share one fitted state |
| Rows stored, not objects | a shared artifact is rebound to the current session's chunks; text stays in the chunk set |
| Row order `(doc asc, pos asc)` | deterministic across sessions; anything else mis-associates vectors and chunks |
| Capability mixins, not name lists | `component_field(parent="ChunkScorer")` resolves by MRO |
| Scorers must be comparable | averaging children over disjoint candidate subsets is not a ranking |
| All-or-nothing rerank | a partial pool would silently rank unscored chunks last |
| Child `top_k` owns the candidate set | the cross-encoder costs one forward pass per candidate |
| `activation_fn=nn.Identity()` | raw logits preserve ordering; the default sigmoid compresses it |
| NLI `score_index=1` | three-logit heads must collapse to entailment |
| `top_k` declared per class | composites derive it, so a single base field would be wrong |
| Schema validators mirror constructor checks | or a stored configuration validates and then fails at construction |

### 12.2 Sharp edges

1. `UnitRetriever._check_infra` documents `RuntimeError` but raises
   `AttributeError` when `inject_infra()` was never called.
2. `BaseRetriever.inject_infra` promises `TypeError` for bad argument types but
   performs none; the corpus validator raises `ValueError`.
3. The `top_k` override is unvalidated by unit retrievers: `0` returns `[]`, a
   negative value slices from the end, `> N` returns everything. Only the
   cross-encoder checks (`≥ 1`, but `True` passes as `1`).
4. `np.argsort` is not stable, so equal distances are ordered
   implementation-defined, not by corpus order.
5. A dense document whose `embeddings.npy` is missing silently contributes no
   rows; `retrieve` cannot tell the index is incomplete.
6. A reused `embeddings.npy` with a different row count than the current chunk
   count shifts the row→chunk mapping silently (only width mismatches across
   documents raise, inside `np.vstack`).
7. `DensePersistence.embedding_model_id` is never read by the dense retriever, so
   a wrong model/vector pairing goes undetected.
8. Sparse refit is decided by `{row: chunk.id}` equality, which cannot detect a
   same-length corpus whose text changed within a chunk while ids still line up;
   the folder hash normally catches that first.
9. Sparse artifacts give file-level atomicity only; `.pkl` files are
   unauthenticated, so loading a tampered folder executes arbitrary code.
10. BM25 does not IDF-weight the query and keeps `_tf_matrix` resident and on
    disk though nothing reads it after `_fit()`.
11. The cross-encoder checkpoint is never released: no `close()` override.
12. `CrossEncoderRetriever` accepts extra children silently; the schema is the
    only real guard.
13. `_render_primitive` renders non-scalars as `"\u2014"` and cannot distinguish a
    `None` parameter from a missing one.
14. A broken `get_schema_summary()` fails `retrieve()` even when retrieval
    succeeded, because the trace is built inside `retrieve()`.
15. `persistence_signature` does not canonicalise tuples, sets or enums; an enum
    parameter's `repr` participates in the JSON text.
16. `strip_expansion_options` exists but has no production caller; identity
    stripping is done by `persistence_signature`.

### 12.3 Where to change what

| Goal | File |
| ---- | ---- |
| Add a shared retriever parameter | `retrieval_expansion.py` (or a new schema mixin) + `NON_PERSISTENT_PARAMS` if query-time |
| Change expansion defaults or limits | `retrieval_expansion.py` (`DEFAULT_EXPAND_WINDOW`, `MAX_EXPAND_WINDOW`) |
| Change window or merge semantics | `base_retriever.py` (`_window_bounds`, `_merge_chunks`, `_build_expanded_chunk`) |
| Add a trace key | the concrete `retrieve()` via `retriever_trace(..., key=…)`; then the frontend in `19` |
| Change trace keys or rendering | `trace_utils.py` |
| Change identity rules | `persistence_signature.py` plus each class's `NON_PERSISTENT_PARAMS` |
| Change folder names or hash inputs | `services/RAG/retriever_setup_service.py`, `storage_layout.py`, `utils.py` |
| Change DB natural keys | `dependencies/database/models.py` (constraints) and `services/RAG/retriever_db_service.py` (lookups) |
| Add a similarity metric | subclass `BaseSimilarityMetric` with `SKLEARN_METRIC` + `SCHEMA`, register it |
| Add an embedding model | a `TextEmbeddingConverter` subclass registered under `TEXT_EMBEDDING_CONVERTERS` |
| Add a dense or sparse technique | subclass `UnitRetriever`/`SparseRetriever`, implement `retrieve`/`score_chunks`/`retrieval_top_k`, add `ChunkScorer` if it can score a pool, extend `NON_PERSISTENT_PARAMS`, register it |
| Add a cross-encoder checkpoint | `CROSS_ENCODER_MODELS` (+ `score_index` for multi-logit heads) |
| Change `ChunkScorer` semantics | `capabilities.py`: every scorer inherits the change |

### 12.4 Error-message index

```text
"{cls}: infrastructure not injected. Call inject_infra() before retrieve()."
"Expected SparsePersistence or DensePersistence, got {type}"
"Chunks must be a dictionary."
"Document ID {id} must be an integer."
"Chunks for document ID {id} must be a dictionary."
"Chunk ID {id} in document ID {doc} must be an integer."
"Chunk {id} in document ID {doc} must be an instance of Chunk."
"Chunk {id} document_id {a} != doc ID {b}."
"ID is already set to {id}, cannot reassign to {new}."
"retrieve() must return a (List[Chunk], Dict) tuple, got {shape}."
"Trace node keys {keys} are canonical and cannot be overridden by extras."
"Expected a {component, params} reference, got {value}."
"The parameters of component '{name}' must be a dict, got {type}."
"Component '{name}' not found in registry"
"A DensePersistence is required for dense retrievers but none was provided."
"A SparsePersistence is required for sparse retrievers but none was provided."
"Unsupported unit retriever: {name}"
"Similarity matrix not initialized."
"None of the provided chunk_ids {ids} were found in the similarity matrix."
"None of the provided chunk_ids {ids} were found in the TF-IDF matrix."
"None of the provided chunk_ids {ids} were found in the BM25 matrix."
"Cannot save TFIDFRetriever: persistence.model_dir is None."
"Cannot save BM25Retriever: persistence.model_dir is None."
"The converter must be fitted before transforming."
"{cls} requires exactly one child retriever."
"top_k must be an integer >= 1, got {k}."
"Cross-encoder infrastructure not injected. Call inject_infra() before score_chunks()."
"Cross-encoder model not loaded. Call load() before retrieve() or score_chunks()."
"Unknown cross-encoder model '{name}'. Choose one from CROSS_ENCODER_MODELS."
"Failed to load cross-encoder model '{name}': {exc}"
"Model '{name}' returned multi-column scores but no score_index is configured."
"Cross-encoder prediction failed: {exc}"
"Child retriever {cls} does not support get_chunk_vectors()."
"{cls} could not score {n} of the {m} pooled chunks; its index does not hold them."
"'{ENABLE_FIELD}' must be a boolean, got {type} {value}."
"'{WINDOW_FIELD}' must be an integer in [1, 32], got {value}."
"Expected BaseSimilarityMetric instance, got {type}"
```

### 12.5 Tests that pin this layer

| Suite | Covers |
| ----- | ------ |
| `tests/back/RAG/test_retriever_expansion.py` | windows, merging, cardinality |
| `tests/back/RAG/test_retriever_identity.py` | `persistence_signature` stability |
| `tests/back/RAG/test_retriever_trace.py` | node keys, refs, left-outer join |
| `tests/back/RAG/test_retriever_schema_summary.py` | summary recursion and depth bound |
| `tests/back/RAG/test_retriever_representation.py` | templates and fallbacks |
| `tests/back/RAG/test_dense_retriever_id_space.py` | `Chunk.id` vs document position |
| `tests/back/RAG/test_sparse_retriever_state.py` | row map, save/load, refit |
| `tests/back/RAG/test_similarity_metrics.py` | cosine / euclidean / manhattan |
| `tests/back/RAG/test_cross_encoder_retriever.py` | short-circuit, ordering, trace scores |
| `tests/back/RAG/test_retrieval_pool.py` | pool identity and `ChunkScorer` semantics |

Running a single suite, and what each one asserts, is documented in
[`18-testing-and-debugging.md`](./18-testing-and-debugging.md).
