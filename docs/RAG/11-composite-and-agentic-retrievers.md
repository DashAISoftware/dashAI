# Composite and Agentic Retrievers

This page is the reference for the retrievers that **contain other retrievers**:

- the three fixed-strategy composites (`SequentialRetriever`, `ParallelRetriever`
  and `MMRRerankerRetriever`) which combine their children with a deterministic
  rule at query time;
- the three LLM-backed retriever families (`AgenticSingleRetriever`,
  `AgenticEnsembleRetriever` and `AgenticRerankerRetriever`) which ask a language
  model either *whether the retrieved pool is sufficient* or *which candidates
  are best*, and act on that answer.

The base retriever contract (`retrieve` returning `(chunks, trace)`, the trace
node shape, `inject_infra`, the persistence signature, unit retrievers and the
`ChunkScorer` capability) is documented in [10-retrievers.md](10-retrievers.md);
this page assumes it. Trace rendering on the frontend is in
[19-frontend-documents-and-trace.md](19-frontend-documents-and-trace.md); the
optional reranker that consumes `ChunkScorer` is in
[12-query-transformation.md](12-query-transformation.md); known constraints that
are consequences of what is described here are collected in
[05-known-limitations.md](05-known-limitations.md).

Unless stated otherwise, paths are relative to the repo root and the code lives
in `DashAI/back/models/RAG/retrievers/composite/`.

---

## At a glance

| Class | Children | Combines by | LLM | `retrieval_top_k` | `ChunkScorer` |
| --- | --- | --- | --- | --- | --- |
| `SequentialRetriever` | ≥ 2, strictly decreasing `top_k` | cascade: first retrieves, the rest re-rank and trim | no | last child's | yes (`LAST`) |
| `ParallelRetriever` | ≥ 2 | merge of the ranked lists (`round_robin` / `interleave`) | no | Σ children's | no |
| `MMRRerankerRetriever` | exactly 1 | MMR diversity selection over the child's candidates | no | `top_k` | yes (`FIRST`) |
| `AgenticSingleRetriever` | exactly 1 | iteratively deepens one child under LLM sufficiency verdicts | yes | `max_chunks` | yes (`FIRST`) |
| `AgenticEnsembleRetriever` | ≥ 2 | LLM-chosen children, per-child incremental fetches | yes | `max_chunks` | no |
| `AgenticRerankerRetriever` | exactly 1 | one LLM selection of the best `top_k` candidates | yes | `top_k` | yes (`FIRST`) |

Two protocols exist and must not be conflated: the first three and the two
`Agentic*` multi-round retrievers all inherit `CompositeRetriever`, but only
`AgenticSingleRetriever`/`AgenticEnsembleRetriever` share the multi-round
`RetrievalPool` machinery; `AgenticRerankerRetriever` is a sibling with a single
child call and at most one model call.

---

## 1. The composite contract

### 1.1 What `CompositeRetriever` owns

`CompositeRetriever` (`composite_retriever.py`) is the Composite role of the GoF
Composite pattern: a `BaseRetriever` that also contains `BaseRetriever`s.

```python
class CompositeRetriever(BaseRetriever, ABC):
    REQUIRED_EXTRA_KWARGS: list = []
    CATEGORY = MultilingualString(
        en="Composite retrievers", es="Recuperadores compuestos",
        pt="Recuperadores compostos", de="Zusammengesetzte Retriever",
        zh="组合检索器",
    )
```

It owns exactly four things:

1. **Child construction and storage.** `__init__` pops `children` from the
   keyword arguments, validates that it is a list of `BaseRetriever` instances,
   stores it as `self._children`, and then delegates to
   `BaseRetriever.__init__` (which pops the retrieve-then-expand options and
   keeps the remaining keyword arguments in `self.params`).
2. **Child access.** `add(child)` appends, `remove(child)` removes (list
   semantics: `ValueError` if the child is absent), and `get_children()` returns
   a **new list** holding the same instances.
3. **Child teardown.** `close()` closes every child, in order, that exposes a
   callable `close`; a failing child is logged
   (`"Error closing %s child retriever %s."`, with `exc_info=True`) and does not
   prevent the remaining children or the base `close()` from running. The
   pipeline calls this at the end of the retrieval stage, so teardown never masks
   a retrieval failure.
4. **A negative statement about scoring.** `score_chunks` is abstract in
   practice: the base raises `NotImplementedError` with
   `"<Class> does not implement score_chunks. Concrete composite retrievers that
   support re-ranking must override this method."` A composite that averages
   incomparable child distances simply does not override it usefully; see
   `ParallelRetriever` in §3.6.

`CompositeRetriever` declares **no schema**. Every concrete class below brings
its own `SCHEMA`, and each declares `children` itself.

### 1.2 `children`, child construction, and where validation happens

`CompositeRetriever.__init__` enforces only two things:

| Condition | Exception and message |
| --- | --- |
| `children` not a `list` | `TypeError("'children' must be a list, got <type>")` |
| a non-empty list with a non-retriever element | `TypeError("All elements in 'children' must be BaseRetriever instances")` |

An **empty list is accepted** (the guard is `if children_data and not all(...)`),
and no subclass enforces a child count in `CompositeRetriever` itself. Counting
is done per class: `SequentialRetriever` validates `retrieval_top_k`, the agentic
single and reranker validate "exactly one child", and the rest rely on the
schema's `min_items`/`max_items`.

Child instances are produced by `RetrieverFactory._create_composite`
(`retrievers/retriever_factory.py`):

```python
children_configs = params.pop("children", [])
children_instances = [self.create(c["component"], c["params"]).model
                      for c in children_configs]
params["children"] = children_instances
params = resolve_component_params(model_class, params, self._registry)
model = model_class(**params)
```

Three properties of that snippet matter:

- Children are built **recursively**, in list order, before the parent exists.
- `resolve_component_params` replaces the `llm_model` and `prompt`
  `{component, params}` references with live instances for classes that declare
  `COMPONENT_PARAMS` (only the LLM-backed ones do). It is a no-op for the
  fixed-strategy composites.
- **The composite's own `SCHEMA` is never validated on this path.** The factory
  validates *unit* (leaf) schemas in `_create_unit`
  (`model_class.SCHEMA.model_validate(params)`), but `_create_composite` calls
  the constructor directly. `RetrieverSetupService._setup_composite` behaves the
  same way.

Consequences of that gap (all reachable in code):

| Configuration | Factory/setup behaviour | Failure point |
| --- | --- | --- |
| `ParallelRetriever(children=[])` | constructs; `total_k = 0` | returns `[]` forever |
| `SequentialRetriever` with 1 child | constructs (`_validate` returns early) | `IndexError` only if zero children |
| `MMRRerankerRetriever` with 3 children | constructs | extra children ignored; only `_children[0]` is used |
| `MMRRerankerRetriever(top_k=-3)` | constructs; the value is never range-checked in `__init__` | nonsense: a single MMR pick, or a negative-index slice in a fallback |
| `ParallelRetriever(merge_strategy="bogus")` | constructs? **no**: `MergeStrategy(...)` raises `ValueError` | constructor |
| `ParallelRetriever` without `merge_strategy` | **no**: `KeyError('merge_strategy')` | constructor |

Schema enforcement therefore lives in the API path:
`SessionValidationService._validate_component_params` walks every nested
`{component, params}` reference (children included) and calls
`SCHEMA.model_validate`, so `min_items=2`, `max_items=1`, `float_field(ge=0,
le=1)` and the enum are enforced there and answered with HTTP 400. Anything that
bypasses session validation (a plugin, a test, a direct factory call) bypasses
those bounds too.

For the three agentic classes, session creation/update additionally resolves
**schema placeholders into parameters** (`RetrieverEvaluationValidationService.
apply_defaults_recursive`, `services/RAG/retriever_evaluation_validation.py`):
`resolve_component_defaults()` turns each `placeholder` into a value, so an
agentic retriever persisted by the API carries explicit `max_iters`,
`max_chunks`, `prompt` and `llm_model`. The fixed-strategy composites get no such
treatment; their required fields must be sent by the client (the panel seeds
them from the placeholder).

### 1.3 `NON_PERSISTENT_PARAMS` and what it is for

`NON_PERSISTENT_PARAMS` is a class-level tuple of parameter names that act only
at query time. It is consumed by
`retrievers/persistence_signature.py`, which removes those keys (recursively,
for nested component references) before a configuration is used as an identity:
the dense/sparse natural key, the sparse artifact folder hash, the index-status
check and the cleanup matching.

| Class | `NON_PERSISTENT_PARAMS` |
| --- | --- |
| `CompositeRetriever` / `SequentialRetriever` | `("enable_retrieve_then_expand", "expand_window")` |
| `ParallelRetriever` | `+ ("merge_strategy",)` |
| `MMRRerankerRetriever` | `+ ("mmr_lambda", "top_k")` |
| `AgenticRetriever` (single/ensemble) | `+ ("max_iters", "max_chunks", "prompt", "llm_model", "function_call_max_trials")` |
| `AgenticRerankerRetriever` | `+ ("k1", "top_k", "prompt", "llm_model", "function_call_max_trials")` |

The comments above those tuples state the invariant: *"the children are the only
persisted state"* for the agentic family, and merging/selection "acts at query
time" for the fixed ones. Two practical consequences:

- Tuning `merge_strategy`, `mmr_lambda`, `top_k`, `max_iters`, `max_chunks`, the
  prompt, the judging LLM or the retry budget **never forces a re-index** and
  creates no new database rows.
- Reordering `children` **does** change identity, because lists keep their order
  in the signature (`persistence_signature` sorts mapping keys, never lists).

### 1.4 Bridge rows: composites are never cached as objects

`RetrieverSetupService` (`services/RAG/retriever_setup_service.py`) documents and
implements the rule:

> Composite retrievers are never cached in the DB. Their live object is always
> reconstructed fresh because it is lightweight to build (their children are
> individually cached). Their bridge row is reused when the same children are
> wired again in the same order, so a rebuild with an unchanged composite creates
> no new root.

Concretely, for a composite the setup service:

1. sets each child up **recursively** through `setup()`; this is where dense and
   sparse children hit their natural-key cache and their fitted artifacts;
2. builds the composite with `model_class(children=[...], **resolved_params)`;
3. calls `model.inject_infra(env_RAG_path, chunks, None, documents)`. Note the
   `persistence=None`, because a composite owns no fitted state;
4. does **not** call `init_model()` on the composite;
5. asks `RetrieverDBService.save_composite(class_name, pipeline_id,
   child_bridge_ids)` for a bridge row and stamps its id with `model.set_id(...)`.

`save_composite` first looks for an existing bridge with the same **class name,
pipeline and ordered child bridge ids**; only when none matches does it insert a
new `rag_retriever` row plus one `rag_retriever_child` row per child, recording
`child_order`. The consequences:

- Rebuilding the same composite every turn adds no rows.
- Changing only `merge_strategy`, `mmr_lambda`, `top_k`, `max_iters`,
  `max_chunks`, prompt or LLM reuses the same bridge row.
- Adding, removing or **reordering** children produces a different bridge; the
  previous one becomes stale and is what `CleanupService` later reclaims
  (composites are matched by the persistence signature of their ordered children;
  see [05-known-limitations.md](05-known-limitations.md) and
  [09-session-lifecycle-and-indexing.md](09-session-lifecycle-and-indexing.md)).
- `_trace_params` (the raw construction snapshot, stored by the factory before
  `children` is popped) is the only place where a composite's own parameter
  values survive construction, because the constructors `pop` them out of
  `self.params`. Trace representation rendering reads that snapshot.

### 1.5 What every composite returns

Every `retrieve()` returns `(chunks, trace)` and every composite guards its
children's returns with
`retrieval_contracts.unpack_retrieval_result`, which rejects anything that is not
a `(list, dict)` 2-tuple with
`RAGRetrieverError("retrieve() must return a (List[Chunk], Dict) tuple, got
...")`. The guard exists because a bare list of exactly two chunks would unpack
silently into `(chunks, trace)` and corrupt the trace; plugins included.

All composites also call `self._finalize_retrieval(...)` exactly once, on
their **final** output, so the retrieve-then-expand window is applied after merge
or selection, never per child. See [10-retrievers.md](10-retrievers.md) for the
window semantics.

---

## 2. `SequentialRetriever`

`sequential_retriever.py`: a cascade. The first child retrieves broadly; each
later child only **re-ranks and trims** the surviving set through
`score_chunks`. Class docstring: *"Each stage narrows the result set by requiring
strictly decreasing `top_k` values. The last child is the authoritative
scorer."*

### 2.1 Schema

```python
class SequentialRetrieverSchema(RetrievalExpansionSchema):
    children: schema_field(
        list_field(component_field(parent="BaseRetriever"), min_items=2),
        placeholder=[],
        description=MultilingualString(...),
    )  # type: ignore
```

Only `children` is added to the two inherited expansion options. The full field
table is in §11.1.

`SequentialRetriever` declares no `REPRESENTATION`, so the frontend caption falls
back to the component description.

### 2.2 The cascade invariant and its exact error

`__init__` runs `super().__init__(**kwargs)` and then `self._validate()`:

```python
children = getattr(self, "_children", [])
if len(children) < 2:
    return
children_k = [c.retrieval_top_k for c in children]
for i in range(1, len(children_k)):
    if children_k[i] >= children_k[i - 1]:
        raise CompositeValidationError(
            f"Cascade requires strictly decreasing top_k. "
            f"Child {i} top_k={children_k[i]} >= "
            f"child {i - 1} top_k={children_k[i - 1]}"
        )
```

`CompositeValidationError` is the alias exported by
`retrievers/exceptions.py` for `RAGRetrieverCompositeValidationError`.

Three properties worth knowing:

- The comparison uses the **child's** `retrieval_top_k`, not the declared
  `top_k`. For a `ParallelRetriever` child that is the sum of its own children;
  for an `MMRRerankerRetriever` it is its `top_k`; for an agentic child it is
  `max_chunks`. Cascade arithmetic is therefore defined over *output sizes*, not
  over a shared parameter.
- A child whose class never implemented `retrieval_top_k` raises
  `NotImplementedError` from the base property, straight out of the constructor.
- `add()`/`remove()` do **not** re-run `_validate`, so the invariant can be
  broken after construction. With fewer than two children the cascade silently
  degenerates into single-child delegation.

### 2.3 Why it requires `Chunk.id`

The first child's chunks are passed to later stages as **chunk ids**, so every
chunk must carry the persisted ordinal assigned by
`ChunkingService.read_chunks`. A chunk with `id is None` (an unpersisted corpus
built in a test or by a plugin) aborts immediately:

```
RAGRetrieverError: Chunk with None id encountered in SequentialRetriever.
Chunks must be persisted before sequential retrieval.
```

That is why a sequential cascade only works against an indexed corpus, unlike
`ParallelRetriever`, which never looks at `Chunk.id`.

### 2.4 Retrieval flow

```text
retrieve(query, **kwargs):
    first = self._children[0]
    results, first_node = unpack_retrieval_result(first.retrieve(query, **kwargs))
    for chunk in results:
        if chunk.id is None: raise RAGRetrieverError(<None-id message>)
    for child in self._children[1:]:
        chunk_ids = [c.id for c in results]
        scored = child.score_chunks(chunk_ids, query)          # ascending distance
        scored = scored[: child.retrieval_top_k]               # positional trim
        id_to_chunk = {c.id: c for c in results}               # rebuilt per stage
        results = [id_to_chunk[cid] for cid, _ in scored]
    results = self._finalize_retrieval(results)
    return results, retriever_trace(self, results, children=[first_node])
```

- `**kwargs` (for example a `top_k` hint from an agentic parent) is forwarded
  **only to the first child**. Re-rank stages receive `(chunk_ids, query)`.
- Each stage's output order is exactly the order of `scored`, so the final order
  is the **last** child's ranking of the survivors.
- Trimming is positional (`scored[:k]`), which is "best k" only because
  `score_chunks` is contracted to return ascending distance. A scorer that
  returns unsorted tuples, or that returns ids outside `chunk_ids`, produces a
  wrong order or a `KeyError` from `id_to_chunk[cid]`.
- No deduplication happens here. Identity is `Chunk.id`; two chunks with the same
  `(document_id, document_position)` but different ids would both survive.
- If the first child returns nothing, every later stage scores an empty list and
  the cascade returns `[]` without error. If a stage scores nothing usable, the
  cascade is emptied permanently.

### 2.5 `SCORING_CHILD = ScoringChild.LAST`

`SequentialRetriever` inherits `ChunkScorer` and declares `SCORING_CHILD =
ScoringChild.LAST`, because the last stage produces the final ranking. Therefore:

- `score_chunks(chunk_ids, query)` simply returns
  `self._children[-1].score_chunks(...)` (or `[]` with no children).
- When a sequential retriever is selected as the query-transformation
  **reranker**, `ChunkScorer.rerank_chunks` orders the merged pool with that last
  child's distances and truncates to `retrieval_top_k`, which is the last child's
  `top_k`.
- The reranker validator follows this chain through the nested references and
  rejects a sequential reranker whose last child cannot score (for example a
  `ParallelRetriever`), see [05-known-limitations.md](05-known-limitations.md)
  and [12-query-transformation.md](12-query-transformation.md).

### 2.6 Trace

`children` holds **exactly one node, the first child's**, because only the
first child retrieves. The re-rank stages call `score_chunks`, which produces no
trace node. The comment in `retrieve` says so explicitly.

```json
{
  "name": "SequentialRetriever",
  "chunks": ["12_3", "7_0"],
  "description": {"en": "Queries multiple retrievers in sequence, ..."},
  "schema_summary": {"class": "SequentialRetriever", "params": {},
                     "children": [{"class": "BM25Retriever", "params": {...}},
                                  {"class": "DenseEmbeddingRetriever", "params": {...}}]},
  "children": [ { "name": "BM25Retriever", "chunks": [...], "...": "..." } ]
}
```

The frontend renders this as a purple card with the first-stage subtree
([19-frontend-documents-and-trace.md §2.7](19-frontend-documents-and-trace.md)).

### 2.7 When a cascade is the right tool

Use it when the expensive stage should only ever see the cheap stage's output:
keyword recall followed by a dense or cross-encoder re-rank, or a broad
retriever followed by a model-based scorer. The trade-off is structural: **only
the first child's recall can reach the answer**, so the first stage must be the
permissive one, and each later stage must have a strictly smaller
`retrieval_top_k`. If you need to *merge independent* candidate sets rather than
narrow one, use `ParallelRetriever`; if you need diversity rather than a better
ranking, use `MMRRerankerRetriever`.

---

## 3. `ParallelRetriever`

`parallel_retriever.py`: fan-out over N children and merge of their ranked
lists. It is the component behind the default "hybrid" retriever
(`RAG_defaults.default_hybrid_retriever()`): a `ParallelRetriever` with
`merge_strategy="round_robin"` over a BM25 child and a dense child, with the
budget split `ceil(top_k/2)` / `floor(top_k/2)`.

### 3.1 Schema

```python
class ParallelRetrieverSchema(RetrievalExpansionSchema):
    children: list_field(component_field(parent="BaseRetriever"), min_items=2)
    merge_strategy: enum_field(enum=[s.value for s in MergeStrategy])
```

- `children` placeholder is `[]`; the schema requires at least two.
- `merge_strategy` has **no default**; its placeholder is `"round_robin"`, and
  the allowed values are `"round_robin"` and `"interleave"`. The description
  (English and Spanish only) reads: *"'round_robin': alternates results from
  each retriever. 'interleave': merges preserving internal order."*

`REPRESENTATION` is `"merge {merge_strategy}"` in all five languages, so a trace
caption reads `merge round_robin`.

### 3.2 "Parallel" is a semantic label

The module name, the display name and the description all say "parallel", but
the implementation is an ordered loop:

```python
for child in self._children:
    child_chunks, child_node = unpack_retrieval_result(child.retrieve(query, **kwargs))
```

There are no threads, no executor and no `asyncio`. The word describes *queries
that are independent of each other*, not concurrency. A caller measuring latency
should assume the sum of the children's retrieval times, in child order.

Unlike `SequentialRetriever`, `**kwargs` is forwarded to **every** child and
`Chunk.id` is never read.

### 3.3 Merge and dedupe

Both strategies dedupe by `(document_id, document_position)`
(`_chunk_key`). A repeated key is skipped: the first chunk seen wins.

After merging, `ParallelRetriever` returns its chunks through
`_finalize_retrieval` like every other retriever. That step runs
`collapse_overlapping_chunks`, which merges any chunks whose covered positions
overlap (a unit covers its `source_positions` range, a stored chunk its own
position) into one unit rebuilt from the corpus. It runs whether or not expansion
is enabled, so units that different children expanded with different anchors
never reach the output with repeated text. Expansion (if enabled) is applied next,
followed by one more collapse. The collapse needs the chunk store only when it
actually has to merge, and then raises `RAGRetrieverError` if the store is
missing or a chunk is not in it.

`round_robin` interleaves by rank: the first result of every child, then the
second of every child, and so on:

```text
children: A = [a0, a1, a2]
          B = [b0, b1]
result  : a0, b0, a1, b1, a2
```

`interleave` concatenates whole lists in child order:

```text
result  : a0, a1, a2, b0, b1
```

Shared properties of both:

- The surviving slot keeps the position of its **first** appearance; a later,
  wider chunk replaces the object, not the rank.
- The loop stops as soon as the merged list reaches `total_k`, in the middle of a
  round-robin pass if necessary.
- Because dedupe collapses keys, the result may be shorter than `total_k`.
- Empty children are tolerated (`if i < len(child_results)`), and an all-empty
  input merges to `[]`.

### 3.4 `total_k = Σ child.retrieval_top_k`

`retrieval_top_k` for a parallel retriever is the **sum** of its children's
output sizes, and `retrieve` recomputes the same sum as `total_k` for the merge
cap. So the parallel retriever can return up to the sum even though each child
still honours its own `top_k`. Nothing here truncates to a single configured
number: the pipeline passes every returned chunk to the prompt (subject to the
context budget), an agentic parent asks the parallel retriever for a size it may
ignore, and a reranker downstream decides what survives.

With the default hybrid recipe and `top_k=10`, each child is configured with `5`
and the hybrid can return up to `10` chunks.

### 3.5 `MergeStrategy`

`MergeStrategy` (`retrievers/enums.py`) is a `str` enum:

```python
class MergeStrategy(str, Enum):
    ROUND_ROBIN = "round_robin"
    INTERLEAVE = "interleave"
```

The constructor coerces and removes the raw value:
`self.merge_strategy = MergeStrategy(self.params.pop("merge_strategy"))`. A
missing key raises `KeyError('merge_strategy')`; an unknown value raises the
`Enum` `ValueError`. Keeping the enum (not the string) is why the class can
compare with `MergeStrategy.ROUND_ROBIN` and why the reorder decision is
exhaustive: the `else` branch *is* `interleave`.

### 3.6 `score_chunks` and why `ParallelRetriever` is not a `ChunkScorer`

```text
score_chunks(chunk_ids, query):
    if not chunk_ids or not self._children: return []
    accumulator = {cid: [] for cid in chunk_ids}
    for child in self._children:
        for cid, distance in child.score_chunks(chunk_ids, query):
            accumulator[cid].append(distance)
    merged = [(cid, mean(dists)) for cid, dists in accumulator.items() if dists]
    merged.sort(key=distances)                 # ascending, stable
    return merged
```

The fusion is an **unweighted arithmetic mean of the children's distances** per
chunk id; chunks no child scored are omitted.

`ParallelRetriever` deliberately does **not** inherit `ChunkScorer`. The reason
is written in `retrievers/capabilities.py`: a retriever that fuses several
children by averaging their scores "is not a scorer: each child may score a
different subset of the candidates, so the averages are not comparable and a
chunk no child scored has no score at all. Such a retriever does not inherit
this interface." The practical effects:

- it never appears in a `component_field(parent="ChunkScorer")` picker, so it
  cannot be chosen as the query-transformation reranker;
- `SequentialRetriever` can still call its `score_chunks` (the method exists),
  but a sequential reranker ending in a parallel child is rejected by the
  reranker validator.

### 3.7 Trace

`children` holds one node per child, in configuration order; `chunks` are the
merged refs in merge order.

```json
{
  "name": "ParallelRetriever",
  "chunks": ["12_3", "7_0", "3_15"],
  "representation": {"en": "merge round_robin", "...": "..."},
  "schema_summary": {"class": "ParallelRetriever",
                     "params": {"merge_strategy": "round_robin"},
                     "children": [{"class": "BM25Retriever", "params": {...}},
                                  {"class": "DenseEmbeddingRetriever", "params": {...}}]},
  "children": [ {"name": "BM25Retriever", "chunks": [...]},
                {"name": "DenseEmbeddingRetriever", "chunks": [...]} ]
}
```

---

## 4. `MMRRerankerRetriever`

`mmr_reranker_retriever.py`: Maximum Marginal Relevance over one child's
candidates. It trades relevance for diversity: the child decides the candidate
set (its own `top_k`), the reranker picks `top_k` of them.

### 4.1 Schema

```python
class MMRRerankerRetrieverSchema(RetrievalExpansionSchema):
    mmr_lambda: float_field(ge=0.0, le=1.0)          # placeholder 0.5
    top_k:      int_field(gt=0)                       # placeholder 5
    children:   list_field(component_field(parent="BaseRetriever"),
                           min_items=1, max_items=1)  # placeholder []
```

`mmr_lambda` and `top_k` have **no constructor defaults**:
`self.mmr_lambda = self.params.pop("mmr_lambda")` and
`self._top_k = self.params.pop("top_k")` raise `KeyError` when absent, and no
range check is repeated in `__init__`; the pydantic bounds are the only
enforcement, and the factory path skips schema validation for composites. The
description is the contract: *"Trade-off between relevance (1.0) and diversity
(0.0)"* and *"Final number of chunks to select. The candidate set size is
determined by the child retriever's own top_k."*

`REPRESENTATION` is `"MMR λ {mmr_lambda} · top-k {top_k}"`; `top_k` resolves from
the private `_top_k` through `BaseRetriever._resolve_first_segment`'s
`_<segment>` fallback.

Note the deliberate contrast with `AgenticRerankerRetriever`: MMR does **not**
validate that it has exactly one child (`max_items=1` is schema-only) and never
passes a size hint to the child.

### 4.2 The exact formula

For candidate `c`, with already-selected set `S`:

```
score(c) = λ · relevance(c) − (1 − λ) · max_{s ∈ S} cosine(c, s)
relevance(c) = 1 − distance(c)
```

- `distance(c)` is the child's `score_chunks` distance, assumed ascending (lower
  is better). `1 − distance` turns it into a relevance.
- `cosine(c, s)` is `sklearn.metrics.pairwise.cosine_similarity` over the child's
  `get_chunk_vectors` rows.
- The first pick ignores similarity entirely: `argmax(relevance)`.
- The loop then picks the candidate maximising the score, until `top_k` items are
  selected or candidates run out (`np.argmax` ties go to the earliest index, so
  ties follow the child's candidate order).

### 4.3 Retrieval flow

```text
retrieve(query, **kwargs):                 # kwargs are ignored, not forwarded
    child = self._children[0]
    candidates, child_node = unpack_retrieval_result(child.retrieve(query))

    if len(candidates) <= self._top_k:                         # nothing to do
        return expansion(candidates), trace(children=[child_node])

    scored = child.score_chunks([c.id for c in candidates], query)
    id_to_dist = dict(scored)
    ordered = [c for c in candidates if c.id in id_to_dist]     # child order kept
    if len(ordered) <= self._top_k:                             # fallback 1
        return expansion(ordered[:self._top_k]), trace(...)

    relevance = [1.0 - id_to_dist[c.id] for c in ordered]
    try:
        vectors = child.get_chunk_vectors([c.id for c in ordered])
    except (ValueError, RAGRetrieverError):                     # fallback 2
        return expansion(ordered[:self._top_k]), trace(...)

    if len(vectors) != len(ordered):                            # fallback 3
        log.warning("MMRRerankerRetriever: vector count (%d) != ordered chunk "
                    "count (%d). Falling back to top-k without MMR.", ...)
        return expansion(ordered[:self._top_k]), trace(...)

    pairwise = cosine_similarity(vectors)
    results = [ordered[i] for i in self._mmr_select(relevance, pairwise)]
    return expansion(results), trace(children=[child_node])
```

Properties:

- **Candidate order** is the child's order, filtered to the ids the child could
  score; it is *not* re-sorted by distance. `relevance` is computed per candidate
  and MMR alone decides order.
- **Output order** is selection order (most relevant first, then descending MMR
  score), not the child's order.
- **No `top_k` hint** is passed to the child: `child.retrieve(query)` only.
  Contrast `AgenticRerankerRetriever`, which passes `top_k=k1`.
- Chunks with `id is None` disappear from `ordered`, so a candidate set larger
  than `top_k` whose chunks have no ids silently yields `[]`.

### 4.4 The three silent fallbacks

All three return "the child's first `top_k` candidates, in child order" and
never raise:

| # | Trigger | Why it can happen |
| --- | --- | --- |
| 1 | `len(ordered) <= top_k` after filtering to scored candidates | the child scored fewer chunks than it returned, or ids were `None` |
| 2 | `child.get_chunk_vectors(...)` raises `ValueError` or `RAGRetrieverError` | dense: "Similarity matrix not initialized" or "None of the provided chunk_ids … were found" |
| 3 | `len(vectors) != len(ordered)` | the child returns only the rows it holds, so a partial id space yields fewer vectors |

The early `len(candidates) <= top_k` return is not a fallback; it is the
"nothing to select" path and is documented as such.

### 4.5 `get_chunk_vectors` and the uncaught `AttributeError`

`get_chunk_vectors(List[int]) -> np.ndarray` exists on the in-tree retrievers
that hold an index: `DenseEmbeddingRetriever`, `BM25Retriever`, `TFIDFRetriever`
and `SentenceTransformerCrossEncoderRetriever`. It does **not** exist on
`ParallelRetriever`, `SequentialRetriever`, `MMRRerankerRetriever` or any
`Agentic*` retriever.

The schema accepts **any** `BaseRetriever` as the child, but the code only
catches `ValueError` and `RAGRetrieverError`. Configuring MMR over a composite
child therefore raises an **uncaught `AttributeError`** at query time, unless
the candidate set is small enough (`len(candidates) <= top_k`) or the ids were
filtered out, in which case the fallbacks hide it. This is a real sharp edge, not
a designed behaviour: there is no message and no trace entry for it.

### 4.6 `SCORING_CHILD = ScoringChild.FIRST` and scoring

MMR inherits `ChunkScorer` and reports the single child's scores:

- `SCORING_CHILD = ScoringChild.FIRST` (the only child).
- `score_chunks` returns `self._children[0].score_chunks(chunk_ids, query)`
  unchanged.
- `retrieval_top_k` returns `top_k` (the final selection size, not the candidate
  size), so `ChunkScorer.rerank_chunks` truncates to `top_k`.

### 4.7 Trace

```json
{
  "name": "MMRRerankerRetriever",
  "chunks": ["12_3", "7_0", "3_15"],
  "representation": {"en": "MMR λ 0.5 · top-k 5", "...": "..."},
  "schema_summary": {"class": "MMRRerankerRetriever",
                     "params": {"mmr_lambda": 0.5, "top_k": 5},
                     "children": [ { "class": "DenseEmbeddingRetriever", "...": "..." } ]},
  "children": [ { "name": "DenseEmbeddingRetriever", "chunks": [...] } ]
}
```

No scores and no selection metadata are recorded; the chosen order is only
visible in `chunks`.

### 4.8 Cost

`cosine_similarity` on `n` candidates costs O(n²·d) time and O(n²) memory, and
the greedy loop adds O(top_k²·n). With `n` bounded by the child's `top_k` this is
small, but a child configured with `top_k=500` allocates a 500×500 float64
matrix (about 2 MB) on every query.

---

## 5. The agentic family

### 5.1 Hierarchy

```text
CompositeRetriever
├── AgenticRetriever (ABC)                 agentic_retriever.py
│   ├── AgenticSingleRetriever  (+ ChunkScorer)
│   └── AgenticEnsembleRetriever
└── AgenticRerankerRetriever    (+ ChunkScorer)   agentic_reranker_retriever.py
```

`AgenticRetriever` is the shared base for the two **pool-based, multi-round**
retrievers. It provides: parameter construction/validation, the child delegation
contract, pool merge/cap rules, prompt rendering + LLM call + verdict parsing
(via `RetrievalEvaluator`), progress reporting and trace assembly. It implements
neither `retrieve` nor `score_chunks`.

`AgenticRerankerRetriever` is a **sibling**, not a subclass: no `max_iters`, no
`max_chunks`, no pool, no multi-round loop, its own `FilterEvaluator`.

All three declare `CATEGORY = LLM_RETRIEVER_CATEGORY`
(`agentic_retriever_support.py`, "LLM retrievers") so the picker groups them
as one family.

### 5.2 The two protocols

| | Single / Ensemble | Reranker |
| --- | --- | --- |
| Question | "is this pool **sufficient**?" | "which `top_k` of these candidates are **best**?" |
| Function | `evaluate_agentic_retrieval` | `select_best_chunks` |
| Result type | `RetrievalVerdict` (`evaluation_output.py`) | `ChunkSelection` (`filter_selection.py`) |
| Evaluator | `RetrievalEvaluator` | `FilterEvaluator` |
| Rounds | 1..`max_iters` retrieval rounds | one child call, ≤ 1 model call |
| Bookkeeping | `RetrievalPool` + per-child identity sets | flat deduplicated candidate list |
| Trace extras | `children`, `rounds` | `children`, `selection` |

### 5.3 Evaluation LLM and prompt

The judging model is a parameter **of the retriever**, not of the pipeline. It is
a `TextToTextGenerationTaskModel` reference (`llm_model`) that must report
`supports_function_calling()`; the default recipe is `Qwen3_8B` with the shared
RAG sampling parameters (`max_tokens=300`, `temperature=0.1`, `context_window=10000`).

The prompt is a component reference too:

| Retriever | `prompt` parent | Default |
| --- | --- | --- |
| Single / Ensemble | `AgenticRetrieverPrompt` | `DefaultAgenticRetrieverPrompt` |
| Reranker | `AgenticRerankerPrompt` (`EVALUATION_PROMPT_BASE`) | `DefaultAgenticRerankerPrompt` |

`RetrieverFactory.resolve_component_params` instantiates both references before
construction and type-checks the family, raising a
`RAGRetrieverEvaluationError` for the wrong one. In production the nested LLM is
resolved through `RetrievalLLMService` as a `LazyLLM`: its configuration is
validated during assembly, its weights load on first use, and
`retriever.close()` releases them. See
[02-backend-architecture.md](02-backend-architecture.md#lazy-llms-and-per-stage-release)
and [16-jobs-and-model-lifecycle.md](16-jobs-and-model-lifecycle.md).

Neither `prompt` nor `llm_model` has an implicit default in the constructor:
`pop_required` raises
`RAGRetrieverMissingParameterError("'<key>' is required to build an <label>; no
default is assumed.")`. The API fills the schema placeholder before that.

### 5.4 The function-calling route

Both evaluators delegate the model protocol to
`LLMRouteRunner` (`composite/llm_route_runner.py`):

1. Gate: `llm_model.supports_function_calling()` must be true, otherwise
   `RAGRetrieverEvaluationError` ("… does not support function calling; the
   LLM-backed retrievers require a model with function calling support.").
2. Build the spec **once** per call: `{"name": EXPECTED_FUNCTION,
   "description": FUNCTION_DESCRIPTION, "parameters": FUNCTION_PARAMETERS}`.
   A missing part raises instead of burning retries.
3. Per attempt: `messages = [{"role": "user", "content": <rendered prompt>}]` and
   `generate_function_call(messages=messages, functions=[spec])`.
4. Validate the reply shape: it must be a `FunctionCallResult` with a non-empty
   `name` equal to the expected function, then parse `result.arguments`.
5. Retry only `RAGRetrieverEvaluationError`, up to `function_call_max_trials`
   attempts including the first. On a retry the previous error's first line (≤
   300 chars) is appended to the same user message:
   `"…\n\nYour previous decision was rejected: <feedback>. Correct it and call
   the function again."`.
6. `NotImplementedError` from the backend (a model that claims support but does
   not implement `generate_function_call`) is a configuration error and is
   **never retried**. Any exception that is not a `RAGRetrieverEvaluationError`
   propagates immediately.

`function_call_max_trials` defaults to `DEFAULT_FUNCTION_CALL_MAX_TRIALS = 3` and
is capped by `MAX_FUNCTION_CALL_TRIALS = 10`; the schema uses
`int_field(ge=1, le=10, strict=True)` and the constructor repeats the check with
`pop_positive_int(..., maximum=10)`.

There is no text-parsing fallback route: the route is function calling, or the
turn fails. Queries-only transformation, by contrast, does have a text fallback;
see [12-query-transformation.md](12-query-transformation.md).

### 5.5 Budgets

| Parameter | Meaning | Default (placeholder) | Range |
| --- | --- | --- | --- |
| `max_iters` | maximum number of retrieval rounds | 3 | `> 0`, no upper bound |
| `max_chunks` | cap on the accumulated pool, and `retrieval_top_k` | 10 | `> 0`, no upper bound |
| `function_call_max_trials` | model attempts per evaluation, first included | 3 | 1..10 |

LLM-call arithmetic with defaults:

| Retriever | Successful path | Worst case |
| --- | --- | --- |
| Single | ≤ 2 evaluations + ≤ 3 child calls | 2 × 3 = 6 model attempts |
| Ensemble | 1 planning + ≤ 2 judgements + ≤ 3 consultation waves | 3 × 3 = 9 model attempts |
| Reranker | 1 child call + 0 or 1 model call | 3 model attempts |

`max_iters = 1` is legal and degrades the single retriever to plain delegation:
zero evaluations are made because the only round is never judged.

### 5.6 The pool

`RetrievalPool` (`composite/retrieval_pool.py`) is the in-memory accumulator
shared by the two multi-round retrievers. Its identity is the module-level
`chunk_key(chunk) = (chunk.document_id, chunk.document_position)`.

```text
pool = RetrievalPool(max_chunks, context)
pool.add(chunks)                     # first instance per identity wins
drops = pool.discard(mapping)        # exclude, clears a previous request
drops = pool.request(mapping)        # include (pool first, then corpus), clears a discard
pool.materialize()                   # requested (newest batch first) + the rest
pool.clone()                         # transactional copy for a verdict attempt
pool.size()                          # len(materialize())
pool.discarded_count()               # tracked identities currently discarded
```

- `request` resolves a position from the pool first, then from the
  `RetrievalContext` corpus; an unknown position produces a drop message instead
  of mutating the pool.
- `materialize()` orders **newest requested batch first**, then every remaining
  non-requested, non-discarded chunk in first-seen order, truncated to
  `max_chunks`. Requested chunks therefore outrank older plain chunks.
- "Last action wins": `request` removes a previous discard of the same identity,
  `discard` removes a previous request.
- `request` remembers a chunk it had never seen, so a model can inject a corpus
  chunk no retriever returned.
- `add` keeps the **first** instance of an identity, so a later expanded window with the same anchor is
  discarded.

The pool is pure and in-memory; it never persists anything.

---

## 6. The verdict contract

### 6.1 Function `evaluate_agentic_retrieval`

Single and ensemble declare the same function name and the same JSON schema; only
the prose differs (`call_retrievers` keys are "only 1" for the single retriever,
"1 to the number of retrievers" for the ensemble).

```json
{
  "type": "object",
  "properties": {
    "sufficient": {"type": "boolean"},
    "call_retrievers": {"type": "object",
                        "additionalProperties": {"type": "integer", "minimum": 1}},
    "request_specific_chunks": {"type": "object",
                                "additionalProperties": {"type": "array",
                                                         "items": {"type": "integer", "minimum": 0}}},
    "discard_specific_chunks": {"type": "object",
                                "additionalProperties": {"type": "array",
                                                         "items": {"type": "integer", "minimum": 0}}},
    "message": {"type": "string"},
    "justification": {"type": "string"}
  },
  "required": ["sufficient"]
}
```

| Key | Required | Meaning |
| --- | --- | --- |
| `sufficient` | yes | `true` = the current pool answers the query; omit all actions |
| `call_retrievers` | no | `{1-based retriever index: number of **additional** chunks}` |
| `request_specific_chunks` | no | `{document id: [zero-based chunk positions]}` to add |
| `discard_specific_chunks` | no | same shape, to remove |
| `message` | no | one short user-facing sentence |
| `justification` | no | one short rationale |

The keys are the constants in `retrievers/retrieval_contracts.py`
(`SUFFICIENT_KEY`, `CALL_RETRIEVERS_KEY`, `REQUEST_CHUNKS_KEY`, `DISCARD_KEY`) and
`RAG_constants.RAG_PROGRESS_MESSAGE_KEY`/`RAG_PROGRESS_JUSTIFICATION_KEY`.

### 6.2 Additional-chunk semantics

`call_retrievers` values are **relative**, never absolute sizes. The module
docstring of `evaluation_output.py` states it: a value is "the number of
*additional* chunks to fetch from that retriever in the next round, never an
absolute target size: the retriever adds it to the identities the child already
contributed and enforces the pool cap itself. The parser therefore only requires
each value to be a positive integer."

This is why the parser does not compare the value with `max_chunks`; clamping
happens in `plan_incremental_fetch` (§7.2). Sessions created before this
definition keep their stored prompt template and may still ask for absolute
sizes; the retriever still interprets them as additions (see
[05-known-limitations.md](05-known-limitations.md)).

### 6.3 Validation chain

Parsing (`evaluation_output.py` + `structured_output.py`):

1. Mapping payloads are validated directly; strings are parsed tolerantly
   (markdown fences stripped, substring from the first `{` to the last `}`),
   then `json.loads`.
2. `sufficient` must be present and a real `bool`.
3. `call_retrievers` keys coerce like integers ≥ 1 (digit strings accepted),
   duplicate indices are rejected, and values must be **real ints** ≥ 1:
   `{"1": "3"}` is rejected, `{"1": 3}` is accepted.
4. Chunk maps: document ids are ints ≥ 0 (digit strings accepted), values must be
   lists, positions must be ints ≥ 0 (digit strings *not* accepted), repeated
   positions are de-duplicated (documented as "not a semantic failure"), and
   documents left without positions are dropped.
5. A chunk listed in both request and discard of one verdict rejects the whole
   verdict.
6. An insufficient verdict with no usable action rejects the verdict.
7. Narrative fields are lenient: a non-string value degrades to `""`.

Reality checks in `RetrievalEvaluator._finalize_verdict`:

- every `call_retrievers` index must be in `1..len(children)`;
- every requested/discarded position must be in the materialized pool, or
  resolve from the `RetrievalContext` corpus when corpus knowledge exists (with a
  warning when it does not);
- a sufficient verdict over an empty pool is rejected;
- an insufficient verdict with no action is rejected again (without the
  preview);
- `dropped_operations` is reset to `()`; any invalid operation rejects the
  whole verdict, so nothing is ever "dropped" while parsing.

Ensemble planning adds `require_planning_calls`: the verdict must be insufficient
and must carry at least one valid retriever call.

### 6.4 Transactional application to `pool.clone()`

A verdict is never applied to the live pool. `AgenticRetriever.
_prepare_insufficient_verdict` runs inside the retry loop (as the evaluator's
`apply_verdict` callback):

```text
candidate = pool.clone()
drops = candidate.discard(verdict.discard_specific_chunks)   # discards first
drops += candidate.request(verdict.request_specific_chunks)   # requests second
if drops: raise RAGRetrieverEvaluationError("Invalid chunk references in the decision: …")
if verdict.call_retrievers and candidate.size() >= max_chunks:
    raise _NoCapacityForRetrieverCallError(<capacity message>, fallback)
for each requested (doc, pos) not in candidate.materialized_keys():
    raise RAGRetrieverEvaluationError(
        "The decision requests more chunks than the maximum pool capacity (…); "
        "requested chunk <doc>_<pos> does not fit.")
if candidate.size() == 0 and no calls and no requests:
    raise RAGRetrieverEvaluationError(
        "The decision leaves the pool empty and requests no retriever or chunk.")
return candidate
```

- The order (discard then request) is what implements "last action wins" for a
  chunk that moves between the two sets *across* rounds.
- The candidate is adopted only after the whole attempt succeeds; a rejected
  attempt leaves the real pool untouched.
- `candidate.size()` is the materialized, capped size, so "full" means literally
  `max_chunks` chunks already materialize.

### 6.5 Retry with feedback

Because `apply_verdict` runs inside `LLMRouteRunner`'s retry loop, a decision that
parses but cannot be applied is retried with its own error text as the feedback.
Typical feedback strings the model sees:

```
Invalid retriever index in the decision: retriever index 3 is out of range for
2 configured retriever(s); indices are 1-based.
The decision leaves no capacity to consult the requested retrievers: the pool
already holds 10 of 10 chunks.
An insufficient verdict must perform at least one action with at least one valid
operation: 'call_retrievers', 'request_specific_chunks' or
'discard_specific_chunks'.
```

After `function_call_max_trials` failures the **last** error is raised out of
`retrieve()`; the turn fails. There is no silent fallback for an unusable
verdict.

### 6.6 Capacity recovery and `dropped_operations`

A decision that asks for retrievers while the pool is already full is rejected
with `_NoCapacityForRetrieverCallError` (a `RAGRetrieverEvaluationError`
subclass). It also carries a fallback: the same verdict with `call_retrievers`
emptied, provided the rest of the decision (requests/discards and the cap) is
still valid.

If **every** attempt of a round ends that way, `_evaluate_with_pool` catches the
error, logs
`"<Class>: every evaluation attempt asked for retrievers with a full pool;
continuing without the retriever call. <error>"`, and adopts the fallback instead
of failing the answer. The dropped call is recorded in the round's
`dropped_operations` as
`"call_retrievers {1: 4} dropped: <reason>"`.

`require_retriever_call=True` (ensemble planning) disables this recovery: planning
must call a retriever, so it fails instead.

The only other silent recoveries in the family are the lenient narrative fields.

### 6.7 The loop at a glance

```mermaid
flowchart TD
    A[retrieve] --> B[delegate to child / children]
    B --> C{last round?}
    C -- yes --> H[materialize, expand, trace]
    C -- no --> D[render prompt]
    D --> E[generate_function_call]
    E --> F{parses and validates?}
    F -- no --> G[retry with feedback<br/>up to function_call_max_trials]
    G --> D
    F -- yes --> I{sufficient?}
    I -- yes --> H
    I -- no --> J[apply verdict to pool.clone]
    J --> K[adopt clone, plan next fetch]
    K --> B
```

---

## 7. `AgenticSingleRetriever`

`agentic_single_retriever.py`: one child, deepened under verdicts. The module
docstring adds the design detail that the retriever is **blind** to its child's
identity: "the prompt never names the child beyond the generic request, it just
asks for more chunks."

### 7.1 Schema

| Field | Declaration | Seed | Range |
| --- | --- | --- | --- |
| `children` | `list_field(component_field(parent="BaseRetriever"), min_items=1, max_items=1)` | `[default_hybrid_retriever()]` | exactly 1 (constructor too) |
| `max_chunks` | `int_field(gt=0)` | `10` | > 0 |
| `max_iters` | `int_field(gt=0)` | `3` | > 0 |
| `function_call_max_trials` | `int_field(ge=1, le=10, strict=True)` | `3` (field default) | 1..10 |
| `prompt` | `component_field(parent="AgenticRetrieverPrompt")` | `DefaultAgenticRetrieverPrompt` | family-checked |
| `llm_model` | `component_field(parent="TextToTextGenerationTaskModel")` | `Qwen3_8B` + RAG params | function calling required |

The constructor rejects a child count other than one:

```
RAGRetrieverCompositeValidationError:
AgenticSingleRetriever requires exactly one child retriever, got N.
```

### 7.2 The round loop

```text
child = self._children[0]
context = RetrievalContext.from_retriever(self)
pool = RetrievalPool(self.max_chunks, context)
child_nodes, rounds = [], []
contributed = set()                 # identities this child has contributed
pending_fetch = None
should_delegate = True

for round_index in range(self.max_iters):
    delegating = should_delegate and pool.size() < self.max_chunks
    entry = _build_entry(child, round_index, pending_fetch, delegating)
    if delegating:
        _delegate_round(child, query, pool, pending_fetch, contributed, entry, child_nodes)
    elif should_delegate:
        should_delegate = False     # pool full: stop delegating, keep judging
        pending_fetch = None
    rounds.append(entry)

    if round_index == self.max_iters - 1:
        break                       # the final round is never judged

    verdict, prepared = _evaluate_with_pool(
        query, pool, context,
        round_number=round_index + 1,
        max_rounds=max(self.max_iters - 1, 1))
    _record_verdict(entry, verdict)
    if verdict.sufficient:
        _emit_verdict(entry, verdict); break
    if prepared is None:
        raise RAGRetrieverEvaluationError(
            "An insufficient verdict did not produce an applied pool.")
    pool = prepared
    _emit_verdict(entry, verdict)
    pending_fetch, should_delegate = _next_round_state(verdict, pool, contributed)

pool_chunks = self._finalize_retrieval(pool.materialize())
return pool_chunks, self._build_trace(pool_chunks, child_nodes, rounds)
```

Ordering facts:

- Round 1 always delegates with **no** size hint (`top_k=None`), so the child's
  own configuration drives.
- The judgement happens **after** that round's fetch, on the freshly grown pool.
- There are at most `max_iters - 1` model calls. `max_rounds` passed to the
  prompt is `max(max_iters - 1, 1)`, a guard so a one-round configuration never
  advertises "round 1 of 0".
- A full pool does not end the loop: it only stops delegation, because
  request/discard actions on later rounds can still change the pool's
  composition. The comment in the source says exactly that.
- The round entry is appended to `rounds` before the verdict is written into it;
  both refer to the same dict, so the mutation is visible.

### 7.3 `plan_incremental_fetch` and the `IncrementalFetch` plan

```python
additional = max(min(requested, call_limit - fetched), 0)
return IncrementalFetch(top_k=fetched + additional, additional=additional)
```

`fetched` is the number of identities the child has already contributed (not the
pool size), `requested` is the model's additional count, and `call_limit` is what
the pool can still use:

```python
call_limit = self.max_chunks + pool.discarded_count()
```

The `+ discarded_count()` is deliberate: *"discarded chunks still occupy the
child's ranking, so replacing one requires fetching past the pool cap"*
(`_next_round_state` docstring).

`IncrementalFetch.select_new(chunks, contributed)` is the merge rule:

1. return `[]` when `additional <= 0`;
2. walk the child's response **in its own order**, skipping identities already in
   `contributed` (and duplicates inside the response);
3. return the first `additional` unseen chunks.

So a child that honours the cumulative size returns a prefix, and the new suffix
of that prefix is exactly what enters the pool. A child that over-returns or
reorders contributes the *highest-ranked unseen* identities of the response it did
return, never the tail. A response with no unseen identity adds nothing; the
retriever neither retries nor invents a chunk.

Worked example: `fetched=2`, `requested=4`, `call_limit=10` → `additional=4`,
`top_k=6`. With `fetched=8` → `additional=2`, `top_k=10`. With `fetched=10` →
`additional=0`, so the caller does not delegate at all.

### 7.4 Contributed history

`contributed: set[ChunkKey]` is per retriever and cumulative for the whole call.
It only grows: a chunk the model later discards still counts as contributed, so
the child is never asked for it again.

`_delegate_round` records two different counters in the trace:

```text
entry["returned"] = len(chunks)            # raw child response length
entry["added"]    = pool.size() - before   # actual pool growth
```

They are not interchangeable. If the model previously `request`ed a chunk that
the child later returns, `contributed` grows by one while `added` grows by zero.

### 7.5 Stopping rules

The loop stops on the first of:

1. `verdict.sufficient is True`;
2. the last round (`round_index == max_iters - 1`), which is executed but never
   judged;
3. all `max_iters` rounds consumed while the model keeps saying "insufficient".

It does **not** stop because the pool is full; that only stops delegation.

### 7.6 Trace: `rounds` shape

```json
{
  "name": "AgenticSingleRetriever",
  "chunks": ["12_3", "7_0"],
  "representation": {"en": "max_iters 3 · max_chunks 10 · DefaultAgenticRetrieverPrompt"},
  "schema_summary": {"class": "AgenticSingleRetriever",
                     "params": {"max_iters": 3, "max_chunks": 10},
                     "children": [ {...} ]},
  "children": [ { "name": "ParallelRetriever", "chunks": [...] }, ... ],
  "rounds": [
    {"round": 1, "name": "ParallelRetriever", "requested_top_k": null,
     "returned": 2, "added": 2, "verdict": false,
     "call_retrievers": {1: 4}, "request_specific_chunks": {},
     "discard_specific_chunks": {}, "dropped_operations": [], "applied": true,
     "message": "...", "justification": "..."},
    {"round": 2, "name": "ParallelRetriever", "requested_top_k": 6,
     "returned": 6, "added": 4, "verdict": false, "...": "..."},
    {"round": 3, "name": "ParallelRetriever", "requested_top_k": 10,
     "returned": 10, "added": 4, "verdict": null}
  ]
}
```

- `children` holds one node per **delegation**, in call order, so the same class
  repeats once per round.
- `requested_top_k` is `null` for round 1 and for any round that did not
  delegate.
- `_record_verdict` adds `verdict` (a bool), the three action maps,
  `dropped_operations` and `applied` (`= not sufficient`); `_emit_verdict` adds
  `message`/`justification` only when non-empty.
- The final round keeps `"verdict": null` and has **no** `dropped_operations`
  or `applied` key, because it was never judged. Consumers must not index those
  unconditionally.
- A sufficient verdict still shows its action maps (if the model supplied any),
  with `applied: false`. Read `applied`, not the presence of actions.
- Dict keys such as `call_retrievers` are real integers in-process and become
  strings in JSON.

---

## 8. `AgenticEnsembleRetriever`

`agentic_ensemble_retriever.py`: two or more children, chosen by the model per
round. The docstring describes it as a catalog-driven consultation: the model
sees the children's indices and configured `top_k`, picks which to consult, and
supplies an explicit per-child count of additional chunks.

### 8.1 Schema

Same budget fields as the single retriever, with:

| Field | Declaration | Seed |
| --- | --- | --- |
| `children` | `list_field(component_field(parent="BaseRetriever"), min_items=2)` (no `max_items`) | `[default_semantic_retriever(), default_keyword_retriever()]` |

There is no `__init__` override: the child-count invariant is the schema's
`min_items=2` plus `validate_call_indices(calls, len(children))` at query time.
Because the factory does not validate composite schemas, an ensemble configured
with one child at the API level is rejected there, but a direct factory call can
still build one.

### 8.2 The planning call

Before any retrieval the ensemble evaluates an **empty** pool with
`require_retriever_call=True`:

```text
planning, prepared = _evaluate_with_pool(
    query, pool, context,
    round_number=1, max_rounds=self.max_iters,
    require_retriever_call=True)
if prepared is None:
    raise RAGRetrieverEvaluationError(
        "The planning evaluation did not produce an applied pool.")
pool = prepared
planning_drops = list(planning.dropped_operations)
calls = planning.call_retrievers
_report_verdict_progress(planning)
```

- Planning must be insufficient and must request at least one valid retriever;
  otherwise `require_planning_calls` raises after the retry budget
  ("An ensemble planning evaluation over an empty pool must be insufficient and
  request retrievers, but the verdict is marked sufficient." / "An insufficient
  ensemble planning evaluation must request at least one valid retriever via
  'call_retrievers'.").
- Planning round number is `1`; later judgements use `round_index + 2`, so the
  model sees rounds `1…max_iters` and `max_rounds = max_iters`.
- Planning's own `request_specific_chunks` / `discard_specific_chunks` are applied
  to the pool **before** the first round. If those requests alone fill the pool,
  round 1 consults nothing.
- The capacity fallback is disabled here by `require_retriever_call=True`: a
  planning verdict that insists on a retriever call with a full pool fails
  instead of being dropped.

### 8.3 Per-round loop and per-child clamping

```text
for round_index in range(self.max_iters):
    call_entries = []
    remaining = self.max_chunks - pool.size()
    if calls and remaining > 0:
        call_entries, nodes = _consult(query, calls, pool, remaining, contributed)
        child_nodes.extend(nodes)
    entry = _build_entry(round_index, call_entries)
    if round_index == 0:
        _record_round_narrative(entry, planning, key_prefix="planning_")
        entry["planning_call_retrievers"] = dict(planning.call_retrievers)
        entry["planning_dropped_operations"] = planning_drops
    rounds.append(entry)
    if round_index == self.max_iters - 1: break
    verdict, prepared = _evaluate_with_pool(query, pool, context,
                                            round_number=round_index + 2,
                                            max_rounds=self.max_iters)
    calls = verdict.call_retrievers
    _record_verdict(entry, verdict)
    if verdict.sufficient: _emit_verdict(entry, verdict); break
    if prepared is None: raise RAGRetrieverEvaluationError(<insufficient-no-pool>)
    pool = prepared
    _emit_verdict(entry, verdict)
```

`_consult` is where the per-round clamping lives:

```text
call_entries, nodes = [], []
budget = remaining
request_limit = self.max_chunks + pool.discarded_count()
for index, requested in calls.items():          # model's key order
    if budget <= 0: break                       # round budget spent
    child = self._children[index - 1]           # 1-based, validated earlier
    received = contributed.setdefault(index, set())
    fetch = plan_incremental_fetch(len(received), min(requested, budget), request_limit)
    if fetch.additional <= 0: continue          # this child cannot add; try the next
    before = pool.size()
    chunks, node = self._delegate(child, query, fetch.top_k)
    new_chunks = fetch.select_new(chunks, received)
    pool.add(new_chunks)
    received.update(chunk_key(c) for c in new_chunks)
    nodes.append(node)
    added = pool.size() - before
    budget = max(budget - added, 0)
    call_entries.append({"index": index, "name": type(child).__name__,
                         "requested_top_k": fetch.top_k,
                         "returned": len(chunks), "added": added})
```

- `min(requested, budget)` clamps every request to the slots the round can still
  fill, so a later child is never over-fetched because an earlier one
  under-delivered. `budget` shrinks by **actual pool growth** (`added`), not by
  the requested count.
- `continue` (not `break`) means an exhausted child does not block the others;
  `break` stops once the round's budget is spent.
- Consultation order is the model's JSON key order, so the model effectively
  decides which child gets the shared budget first.
- Each child has its own `contributed[index]` history; they are independent and
  cumulative.
- A child that adds nothing still contributes a trace node and a `calls` entry
  (`added: 0`).

### 8.4 Planning trace fields (round 1 only)

`_record_round_narrative(entry, planning, key_prefix="planning_")` writes
`planning_message` / `planning_justification` when non-empty, then the loop adds:

| Key | Value |
| --- | --- |
| `planning_call_retrievers` | the planning verdict's `call_retrievers` map |
| `planning_dropped_operations` | the planning verdict's drops (normally empty) |

The planning verdict itself never appears in the round's `verdict` field; that
field is `null` until the post-round judgement writes it. This is why the prefix
exists: a later post-round verdict must not overwrite the planning narrative or
the planning call map.

### 8.5 Differences from the single retriever

| Aspect | Single | Ensemble |
| --- | --- | --- |
| First model call | after round 1's fetch | before any fetch (planning, empty pool) |
| Model calls | ≤ `max_iters - 1` | 1 planning + ≤ `max_iters - 1` judgements |
| Retriever selection | fixed child, index `1` only | model picks any 1-based index |
| Per-round trace | `name`, `requested_top_k`, `returned`, `added` at round level | `calls: [{index, name, requested_top_k, returned, added}]` |
| Budget clamp | per round via `call_limit` | per child via `min(requested, budget)` |
| Capacity recovery | available | disabled for planning, available for judgements |
| `ChunkScorer` | yes (`FIRST`) | **no** (averaged distances are not comparable) |

`AgenticEnsembleRetriever` still defines `score_chunks` (mean of the children's
distances, like `ParallelRetriever`), but it does not inherit the capability, so
it is never offered where a `ChunkScorer` is required. Its `score_chunks` can
also raise `KeyError` for an id a child returns beyond the requested ids, because
the accumulator is pre-seeded only with `chunk_ids`.

---

## 9. `AgenticRerankerRetriever`

`agentic_reranker_retriever.py`: one child, one LLM selection.

### 9.1 Schema

| Field | Declaration | Seed | Constraint |
| --- | --- | --- | --- |
| `children` | `list_field(component_field(parent="BaseRetriever"), min_items=1, max_items=1)` | `[default_hybrid_retriever()]` | exactly 1, enforced in constructor and re-checked per call |
| `k1` | `int_field(gt=0)` | `10` | candidate budget |
| `top_k` | `int_field(gt=0)` | `5` | final selection size; must be ≤ `k1` |
| `function_call_max_trials` | `int_field(ge=1, le=10, strict=True)` | `3` | 1..10 |
| `prompt` | `component_field(parent="AgenticRerankerPrompt")` | `DefaultAgenticRerankerPrompt` | family-checked via `EVALUATION_PROMPT_BASE` |
| `llm_model` | `component_field(parent="TextToTextGenerationTaskModel")` | `Qwen3_8B` + RAG params | function calling required |

Constructor order and errors:

1. `super().__init__(**kwargs)`;
2. `_single_child()` → `"AgenticRerankerRetriever requires exactly one child
   retriever, got N."`;
3. `_k1`, `_top_k` via `pop_positive_int`;
4. `top_k > k1` → `"'top_k' must not exceed 'k1', got top_k=X and k1=Y."`;
5. `function_call_max_trials` (default 3, max 10), then `prompt` and `llm_model`
   via `pop_required`;
6. `supports_function_calling()` gate;
7. builds a `FilterEvaluator`.

`add()` and `remove()` are disabled after construction, raising
`"AgenticRerankerRetriever requires exactly one child retriever configured via
the constructor; add() is not supported."` (respectively `remove()`), so the
invariant cannot be broken through the composite API, unlike MMR, which accepts
extra children silently.

`REPRESENTATION` is `"k1 {k1} · top-k {top_k} · {prompt}"`.

### 9.2 Flow

```text
child = self._single_child()
child_chunks, child_node = unpack_retrieval_result(child.retrieve(query, top_k=self._k1))
candidates = self._dedupe_candidates(child_chunks)      # unique + cap at k1
selection = None
if not candidates:
    selected = []
elif len(candidates) <= self._top_k:
    selected = list(candidates)                          # LLM deliberately skipped
else:
    context = RetrievalContext.from_retriever(self)
    selection = self._evaluator.evaluate(query, candidates, self._top_k, context)
    self._report_selection_progress(selection)
    selected = [candidates[i - 1] for i in selection.selected_indices]
summary = self._selection_summary(candidates, selected, selection)
results = self._finalize_retrieval(selected)
return results, retriever_trace(self, results, children=[child_node],
                                 selection=summary)
```

- The child is called with `top_k=k1` as a **hint**; a child that ignores it
  cannot grow the candidate set beyond `k1`, because `_dedupe_candidates` caps it
  after deduplicating by `(document_id, document_position)`.
- `**kwargs` from a parent composite are ignored.
- The model's order is the output order (index order); nothing is re-sorted by
  distance.
- With `k1 == top_k` the model is **never** called: the candidate set always
  "already fits", so the retriever degrades to plain delegation with dedupe.

### 9.3 The selection contract

Function `select_best_chunks`:

```json
{
  "type": "object",
  "properties": {
    "selected_chunks": {"type": "array", "items": {"type": "integer", "minimum": 1}},
    "message": {"type": "string"},
    "justification": {"type": "string"}
  },
  "required": ["selected_chunks"]
}
```

`filter_selection.py` validates strictly:

- the payload must be a mapping (or a JSON string parsed the same way);
- `selected_chunks` is required and must be a list;
- each entry coerces to an int ≥ 1 (digit strings accepted, booleans rejected),
  must be ≤ `candidate_count`, and must be unique;
- the list must not be empty and must not exceed `top_k`;
- `message`/`justification` are lenient;
- any violation rejects the whole selection (`"Invalid filter selection: …"`),
  and the whole model call is retried; no partial selection is ever applied.

### 9.4 Dedupe and cap

```text
for chunk in child_response:                 # child order preserved
    key = (chunk.document_id, chunk.document_position)
    if key seen: continue
    append; if len(unique) >= k1: break      # hard cap
```

Deduplication happens **before** the `len(candidates) <= top_k` comparison, so
duplicates cannot make the set look larger than it is.

### 9.5 Trace: `selection`

```json
{
  "name": "AgenticRerankerRetriever",
  "chunks": ["12_3", "7_0"],
  "representation": {"en": "k1 10 · top-k 5 · DefaultAgenticRerankerPrompt"},
  "schema_summary": {"class": "AgenticRerankerRetriever",
                     "params": {"k1": 10, "top_k": 5},
                     "children": [ {...} ]},
  "children": [ { "name": "ParallelRetriever", "chunks": [...] } ],
  "selection": {
    "candidates": 10,
    "top_k": 5,
    "selected": [3, 1, 7, 2, 9],
    "llm_used": true,
    "message": "...",
    "justification": "...",
    "dropped_operations": []
  }
}
```

- `selected` holds 1-based indices into the **pre-expansion** candidate list. When
  retrieve-then-expand is enabled the returned `chunks` are widened units, so the
  indices do not line up with them.
- When the model was skipped, `selected` is `[1, 2, …, len(selected)]`,
  `llm_used` is `false`, and the narrative fields are empty.
- `dropped_operations` is always `[]`; it exists only for trace-shape
  compatibility with the verdict family.

### 9.6 Errors

| Situation | Exception | Message |
| --- | --- | --- |
| child count ≠ 1 | `RAGRetrieverCompositeValidationError` | `… exactly one child retriever, got N.` |
| `top_k > k1` | same | `'top_k' must not exceed 'k1', got top_k=X and k1=Y.` |
| bad budget | same | `'<key>' must be an integer [>= 1 \| between 1 and 10], got <repr>.` |
| missing `prompt`/`llm_model` | `RAGRetrieverMissingParameterError` | `'<key>' is required to build an agentic reranker retriever; no default is assumed.` |
| LLM without function calling | `RAGRetrieverCompositeValidationError` | `AgenticRerankerRetriever requires an llm_model with function calling support; …` |
| unusable selection | `RAGRetrieverEvaluationError` | the last attempt's message |
| child returns a bad shape | `RAGRetrieverError` | `retrieve() must return a (List[Chunk], Dict) tuple, got …` |
| `add`/`remove` | `RAGRetrieverCompositeValidationError` | see §9.1 |

An empty candidate set is not an error: the result is `[]` with
`llm_used: false`.

---

## 10. Evaluation support modules

All of these live in `DashAI/back/models/RAG/retrievers/composite/`. None of them
is used by the fixed-strategy composites; they are the agentic collaborators.

| Module | Responsibility | Called by |
| --- | --- | --- |
| `retrieval_pool.py` | ordered, requestable/discardable chunk accumulator | `AgenticRetriever` |
| `retrieval_context.py` | read-only documents + corpus knowledge | both evaluators, both agentic classes |
| `retrieval_evaluator.py` | sufficiency prompt + verdict validation/application | `AgenticRetriever.__init__` |
| `filter_evaluator.py` | selection prompt + selection parsing | `AgenticRerankerRetriever.__init__` |
| `filter_selection.py` | strict `selected_chunks` parser (`ChunkSelection`) | `FilterEvaluator` |
| `llm_route_runner.py` | function-call contract + bounded retries | both evaluators |
| `structured_output.py` | fence stripping, JSON extraction, previews, coercion | both parsers, `agentic_retriever` |
| `evaluation_output.py` | strict verdict parser (`RetrievalVerdict`) | `RetrievalEvaluator` |

### 10.1 `retrieval_pool`

Documented in §5.6. It also exposes `clone()` (the transaction primitive),
`materialized_keys()` (identity set of the current materialization, used to check
that requested chunks fit the cap) and `discarded_count()` (the `call_limit`
adjustment). It raises nothing: unknown positions come back as drop messages.

### 10.2 `retrieval_context`

Built with `RetrievalContext.from_retriever(retriever)`. It copies the
retriever's `documents` and `chunks`, recursing into children up to
`_MAX_CONTEXT_DEPTH = 32`; the parent's own entries win, and corpus collection
stops at the first level that already has chunks (so an agentic retriever's
injected corpus is the whole corpus). It never formats text.

- `get_chunk(document_id, position)` scans that document's chunks comparing
  `document_position` (the corpus dict is keyed by chunk id, not position).
- `document_payload()` returns `[{"document_id", "name", "chunks", "pages"}]`
  sorted by document id, with `name` from `SourceDocument.file_name` and `pages`
  the highest chunk page (`0` when the chunks have no pages).
- `corpus()` / `documents()` return `MappingProxyType` views.

### 10.3 `retrieval_evaluator`

`RetrievalEvaluator.evaluate(...)` renders the prompt with **nine** keyword
arguments: `input`, `chunks` (structured payloads), `pool_size`, `top_k`,
`retrievers` (1-based catalog of `child.get_schema_summary()`), `documents`,
`round_number`, `max_rounds`, `remaining = max(top_k − pool_size, 0)`; then
finalizes and applies each parsed verdict, and runs the whole attempt through
`LLMRouteRunner` with the label `"Function-calling evaluation"`.

Both evaluators are built once per retriever instance; the prompt/LLM references
are query-time parameters (see §1.3).

### 10.4 `filter_evaluator`

`FilterEvaluator.evaluate(query, chunks, top_k, context)` renders with **four**
keyword arguments: `input`, `chunks`, `top_k`, `documents`, and parses through
`parse_filter_arguments(arguments, top_k=top_k, candidate_count=len(chunks))`.
Its route label is `"Function-calling filter evaluation"`. It does not see the
pool, the retriever catalog or the round numbers.

### 10.5 `filter_selection`

Defines `ChunkSelection(selected_indices, message, justification,
dropped_operations)` and the parsers described in §9.3. `dropped_operations` is
always empty ("kept for trace compatibility").

### 10.6 `llm_route_runner`

Implements §5.4. `_summarize_error` keeps only the first line of an error,
truncated to 300 characters with `...`; that string is both what the model sees
as feedback and what the retry warning logs:

```
"%s attempt %d of %d failed for %s; retrying: %s"
```

### 10.7 `structured_output`

Shared parsing mechanics with per-caller wording:

| Helper | Behaviour |
| --- | --- |
| `strip_fences` | removes every ```` ``` ```` marker (with optional language tag) |
| `extract_json_object` | substring from the first `{` to the last `}` |
| `parse_json_object` | strip → extract → `json.loads`, with caller-specific messages |
| `preview(value)` / `preview_value(value)` | raw output (or `repr`) truncated to 200 chars |
| `cap_errors(errors)` | at most 50 messages, the last summarising the omitted tail |
| `coerce_int(value, minimum, allow_digit_string=…)` | rejects booleans and non-ASCII digits; enforces `>= minimum` |
| `optional_text(parsed, key)` | narrative field: non-string → `""`, else normalised (whitespace collapsed, invisible controls removed, 600 chars) |

### 10.8 `evaluation_output`

Defines `RetrievalVerdict` and the verdict parsers described in §6.3, plus
`has_actions`, `validate_call_indices`, `require_planning_calls` (ensemble
planning) and `cap_dropped_operations` (bounds `dropped_operations` to 50
entries, collapsing excess into `"Dropped N more invalid operation(s)."`).

---

## 11. Parameter reference

Two mechanisms supply values, and the column names below keep them apart:

- **field default**: the schema class assigns a value, so the field is optional
  in validation (`function_call_max_trials` on the three agentic classes, and the
  two retrieve-then-expand options);
- **placeholder**: UI metadata, turned into a real value by
  `resolve_component_defaults()` for agentic retrievers during session
  validation, or supplied by the client for the fixed-strategy composites (the
  component JSON schema carries the placeholder as the suggested value). The
  constructor has no default: an absent required key raises `KeyError`.

### 11.1 `SequentialRetriever`

| Name | Type | Default / seed | Range and constraints |
| --- | --- | --- | --- |
| `children` | `list[{component, params}]` | placeholder `[]` | `min_items=2`; ordered; `retrieval_top_k` strictly decreasing; each child must implement `retrieval_top_k` and `score_chunks` |
| `enable_retrieve_then_expand` | `bool` | field default `False` | real `bool` only (no coercion) |
| `expand_window` | `int` | field default `3` | 1..32, real `int` only |

### 11.2 `ParallelRetriever`

| Name | Type | Default / seed | Range and constraints |
| --- | --- | --- | --- |
| `children` | `list[{component, params}]` | placeholder `[]` | `min_items=2`; queried in order; `total_k = Σ retrieval_top_k` |
| `merge_strategy` | `str` enum | placeholder `"round_robin"` | `"round_robin"` or `"interleave"`; **required** by the constructor |
| `enable_retrieve_then_expand` | `bool` | `False` | real `bool` |
| `expand_window` | `int` | `3` | 1..32 |

### 11.3 `MMRRerankerRetriever`

| Name | Type | Default / seed | Range and constraints |
| --- | --- | --- | --- |
| `children` | `list[{component, params}]` | placeholder `[]` | `min_items=1, max_items=1`; only the first is used; needs `score_chunks` and `get_chunk_vectors` |
| `mmr_lambda` | `float` | placeholder `0.5` | `ge=0.0, le=1.0`; **required** |
| `top_k` | `int` | placeholder `5` | `> 0`; **required**; final selection size |
| `enable_retrieve_then_expand` | `bool` | `False` | real `bool` |
| `expand_window` | `int` | `3` | 1..32 |

### 11.4 `AgenticSingleRetriever`

| Name | Type | Default / seed | Range and constraints |
| --- | --- | --- | --- |
| `children` | `list[{component, params}]` | `[default_hybrid_retriever()]` | exactly 1 (schema and constructor) |
| `max_chunks` | `int` | placeholder `10` | `> 0`; pool cap and `retrieval_top_k` |
| `max_iters` | `int` | placeholder `3` | `> 0`; judgements = `max_iters − 1` |
| `function_call_max_trials` | `int` | field default `3` | 1..10, strict int |
| `prompt` | `{component, params}` | `DefaultAgenticRetrieverPrompt` | must be an `AgenticRetrieverPrompt`; required |
| `llm_model` | `{component, params}` | `Qwen3_8B` (RAG params) | `TextToTextGenerationTaskModel` with function calling; required |
| `enable_retrieve_then_expand` | `bool` | `False` | real `bool` |
| `expand_window` | `int` | `3` | 1..32 |

### 11.5 `AgenticEnsembleRetriever`

| Name | Type | Default / seed | Range and constraints |
| --- | --- | --- | --- |
| `children` | `list[{component, params}]` | `[default_semantic_retriever(), default_keyword_retriever()]` | `min_items=2`; no maximum |
| `max_chunks` | `int` | placeholder `10` | `> 0` |
| `max_iters` | `int` | placeholder `3` | `> 0`; 1 planning + `max_iters − 1` judgements |
| `function_call_max_trials` | `int` | field default `3` | 1..10 |
| `prompt` | `{component, params}` | `DefaultAgenticRetrieverPrompt` | `AgenticRetrieverPrompt`; required |
| `llm_model` | `{component, params}` | `Qwen3_8B` (RAG params) | function calling required |
| `enable_retrieve_then_expand` | `bool` | `False` | real `bool` |
| `expand_window` | `int` | `3` | 1..32 |

### 11.6 `AgenticRerankerRetriever`

| Name | Type | Default / seed | Range and constraints |
| --- | --- | --- | --- |
| `children` | `list[{component, params}]` | `[default_hybrid_retriever()]` | exactly 1 (schema, constructor, and re-checked per call); `add`/`remove` disabled |
| `k1` | `int` | placeholder `10` | `> 0`; candidate budget passed to the child as a hint |
| `top_k` | `int` | placeholder `5` | `> 0`; must be `<= k1`; final selection size |
| `function_call_max_trials` | `int` | field default `3` | 1..10 |
| `prompt` | `{component, params}` | `DefaultAgenticRerankerPrompt` | must be an `AgenticRerankerPrompt`; required |
| `llm_model` | `{component, params}` | `Qwen3_8B` (RAG params) | function calling required |
| `enable_retrieve_then_expand` | `bool` | `False` | real `bool` |
| `expand_window` | `int` | `3` | 1..32 |

### 11.7 Constants

| Constant | Value | Used by |
| --- | --- | --- |
| `DEFAULT_MAX_CHUNKS` | 10 | `max_chunks` seed |
| `DEFAULT_MAX_ITERS` | 3 | `max_iters` seed |
| `DEFAULT_FUNCTION_CALL_MAX_TRIALS` | 3 | trials default |
| `MAX_FUNCTION_CALL_TRIALS` | 10 | trials bound |
| `DEFAULT_RERANKER_K1` | 10 | `k1` seed |
| `DEFAULT_RERANKER_TOP_K` | 5 | `top_k` seed |
| `DEFAULT_TOP_K` | 10 | children of the default recipes |
| `MAX_EXPAND_WINDOW` | 32 | `expand_window` bound |
| `_MAX_CONTEXT_DEPTH` | 32 | `RetrievalContext` recursion |
| `PREVIEW_LIMIT` / `ERROR_LIMIT` / `_MAX_DROPPED_OPERATIONS` / `_MAX_RETRY_LOG_CHARS` | 200 / 50 / 50 / 300 | message truncation |

---

## 12. Trace payload per class

Canonical keys (`name`, `chunks`, `description`, `representation`,
`schema_summary`), the `"<document_id>_<position>"` reference format and the
`Dict` join are defined once in [10-retrievers.md](10-retrievers.md); rendering
is in [19-frontend-documents-and-trace.md §2.3](19-frontend-documents-and-trace.md).

| Class | Extra keys beyond the canonical ones | Notes |
| --- | --- | --- |
| `SequentialRetriever` | `children` | exactly one node: the first child, because only it retrieves |
| `ParallelRetriever` | `children` | one node per child, in configuration order |
| `MMRRerankerRetriever` | `children` | exactly one node; no scores, no selection metadata |
| `AgenticSingleRetriever` | `children`, `rounds` | `children` repeats the same class once per delegation; `rounds` per round |
| `AgenticEnsembleRetriever` | `children`, `rounds` | `children` = every consulted child; round 1 also carries `planning_*` |
| `AgenticRerankerRetriever` | `children`, `selection` | exactly one child; `selection` describes the LLM's pick |

`schema_summary.params` carries only what each class declares as its main
parameters, which is also what an ensemble's prompt catalog shows:

| Class | `params` in `schema_summary` |
| --- | --- |
| `SequentialRetriever` | `{}` |
| `ParallelRetriever` | `merge_strategy` |
| `MMRRerankerRetriever` | `mmr_lambda`, `top_k` |
| `AgenticSingleRetriever` / `AgenticEnsembleRetriever` | `max_iters`, `max_chunks` |
| `AgenticRerankerRetriever` | `k1`, `top_k` |

`description` is emitted only when the concrete class declares its own
`DESCRIPTION`; `representation` only when at least one placeholder resolves
against `_trace_params`. Unit children contribute their own `top_k` (and model
parameters) to the catalog, so the ensemble prompt does show each child's
configured `top_k`.

Round entries:

| Owner | Keys |
| --- | --- |
| single round | `round`, `name`, `requested_top_k`, `returned`, `added`, `verdict`, `call_retrievers`, `request_specific_chunks`, `discard_specific_chunks` [+ `dropped_operations`, `applied` after a verdict] [+ `message`, `justification`] |
| ensemble round | `round`, `calls`, `verdict`, `call_retrievers`, `request_specific_chunks`, `discard_specific_chunks` [+ round 1: `planning_message`, `planning_justification`, `planning_call_retrievers`, `planning_dropped_operations`] [+ `dropped_operations`, `applied`] |
| ensemble `calls[i]` | `index`, `name`, `requested_top_k`, `returned`, `added` |
| `selection` | `candidates`, `top_k`, `selected`, `llm_used`, `message`, `justification`, `dropped_operations` |

None of `rounds`, `selection`, `calls` or the per-round narrative is rendered by
the current UI; they are transported for future work; see
[19-frontend-documents-and-trace.md §2.7](19-frontend-documents-and-trace.md).

---

## 13. Design decisions, sharp edges, where to change what

### 13.1 Design decisions

| Decision | Why | Where |
| --- | --- | --- |
| Composites are rebuilt every setup, never cached | lightweight, and their children are already cached | `retriever_setup_service.py` |
| The bridge is matched on class + pipeline + **ordered** child ids | an unchanged composite must not look rebuilt | `retriever_db_service.save_composite` |
| Query-time knobs are excluded from the persistence signature | tuning them must not re-index | `persistence_signature.py`, `NON_PERSISTENT_PARAMS` |
| The factory does not validate composite schemas | leaves the constructor as the only authority; the API validates | `retriever_factory._create_composite` |
| Sequential is a filter, not a re-retrieval | keeps expensive stages cheap | `sequential_retriever.py` docstrings |
| Parallel averages distances but is not a `ChunkScorer` | averages of different subsets are not comparable | `capabilities.py` |
| MMR never calls the child with a size hint | the child owns its candidate budget | `mmr_reranker_retriever.py` |
| The LLM belongs to the retriever, not the pipeline | each retriever family can choose its judge | `agentic_retriever.py` docstring |
| Verdicts are transactional via `pool.clone()` | a rejected decision must not mutate the pool | `_prepare_insufficient_verdict` |
| Additional, never absolute, chunk counts | identity tracking makes the pool self-correcting | `evaluation_output.py` docstring |
| `top_k` is a hint; the asymmetry is accepted | unit and composite children interpret it differently | `_delegate` docstring |
| The reranker skips the LLM when candidates ≤ `top_k` | it could only reorder the child's own ranking | `agentic_reranker_retriever.retrieve` |
| Narrative fields never abort retrieval | model drift in a cosmetic field is harmless | `optional_text` |
| Ensemble planning must request retrievers | an empty pool needs a first fetch | `require_planning_calls` |

### 13.2 Sharp edges

1. **`ParallelRetriever` is not concurrent.** Measure it as the sum of its
   children.
2. **Composites are not schema-validated on the factory path.** Empty children,
   extra MMR children and negative `top_k` construct fine and fail later.
3. **`SequentialRetriever` needs persisted `Chunk.id`s** and does not revalidate
   after `add`/`remove`.
4. **`SequentialRetriever` only traces its first child.** Re-rank stages are
   invisible in the trace by design.
5. **`MMRRerankerRetriever` over a composite child raises `AttributeError`**
   (`get_chunk_vectors` missing) unless a fallback short-circuits it.
6. **`MMRRerankerRetriever` ignores extra children** and does not validate the
   count; `AgenticRerankerRetriever` does both.
7. **`ParallelRetriever.score_chunks` is not a comparable score** across
   retrievers; do not use it as a reranker signal; the capability system already
   prevents it.
8. **A discarded pool chunk does not necessarily free a slot** (the pool keeps
   fetched chunks beyond the visible cap), so discard-and-refill can be rejected
   for capacity. Keep the child's count at or below `max_chunks`.
9. **A retriever call with a full pool is retried, then dropped** for single and
   ensemble judgements; ensemble planning fails instead.
10. **`max_iters = 1` means zero judgements** for `AgenticSingleRetriever`, a
    silent degradation to plain delegation.
11. **`k1 == top_k` means the agentic reranker never calls its model.**
12. **The final round has no `applied`/`dropped_operations` keys.** Consumers
    must tolerate their absence.
13. **Indices in `selection` are pre-expansion**, so they do not index the
    returned `chunks` when retrieve-then-expand is on.
14. **Trace dict keys are ints in-process, strings in JSON.**
15. **The ensemble's consultation order is the model's JSON key order**, so the
    reply's token order decides which child fills the round budget first.

### 13.3 Where to change what

| Goal | File |
| --- | --- |
| Add a new merge strategy | `retrievers/enums.py` (`MergeStrategy`) + `parallel_retriever.py` merge methods + the schema description |
| Change the cascade rule | `sequential_retriever.py::_validate` (and the schema description) |
| Change the diversity formula or fallbacks | `mmr_reranker_retriever.py::retrieve` / `_mmr_select` |
| Change the verdict schema or prose | `agentic_single_retriever.py` / `agentic_ensemble_retriever.py` (`FUNCTION_DESCRIPTION`, `FUNCTION_PARAMETERS`) |
| Change verdict validation | `evaluation_output.py` |
| Change the selection schema | `agentic_reranker_retriever.py` + `filter_selection.py` |
| Change the prompt payloads | `retrieval_evaluator.py` / `filter_evaluator.py` (kwargs) and `prompts/evaluation/` (rendering) |
| Change retry behaviour | `llm_route_runner.py` |
| Change pool ordering or identity | `retrieval_pool.py` |
| Change corpus/document knowledge | `retrieval_context.py` |
| Change the agentic loop or budgets | `agentic_retriever.py`, `agentic_single_retriever.py`, `agentic_ensemble_retriever.py` |
| Change which parameters count as query-time | each class's `NON_PERSISTENT_PARAMS` |
| Change composite caching or bridge matching | `services/RAG/retriever_setup_service.py`, `services/RAG/retriever_db_service.py` |
| Change default recipes | `models/RAG/RAG_defaults.py` |
| Change trace rendering | `DashAI/front/src/components/generative/RAG/RetrieverTraceTree.jsx` (see doc 19) |

### 13.4 Tests

The behaviour described here is covered by
`tests/back/RAG/test_agentic_retriever_unit.py`,
`test_agentic_reranker_retriever.py`, `test_agentic_retriever_factory.py`,
`test_retrieval_pool.py`, `test_cross_encoder_retriever.py` and
`test_query_transformation_reranker.py`; see
[18-testing-and-debugging.md](18-testing-and-debugging.md) for how to run them.
