# Known Limitations and Operational Notes

## Performance

- **Chunk similarity matrices are held in RAM.** The fitted state is persisted
  (per-document `embeddings.npy` files, the sparse vectorizer/matrix and its row
  map), but a retriever loads all of it into memory when it is set up and keeps
  it for the life of the retriever. Works for low hundreds of documents but will
  not scale to millions; there is no out-of-core or approximate indexing.

- **Chunk sets are not shared between sessions.** Documents belong to the Data
  module, but `RAGChunkSet.signature` includes the owning session id alongside
  the document ids, so it always differs. Two sessions configured identically
  over the same Data documents each own a chunk set and chunk row membership.
  This is the accepted cost of session isolation. The *fitted* state is shared:
  the sparse folder and the per-document embedding matrices are content
  addressed, so the second session loads what the first one fitted instead of
  recomputing it (see
  [13-chunking-and-embeddings.md](./13-chunking-and-embeddings.md)). The parsed
  document folder is shared too, since it belongs to the Data document.

- **No streaming.** The frontend waits for the full LLM response before
  displaying it. Streaming support is not implemented.

- **Exact in-memory search is the default.** The dense retriever stores its
  vectors in a configurable vector database. The default, `InMemoryVectorDatabase`,
  performs O(n*dim) brute-force similarity search per query and is slow on large
  document collections; the FAISS databases (`FAISSFlatVectorDatabase`,
  `FAISSHNSWVectorDatabase`, `FAISSIVFVectorDatabase`) index the vectors and save
  the index. HNSW and IVF are approximate and can miss a true nearest chunk, and
  IVF needs at least `nlist` chunks to train. A vector index is not shared between
  sessions, and a job killed between saving an index and recording it leaves its
  folder behind until the same configuration is indexed again.

- **Cross-encoder retrievers** perform O(n) pair scoring per query over
  candidate chunks from the child retriever. With large candidate sets
  (controlled by the child's own `top_k`), this can be slow on CPU.

- **Generation occupies the single Huey worker.** `RAGJob` holds no database
  session while the LLM runs (it loads and builds in one session and saves the
  output in a second), but the model load and inference are synchronous and
  take the worker's only slot, so other queued jobs wait for the whole turn.

- **The optional query-transformation stage adds an LLM call per turn.** When
  enabled, one model call, and possibly a distinct model instance, runs
  before any retrieval, ahead of the generation call itself.

- **`n` transformed queries mean `n` retriever calls per turn.** Retrieval runs
  once per query and merges the ranked lists round-robin, de-duplicating by
  `(document_id, document_position)`; there is no score fusion. The only
  re-ranking is the optional reranker of the transformation stage (see
  [Query transformation reranker](#query-transformation-reranker)). The stored trace also carries one node per
  query, so the process output grows with the query count.

- **LLM stages are not resident simultaneously, but a nested retriever can
  exceed one model.** Each top-level stage's model is a lazy proxy: it loads
  when its stage starts and is closed as soon as the stage ends, so peak memory
  is the largest **top-level** stage: the generation model, the retriever LLM
  and the transformer are never resident at the same time. A **nested**
  agentic retriever can keep its parent and child evaluation LLMs live
  simultaneously, so peak can exceed one model in that configuration. The
  trade-off is reloading weights per turn/stage whenever the same checkpoint is
  used more than once. `context_window` still dominates the KV-cache footprint:
  a Phi-4-mini at a 20k-token window already spends ≈ 2.5 GiB, so a single
  large GGUF can still fail to fit. The GGUF loader raises an actionable error
  naming the model, device and context window and suggesting CPU, a lower
  `context_window` or a smaller checkpoint; llama.cpp's free-memory report in
  that error is best-effort. HuggingFace download/network failures are reported
  as download failures, not as insufficient memory, and a missing or partial
  GGUF file raises a file-specific "missing/incomplete, re-download" error.
  `is_downloaded` likewise requires a matching GGUF file on disk.

- **The pure factory path still builds nested LLMs eagerly.** Calling
  `RAGModelsFactory.create_retriever()` directly (or using `RetrieverFactory`
  on its own) resolves nested LLMs when the retriever is constructed instead of
  deferring them. The production path goes through `RetrieverSetupService`,
  which wraps each LLM stage in the lazy resolver, so use the setup service for
  VRAM-constrained deployments.

- **Lazy plugin LLMs must expose function-calling support on the class.** The
  lazy wrappers capture the capability from the component class, not from an
  instance, so a plugin LLM used lazily has to implement
  `supports_function_calling()` as a classmethod or set
  `SUPPORTS_FUNCTION_CALLING` on the class. An instance-only implementation is
  invisible to the wrapper.

- **GPU embedding models and cross-encoders are not released by the retriever
  close hooks.** The lazy lifecycle covers the stage LLMs; a dense embedding
  model or a GPU cross-encoder stays on the device for the life of the
  retriever. On a small GPU prefer the CPU variants for those components.

- **Nested LLM parameters are validated during assembly.** Deferring
  construction does not defer validation: a transformer's or retriever's nested
  LLM is checked against its `SCHEMA` while the pipeline is assembled, so bad
  parameters fail before any weights load.

## Concurrency

- **`get_or_create_chunk_set()`** uses a SELECT-then-INSERT pattern without a
  lock or upsert. `RAGChunkSet.signature` is UNIQUE, so a concurrent race
  cannot persist duplicate chunk sets; the losing request instead surfaces a
  database error (wrapped as `RuntimeError`).

- **SQLite foreign keys are not enforced.** The engine is created without
  `PRAGMA foreign_keys=ON` and nothing sets it per connection
  (`dependencies/database/sqlite_database.py`), so every `ondelete` clause in
  the models is documentation rather than behaviour. Cascading deletes have to
  come from SQLAlchemy relationships, which is why, for example,
  `GenerativeSession.document_links` carries `cascade="all, delete-orphan"`.

- **Huey consumer runs in-process.** In dev mode it spawns as a subprocess; in
  frozen (PyInstaller) and AppImage launches it runs embedded in the app as a
  thread. Both models limit parallelism.

- **`RAGJob` cleans up on every failure path.** Setup, generation and output
  persistence failures all release the pipeline models and clear the process
  progress before the job is marked errored, so a failed turn leaves neither
  loaded weights nor a stale progress payload behind.

## Prompt Wiring

- The query-transformation prompts (`Default`/`Custom` `QueryRewriting`,
  `QueryExpansion`, `QueryDecomposition`) and the `LLMQueryRewriter`,
  `LLMQueryExpander`, `LLMQueryDecomposer` components **are** wired: they are
  registered, validated by
  `services/RAG/query_transformation_validation.py`, and run by the pipeline.

## Query Transformation

- **Function-calling versus text route.** The stage uses constrained function
  calling only when the configured LLM reports support
  (`SUPPORTS_FUNCTION_CALLING`, true for the local GGUF text-generation base);
  every other model falls back to a tolerant text parser over the model's raw
  output. Output shape therefore depends on the model, not just the prompt.

- **A transformation failure fails the turn.** There is no silent fallback to
  the raw user message: if the model produces unparseable output, calls the
  wrong function, or the backend raises, the pipeline raises and the chat turn
  errors out.

- **Transformer prompts are checked against their own family.** Each query
  transformer declares the prompt family it accepts (rewriting, expansion or
  decomposition), and the validator rejects a prompt of another family. Stored
  transformer configs that pair a transformer with a prompt from another family
  therefore fail validation on the next save. There is no migration: the user
  must select a prompt of the transformer's family again.

- **The nested helper LLMs use a dedicated function-calling default.** The
  query-transformation LLM stage and the agentic retrievers default to the
  registered `Qwen3_8B` component (`default_function_calling_llm()` in
  `RAG_defaults.py`) and sample at `DEFAULT_RAG_HELPER_LLM_TEMPERATURE` (0.1)
  with `enable_thinking=False`. `merge_rag_helper_llm_params()` adds that
  temperature only when the model's schema declares a `temperature` field, and
  a value the caller sent always wins. Every other parameter, including
  `context_window` and `max_tokens`, comes from the model's own schema defaults.
  Stored helper parameters are caller values, so a session saved before this
  default changed keeps what it stored.

- **Sessions created before the agentic retriever prompt changed keep their
  stored template.** The zero-based chunk-position rule is part of the default
  template; an existing session that already stores the previous template must
  clear the prompt template (or reselect the default agentic retriever prompt)
  to receive it.

- **Sessions with a stored prompt template keep it.** `call_retrievers` means "fetch this many *additional*
  chunks from that retriever", not an absolute `top_k`; the default template
  states it, but a session that stored the older wording (or a forked
  `CustomAgenticRetrieverPrompt` with its own text) still asks the model for an
  absolute size. The retriever always interprets every value as an
  additional-chunk count and never migrates or rewrites stored templates, so
  such a session simply over- or under-fetches relative to what the model
  intended. Clear the prompt template (or reselect the default agentic retriever
  prompt) to adopt the new instructions.

- **An agentic child can contribute fewer chunks than requested.** The
  cumulative size is a hint: a child with a shorter usable prefix, or one that
  returns only identities the retriever already pooled, adds nothing that round.
  The trace records the real pool growth (`added: 0`), and the retriever neither
  retries nor fabricates chunks; `max_iters` bounds how long it keeps asking. An
  ensemble additionally clamps each per-child request to the slots the round can
  still fill, so a later child in the same round is never over-fetched. When a
  child over-returns or reorders its results, only the highest-ranked unseen
   identities of its response enter the pool, never the tail.

- **Discarding may not free a slot when the child over-returns.** The retrieval
  pool keeps returned chunks beyond its visible `max_chunks` prefix; discarding
  a visible chunk can expose one of those stored chunks instead of reducing the
  pool size. A later verdict that also calls a retriever can therefore be
  rejected for lack of capacity. Keep the child's configured result count at or
  below the agentic retriever's `max_chunks` when relying on discard-and-refill.

- **A retriever call with the pool full is retried, then dropped.** A decision
  that asks for retrievers while the pool is full is rejected and the model is
  asked again with that feedback. Small judge models often insist, so when the
  last attempt still asks, the retriever keeps the rest of that decision, drops
  the call (recorded in the round's `dropped_operations`) and continues with the
  pool it has instead of failing the answer. Ensemble planning, which must call
  a retriever, still fails in that case.

- **A `top_k` size request is applied or refused, never dropped by a composite.**
  Every concrete retriever declares `HONORS_TOP_K` in its own body; a class that
  defines `retrieve` without it fails at class definition. `ParallelRetriever`,
  `SequentialRetriever`, `MMRRerankerRetriever` and the agentic single, reranker
  and ensemble retrievers declare `False`. Parallel and Sequential refuse an
  override: `CompositeRetriever.retrieve_child` raises `RAGRetrieverError` for a
  child that cannot apply a size, and their output is set by the children's own
  configured sizes (the merge budget is the sum of the children's
  `retrieval_top_k`; the cascade returns the last child's size). The pipeline calls
  `retrieve(query)` without a size. Within composites, only the agentic loops and the
  agentic reranker send a size, through `effective_size`, so a child that cannot apply
  it receives none.

- **Agentic loops treat the size as a hint, not a refusal.** An agentic loop's
  child can be fixed-size (MMR, the agentic reranker, Sequential, Parallel). A
  strict rule would forbid them, so the loops never refuse a child for lacking
  `HONORS_TOP_K`; they send a size only to a child that declares it. The semantics are:
  the requested size (`requested_top_k`)
  is a hint; a child that honors `top_k` applies it, so `applied_top_k` equals the
  request; a fixed-size child applies its own configured size, so `applied_top_k`
  is `null`. The agentic single and ensemble loops write both values for every call; the
  agentic reranker writes only `applied_top_k`. The loop does
  not stop on a round that adds nothing by itself: it ends when the evaluator
  reports the pool sufficient or after `max_iters` rounds, so a fixed-size child
  that returns no new chunks keeps the loop running until one of those happens.

- **`prompt` and `llm_model` refs are mandatory.** A transformer is built only
  from an explicit prompt component and an explicit text-to-text model
  reference; neither has an implicit default.

## Query transformation reranker

The query-transformation stage has an optional `reranker` parameter. It is a
component field whose parent is the `ChunkScorer` subtype, so the offered
components are the retrievers whose class derives from it (the dense,
sparse, cross-encoder, MMR, sequential and agentic reranker retrievers).
The parallel and agentic-ensemble retrievers do not inherit it: they average
children that may score different chunks, so their scores are not comparable.
The agentic single retriever does not inherit it either, so it is not offered.
Scoring is declared on `ChunkScorer`, a `BaseRetriever` subtype that declares
`score_chunks` and `retrieval_top_k`; no non-scorer declares scoring.
The default is the semantic retriever (multilingual paraphrase MiniLM L12 v2),
and `null` disables reranking.

The reranker orders the merged multi-query pool against the original user
message with its `score_chunks`, and keeps its `retrieval_top_k` (`ChunkScorer.rerank_chunks`). It is set up
through the same retriever setup as the retrieval stage, so it has the same
index infrastructure. Known limitations of the current implementation:

- **The reranking step is a trailing trace entry, shown only in the "All"
  view.** `RAGPipeline._rerank_pool()` appends
  `{"stage": "rerank", "reranker": <node>}` after the per-query entries. The
  node is a retriever trace node: `chunks` are the kept chunks and `pool` every
  candidate the reranker received. The entry has no `retriever`, so consumers that render
  per-query entries skip it, and the Pipeline panel draws it under the query
  trees only when no single query is selected. The node carries no per-chunk
  scores.

- **Every pooled chunk must be scorable.** A chunk without an id, or whose
  ids the reranker's index does not hold, makes the scorer raise
  `RAGRetrieverRerankError` instead of keeping the chunk unranked, so the pool
  is never returned as if it had been ordered. The pipeline re-raises it as a
  `RAGPipelineRuntimeError` ("Failed during pool reranking") whose `__cause__`
  is the scorer's `RAGRetrieverRerankError`.

- **A retrieve-then-expand window is ranked through its first chunk.** A window
  has the id of its first covered chunk and the reranker scores it through that
  id alone, like any other chunk.

- **Reranking cost grows with the pool, not with the corpus.** The reranker
  scores only the chunks of the merged pool: at most the number of queries
  times the retrieval stage's `top_k`, fewer once queries return the same
  chunk. For a cross-encoder reranker that is one model forward
  pass per pooled chunk on every turn. The context budget does not price it,
  because the budget only counts the tokens of the chunks that reach the
  generator. Building the chunk lookup the cross-encoder needs walks the whole
  corpus on each call, which is cheap next to that inference and only matters
  for very large corpora.

- **A reranker has its own index cost.** Its setup goes through the retriever
  setup, so it reuses a stored index only when the embedding and corpus
  identity match the retrieval stage. A reranker with a different embedding is
  indexed again. It is built together with the retriever stage, by the indexing
  run (`SetupService.build_index`, "Building the reranker" progress step), so
  the first chat turn after indexing does not embed the corpus silently.
  Composite rerankers reuse their stored composite row when the children are
  unchanged. If the reranker step fails, `build_index` releases the retriever
  and the reranker it had built before the error propagates, and the indexing
  job releases the ones of a successful run once it has recorded the result.

- **Composite children are checked by class.** Each composite declares, in the class body that defines its `retrieve`, the
  class its children must derive from (the `CHILD_PARENT` class attribute, returned by
  `CompositeRetriever.child_parent`). The schema's `component_field(parent=...)`
  carries the same class name for the frontend pickers, and a test keeps the two
  in step. The children of a sequential retriever after the first, and the single
  child of the agentic reranker retriever, must be chunk scorers; the single child
  of the MMR reranker must be a chunk vector scorer (a dense, keyword or
  cross-encoder retriever). The single child of the agentic single retriever may
  be any retriever. A cross-encoder lends its own child's vectors, so under MMR
  over a cross-encoder whose child has none, MMR keeps the child's order.
  `BaseRetriever.validate_tree` checks this at every level of the tree. It runs
  in the session validation (once, after the defaults are applied), in the
  transformation reranker check and in the retriever factory's composite check,
  so a parallel retriever or a bare embedding model in such a slot is rejected
  when the session is saved instead of failing during retrieval. The check is
  strict: a reference without `params`, or a composite without a `children` list,
  is rejected with a validation error rather than completed by the schema
  defaults. The session walk runs after the agentic nested defaults are applied,
  so omitted nested prompts and models are filled before the check. The same
  rule is enforced again by the composite constructor and `add()`, on every
  construction path. Failures raise `RAGReferenceValidationError`, a `ValueError`,
  so they reach the API as a 400.

- **The sequential picker shows `BaseRetriever` at every position.** The schema
  cannot express a per-position parent, so the frontend offers every retriever
  for the first child and for the later ones alike. The later children must be
  chunk scorers, and a configuration that breaks that rule is rejected on save.

- **Default child of the agentic reranker retriever.** The default child changed
  from the hybrid retriever (a parallel composite, which is not a chunk scorer)
  to the semantic retriever. A stored configuration that still has the hybrid
  default fails validation the next time it is saved or updated; set its child
  to a chunk scorer, such as the semantic retriever, to fix it.

- **The agentic single retriever is not a scorer.** It declares no
  `score_chunks`, so it is refused as a query-transformation reranker, as the
  child of an agentic reranker and as a sequential child after the first. A
  stored configuration that uses it in one of those slots fails validation the
  next time it is saved or updated; set that slot to a chunk scorer to fix it.
  Its default child is the hybrid retriever.

- **The rewriter has no reranker.** The `reranker` field lives on
  `MultiQueryTransformationSchema`, shared by decomposition and expansion. A
  rewrite emits one query and merges nothing, so there is no pool to reorder.
  Validation rejects a non-null `reranker` on a rewriter, and the setup never
  builds one for it.

- **An absent `reranker` key means "off" for stored sessions.** The default
  semantic reranker is injected only when a session is created. A session that
  stores a stage without the key keeps running without reranking, and an update
  that resends such a stage keeps it off (it never turns reranking, and its
  index, on silently). Send the key explicitly to enable it.

- **A stored decomposition without `max_subqueries` is not capped.** The
  schema placeholder and a new session suggest three sub-queries
  (`DEFAULT_MAX_SUBQUERIES`), but a stored stage that omits the key keeps
  running uncapped, and an update that resends the stage without it keeps it
  uncapped. An explicit `null` also means no limit; an explicit integer caps
  the result. This holds through the job path too: the transformer factory
  restores the omitted key to "no cap" (`STORED_ABSENT_VALUES`) after the
  schema has filled in its default. The context budget prices an omitted cap
  and an explicit `null` alike, at the declared three queries, so it is an
  estimate that under-counts when the model emits more, not a bound.

- **Cleanup tells the stages apart by their stored parameters.** The retriever
  stage and the reranker keep their rows in the same pipeline and one row can
  serve both. When either changes, the other's rows are protected, the
  reranker's rows are removed when only its configuration changes, and rows
  are matched by their stored parameters: a unit by its parameters, a
  composite by its ordered children. Class name alone is only the fallback,
  used when nothing matches exactly (rows whose stored children do not equal
  the saved reference, such as duplicate composite rows already in the database); it never selects a protected row, but it cannot tell such a row
  from another stage's row of the same class. Embedding matrices are keyed by
  chunk set, embedding model and document, not by retriever, so dropping a
  dense reranker keeps the matrices a retained dense retriever with the same
  embedding still reads.

- **A malformed stored structure fails instead of being patched.** Cleanup and
  the context budget raise `RAGPipelineConfigError` for a stored reference
  that is not a component reference, a `params` that is not a dict, a composite
  without a list of children, a query count that is not a positive integer or
  `null`, or a transformer stage without a `params` dict. A reference without
  `params` is not a minimal form: a name-only reranker in a session payload is
  completed with its schema defaults on save, but a stored reranker reference
  without `params` is refused when the index is built. A disabled stage is an
  absent or empty `query_transformation`.
  Sessions saved through the API always store the reranker with its `params`,
  because the defaults step runs before the session is written. A stored
  reranker without `params` can therefore only come from a row written outside
  that path; it is refused, not repaired.

- **The context budget prices the reranker as a cap on units.** The reranker's
  `top_k` bounds how many units of the merged pool reach the prompt, and each
  unit is as wide as the retriever stage's retrieve-then-expand window; the
  reranker's own expansion options never widen the pool. An explicitly uncapped
  decomposition (`max_subqueries: null`) is priced at the reranker's cap when
  there is one; without a reranker it is still priced at the declared count
  although the model may emit more.

- **Transformation config errors are pipeline runtime errors by design.**
  `RAGTransformationError` (and therefore `RAGTransformationConfigError`)
  inherits from `RAGQueryTransformationError` → `RAGPipelineRuntimeError`
  instead of `RAGWorkflowError`, so existing `RAGPipelineRuntimeError` handlers
  keep catching the stage. Any such handler therefore also catches its
  configuration failures. The stage raises four types: the generic
  `RAGQueryTransformationError`, `RAGTransformationConfigError`,
  `RAGTransformationOutputError` (the model's output could not be parsed) and
  `RAGTransformationGenerationError` (the model call failed). The transformer
  does catch two of them by subtype: on the function-calling route an output
  error or a generation error is retried, up to `function_call_max_trials`
  attempts including the first, and the last error is raised once they are
  exhausted. A configuration error is never retried, and the text route makes a
  single attempt. Nothing above the transformer distinguishes the subtypes: the
  pipeline wraps them and the job error message shows their text only, not their
  class, so a configuration failure is not answered differently from a model
  failure there.

## Maintenance

- **After RAG model schema changes**, delete `db.sqlite` and the
  `~/.DashAI/RAG/` directory to rebuild the database and chunk cache from
  scratch.

- **Tokenizer downloads on first use.** `TokenChunkModel` downloads the
  tokenizer from HuggingFace Hub lazily (on first `chunk_text()` call), but
  this still requires network access. Pre-download tokenizers for offline use.

- **Embedding models downloaded on first use.** Each `TextEmbeddingConverter`
  subclass downloads its checkpoint from HuggingFace Hub when the converter is
  first asked to encode text. Pre-download for offline environments.

## Code Duplication

- **`RAGJob` reimplements `GenerativeJob`'s status helpers.**
  `set_status_as_delivered()`, `set_status_as_error()`, and `get_job_name()`
  are near-duplicates that have already diverged: the RAG job clears
  `progress` on error and prefixes its job name with `RAG:`. `RAGJob` is a
  standalone `BaseJob` subclass (not a subclass of `GenerativeJob`), so the
  logic is copied rather than inherited. This is accepted technical debt; a
  future refactor should extract a shared mixin or base class.

## Deprecated Patterns

- The `explanations/` directory in the runtime data layout is not used by the
  RAG module. `images/` (`IMAGES_PATH`) holds the media of generative turns and
  session export reads it, but RAG text turns do not write to it. `notebook/`
  (`NOTEBOOK_PATH`) backs document notebooks, which the Data module copies into
  RAG documents; RAG does not read it directly.

- **The RAG embedding classes are gone (historical note).**
  The `DenseEmbedding` subclasses (`BERTEmbedding`, `DistilBERTEmbedding`,
  `E5Embedding`, `InstructorEmbedding`, `LaBSEmbedding`, `RoBERTaEmbedding`,
  `SentenceTransformerEmbedding`, `FastTextEmbedding`) are not registered, and
  `models/RAG/embeddings/` no longer holds any modules, only empty `dense/` and
  `sparse/` directories. The text embedding converters in `converters/hugging_face/text_embedding/` take their role. Dense retrieval takes a
  `TextEmbeddingConverter` through `DenseEmbeddingRetriever.embedding_model`, and
  the sparse retrievers take a `BagOfWordsConverter` / `TFIDFConverter` through
  their `vectorizer` field. FastText/static embeddings have no replacement.

## Document Loaders

- **`PypdfDocumentDataLoader`** defaults to `strict=True`, rejecting malformed
  PDFs (xref errors). Use `strict=False` for broken PDFs. Parsing runs in
  `DocumentJob`, so a failure surfaces as an `ERROR` row (with its partial
  folder deleted) rather than a half-parsed document in the library.

## Document Upload

- **A folder upload is one `Folder` plus one `DataDocument` per file.** The
  batch endpoint has no hard file-count limit (the UI asks for confirmation
  above 100); each individual file is still capped at 4 GiB by the multipart
  job endpoint, and the whole file is parsed in memory by `DocumentJob`.
- **Subfolders are flattened.** The upload dialog keeps each file's relative
  path for display, but every file becomes a direct member of the requested
  folder; the `Folder` model has no parent link.
- **A failed parse leaves an `ERROR` document in Data.** It is never attached
  to the session; the progress panel reports it and the user can delete it from
  the Data module. A row renamed to avoid a duplicate name is reported in the
  upload summary.
- **Closing the upload dialog mid-run attaches only the documents that already
  finished.** The rest keep parsing in the background and stay in Data; they
  must be added later from "Add from Data". The dialog waits at most 10 s for
  that partial attach before closing.
- **SQLite foreign keys are still not enabled.** `folder_id` references are
  protected by an explicit write lock in the create/patch/delete paths, not by
  `PRAGMA foreign_keys`; any new code that writes `folder_id` outside
  `DocumentBatchService` or `PATCH /documents/{id}` must take the same lock.

## Validation

- **Parameters hash** covers `rag_prompt`, `rag_generation_model` and
  `rag_retrieval_model`. `rag_chunking_model`, `rag_embedding_model`, and the
  retriever tables still compare JSON columns directly, which is fragile to key ordering
  in SQLite. Retriever lookups avoid the problem by comparing a canonical,
  key-sorted `persistence_signature` string rather than the raw parameters.
- **Internal `rag_prompt` rows are not garbage-collected.** Rows written by
  `get_or_create` are keyed by `parameters_hash` and shared between sessions;
  they are marked `is_library=False` and are not exposed in the prompt library.
  They stay until a session deletion removes its `rag_pipeline` (the rows
  themselves remain, bounded by distinct templates).
- **Prompt deletion is explicit and audited.** `GET /api/v1/prompt/library`
  returns the user-created rows (`is_library=True`) and the built-in defaults
  (`is_library=False`, read-only). `DELETE /api/v1/prompt/{id}` only accepts
  `is_library=True` rows; internal pipeline rows and built-in defaults are
  refused. A library prompt used by a session returns `409` with
  the dependent sessions; `?cascade_sessions=true` deletes those sessions
  through `SessionDocumentService.delete_session()` before deleting the
  prompt. The FK cascade
  is still not trusted (SQLite foreign keys are off). A session counts as a
  dependent when a `rag_pipeline` points at the prompt, when its parameters
  carry a legacy `prompt_id`, or when its stored prompt component and template
  text match the library row. The last case ignores `language` and treats a
  copied template as a dependency, because that is how the session was seeded.
  If a user saves a template that already exists as an internal pipeline row,
  `POST /api/v1/prompt/` promotes that row to `is_library=True` and renames it
  instead of returning a duplicate error for a row the library did not show.

## Empty sessions

A RAG session is created with no documents, so several things have to cope with
an empty `documents` list:

- `IndexStatusService` reports a `no_documents` status, rather than promising an
  indexing run that cannot happen.
- `POST /generative-process/` refuses a chat turn on an empty RAG session
  (`RAGWorkflowSessionService.check_ready`, HTTP 400). That guard is
  load-bearing: without it `SetupService.build_pipeline` would create a chunk
  set over zero documents and fit a retriever on nothing, failing opaquely
  inside the vectorizer.

## Unregistered component references

A stored reference that names a component the registry does not hold, such as
one provided by a plugin that was uninstalled, fails loudly. It is never skipped or reported as not ready, and there is no fallback:

- `IndexStatusService` raises `RAGComponentNotFoundError` while it reports a
  session's index status.
- `RetrieverEvaluationValidationService.validate_recursive` raises
  `RAGReferenceValidationError` (a `ValueError`, so the API answers with a
  validation failure) for a nested language-model-judged `component` name that
  is not registered. `apply_defaults_recursive` leaves such a reference
  untouched, because the validation pass runs first and has already rejected it.
- `CleanupService` raises `RAGComponentNotFoundError` when it must classify a
  stored reference whose component is not registered.

Reinstall the plugin, or change the session's configuration, before these paths
can succeed.

## Loud failures in the retriever persistence path

These paths raise; none of them falls back to a default value:

- A dense retriever whose `embedding_model` reference is missing or malformed
  raises `RAGRetrieverMissingParameterError`.
- A cached retriever whose bridge record is missing raises `RAGRetrieverError`.
- `SequentialRetriever` with no children raises `RAGRetrieverEmptyChildrenError`
  from `score_chunks` and `retrieval_top_k`. The schema requires at least two children, so
  this only reaches a configuration built outside the schema.
- The base `BaseRetriever` raises `NotImplementedError` from `init_model`,
  `save` and `load`. Every unit retriever implements `init_model`; the sparse
  family implements `save` and `load` as well.
- `IndexStatusService` raises `RAGPipelineConfigError` when a session's
  `documents` entry is missing or is not a list, or when the chosen chunking
  model has no `params`. It never reads the documents as empty or the chunking
  params as `{}`.
- `IndexStatusService` raises `RAGReferenceValidationError` for a present but
  malformed stored retriever reference, and `RAGComponentNotFoundError` for an
  unregistered component, nested ones included. Neither is reported as
  not ready. An absent configuration (no retriever chosen, or an empty
  reference) is still not ready. A reference with only a component or only
  params is malformed and raises, and so does a composite whose children are
  missing or empty, since its schema requires at least one child. A failed
  lookup of a fitted row propagates instead of being reported as not ready.
- The `documents` key is not guaranteed on every stored session. Sessions
  created through the validation path always carry it (an empty list when no
  documents are attached). No migration adds it to sessions stored before that
  path, and the legacy-document backfill rebuilds it only for sessions that had
  legacy documents. A stored session without the key makes its index status
  raise `RAGPipelineConfigError`; it is not read as empty. Such a session needs
  its `documents` entry written, or it must be recreated.
- A failed dense setup removes the matrix folders it computed, since no row
  records them. Sparse fitted folders are content-addressed and may be shared,
  so a failed sparse save keeps its folder; a folder no row references is not
  reclaimed by this path.
- Dense matrix folders are content-addressed and written by path, so the
  existence check and the write are not atomic. Two sessions that write the
  same folder at the same moment can race. The window is narrow because a
  document belongs to one session, so sharing is rare. No lock is taken. A
  failed setup removes only the folders it wrote, so in that race it could
  remove a folder another writer has just started using.
- A dense retriever queried before its index exists, or without injected
  infrastructure, raises `RAGRetrieverError`, so callers handle one type.
