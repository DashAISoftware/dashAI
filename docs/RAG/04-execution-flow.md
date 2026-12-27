# End-to-End Execution Flow

## Step-by-Step

### 1. Session Creation

The user gives the session a name and picks an LLM (`pages/generative/RAG/RAGCreatePage.tsx`). Nothing
else is asked: chunking, retrieval and the prompt come from backend defaults,
and documents are attached once it exists.

Frontend calls `POST /api/v1/generative-session/` with
`workflow_name: "RAGWorkflow"`, the chosen `model_name` and the `parameters`
draft (which contains only `generation_model` at this point). The endpoint
resolves the workflow class, checks that the model fits the workflow's
`COMPATIBLE_COMPONENTS` task (`TextToTextGenerationTask`), and delegates the
parameters to `SessionValidationService`:

1. **Model & task validation**: the endpoint checks `model_name` and
   `task_name` exist in the component registry.
2. **Parameter normalization**: `normalize_payload()` transforms frontend-style
   property wrappers.
3. **Backend defaults**: `build_default_parameters()` fills `chunking_model`,
   `retriever_model` and `prompt` for the keys the caller omitted (an explicit
   `prompt_id` suppresses the default prompt). Anything sent explicitly wins.
4. **Prompt resolution**: if `prompt_id` is provided, it is resolved to a
   `{component, params}` ref **before** structural validation.
5. **Model-key structure validation**: with defaults applied, every model key
   (`prompt`, `chunking_model`, `retriever_model`, `generation_model`) must be a
   `{component, params}` mapping.
6. **Query transformation validation**: the optional `query_transformation`
   key is validated next. Absent, the stage stays disabled and is not stored. An
   explicit `None` disables it and is preserved, so a later `PUT` can turn an
   existing transformation off. A `{component, params}` dict enables the stage
   and must name a registered `BaseQueryTransformation` whose nested `prompt`
   (a `QueryTransformationPrompt` family member, checked against the family its
   schema field declares) and `llm_model` (a
   `TextToTextGenerationTaskModel`) refs are present and correctly typed. A
   caller-supplied nested prompt template is validated here; default
   transformation prompts may omit or blank theirs.
7. **Component existence**: `validate_component_refs()` recursively checks all
   components exist in the registry.
8. **Model defaults**: the picked generation model's omitted parameters are
   resolved from its schema, and the same happens for the transformation stage
   when enabled: the transformer's own placeholders plus its nested prompt's and
   nested LLM's. The nested LLM defaults to the function-calling Qwen3 8B
   reference at `temperature=0.1` (`merge_rag_helper_llm_params()`), and any
   explicit caller value wins.
9. **Recursive schema validation**: every `{component, params}` ref (including
   nested sub-components like the `vectorizer` converter inside
   `BM25Retriever`) is validated against its own `SCHEMA`. If any fails →
   HTTP 400. On this pass the default generation pair
   (`DefaultRAGGenerationPrompt`, `DefaultQARAGenerationPrompt`) and the
   transformation trio (`DefaultQueryRewritingPrompt`,
   `DefaultQueryExpansionPrompt`, `DefaultQueryDecompositionPrompt`) auto-inject
   `template` from a language-based `TEMPLATES` dict before being validated, so
   an absent or blank default template is never persisted. No other component
   auto-fills missing parameters.
10. **Documents**: a non-empty list is rejected; `documents` is set to `[]`.
    There is no session id to attach documents to yet.
11. **Prompt template validation**: validates the template against the
    component's declared required placeholders (for the generation prompt,
    `{input}` and `{chunks}`).

On success, a `GenerativeSession` record is persisted with:

- `workflow_name`: `"RAGWorkflow"`, the workflow the request named.
- `task_name`: `"TextToTextGenerationTask"`, derived from the workflow's
  `COMPATIBLE_COMPONENTS`, not supplied by the client. RAG is a workflow over
  the generic text-to-text task, so there is no `RAGTask` class.
- `model_name`: The generation model's component name (a
  `TextToTextGenerationTaskModel`). `RAGPipeline` is the model **class** the
  RAG job builds internally; it is not stored as `model_name`.
- `parameters`: The validated configuration dict, with `documents: []`. Prompts
  are stripped into `rag_session_prompt` bindings in the same transaction.
- `index_job_id`: `NULL`; the session starts unindexed.

### 2. Adding Documents

Documents belong to the Data module, so the session attaches them rather than
owning them. From the session, `RAGDocumentUpload` (`components/generative/RAG/RAGDocumentUpload.jsx`)
uploads one folder or several loose files: `POST /api/v1/documents/batch` creates
the optional `Folder` and every `DataDocument` placeholder atomically, then one
`POST /api/v1/job/` (`DocumentJob`) per file parses them. `AddFromDataDialog`
(`components/generative/RAG/AddFromDataDialog.jsx`) picks documents that have
already been parsed.

Either path attaches the selection through
`POST /api/v1/rag/sessions/{session_id}/documents`, which inserts the
`rag_session_document` links, discards the session's indexes, and rebuilds
`parameters["documents"]` with a history entry, so the pipeline, the chunk-set
signature and the index status all see the change. Detaching (`DELETE` on the
same route) removes only the link; the Data document stays. The session panel
groups the linked documents by their Data folder; a folder selection is a
snapshot of the documents it held at that moment, not a live link.

The user may also adjust the configuration at any point, through
`PUT /api/v1/generative-session/{id}/parameters`. Only the keys present in the
payload are validated and merged over the stored parameters (partial update);
sending `query_transformation: null` turns an existing transformation stage off.
`CleanupService.cleanup_orphaned_resources` then drops whatever the previous
configuration had fitted.

### 3. Indexing

Indexing runs **up front**, not as a side effect of the first message, so a
user who has just attached a document is not paying for it on their first
question. Every attach and detach calls the page's `startIndexing`
(`pages/generative/RAGSession/RAGSessionPage.tsx`), which posts

```
POST /api/v1/rag/sessions/{id}/index      → 202 Accepted
```

The endpoint is idempotent and coalescing: `no_documents`, `indexed` and
`indexing` all return the current state without enqueueing; an unindexed or
stale session gets a `RAGIndexJob` and `index_job_id` is set to its queue id.
While the status is `indexing` the page polls
`GET /api/v1/rag/sessions/{id}/index-status` every 1500 ms and updates the
per-document chips.

`RAGIndexJob` runs the indexing half of the setup only: documents → chunk set →
chunking → retriever → optional reranker. It never builds the generation LLM,
returns `{"chunk_set_id", "total_chunks"}`, and filters the session parameters
with the required model keys only (a `query_transformation` stage is irrelevant
to indexing). If eager indexing is skipped or fails, the first chat turn still
works: `SetupService.build_pipeline()` calls `build_index()` first, so the cost
simply moves into that turn.

### 4. Process Creation

When the user sends a message, the frontend calls
`POST /api/v1/generative-process/` with the input text. The endpoint asks the
session service (`RAGWorkflowSessionService.check_ready`) whether the session can
answer; a RAG session with no documents is refused with **400** and the
`NO_DOCUMENTS_MESSAGE`, because otherwise the job would fail deep inside the
retriever, fitting an index over no text. Otherwise the endpoint creates a
`GenerativeProcess` row, stores the prepared input rows and returns the process;
the frontend then dispatches a job through `POST /api/v1/job/`.

### 5. Job Execution

Huey picks up the job. `GenerativeJob` reads the session's `workflow_name`,
asks `services/workflows/__init__.py::job_name_for("RAGWorkflow")` for the job class and
runs `RAGJob`. The dispatch is a registry lookup, not an `if task == "RAGTask"`:
a new workflow registers its job in the same map. `RAGJob` then:

1. Setup session (`_prepare_turn`): loads the process and session rows, then
   builds the pipeline (`_build_turn_pipeline`). The session's parameters are
   materialized with their prompts from the prompt table
   (`PromptService.materialize_session_parameters`), then the whitelist
   `_RAG_PARAM_KEYS` (the required model keys plus the optional
   `query_transformation`) decides what reaches `RAGPipelineConfig`; other keys
   are dropped with a debug log. This is why `parameters["documents"]` has to be
   kept in step with the foreign key. A rebuild that created index rows runs the
   stale-index cleanup afterwards. The turn's history is loaded and the input is
   prepared for the task; the process is then marked started and its `progress`
   cleared, and the setup session commits.
2. Calls `SetupService.build_pipeline()`: documents → chunk set → chunking →
   retriever → LLM → prompt, then the optional transformer only when
   `query_transformation` is configured
   (`RAGModelsFactory.create_query_transformation`). The indexing half
   (`build_index`) stops before the generation LLM, and every LLM is a lazy
   proxy: the generation model, the transformation model and an
   agentic retriever's evaluation model are configured but not loaded, so
   assembly never loads LLM weights (retriever embedding models may still be built or loaded during indexing). Their parameters are still schema-validated
   during assembly, so a bad nested configuration fails there. Chunk sets and
   fitted retrievers are reused when their signature already exists, so only a
   changed configuration pays to re-index.
3. Runs `RAGPipeline.generate()` with a progress reporter that persists each
   stage payload on the process's `progress` column (best-effort: a failed write
   is logged and swallowed, never failing the turn), then hands the output to
   `RAGWorkflow.process_output()`. `generate()` first reports `transforming` and
   runs `_resolve_queries` when a transformer is configured; otherwise
   `_resolve_queries` returns the one-element `[message]`; a transformation
   failure or an empty query list aborts with `RAGPipelineRuntimeError`. It then
   reports `retrieving` with the resolved queries, retrieves once per query and
   merges the ranked lists round-robin, de-duplicating by
   `(document_id, document_position)`, builds the prompt (the optional
   `{queries}` placeholder receives the joined queries, or no transformed
   queries when the stage is off), reports `generating`, and calls the LLM.
   LLM-backed stages may decorate these payloads with an LLM-authored
   `message` and `justification`. The transformer can emit a `transforming`
   update, the pipeline forwards that narrative in the initial `retrieving`
   payload, and agentic retrievers emit further `retrieving` updates
   after each valid verdict. Those retriever updates omit `queries`; they are
   status updates, not a new query list. When the model supplies no narrative,
   the stage-only payloads are unchanged. BOTH the function-calling and the text
   route retry an unusable verdict (including arguments/output that cannot be
   parsed, or a verdict whose operations are all invalid) up to
   `function_call_max_trials` total attempts (default 3, capped at 10, counting
   the first) before the stage fails. Configuration errors such as
   `NotImplementedError` are not retried.
   **LLM lifecycle.** Every stage LLM is a lazy proxy that loads on stage
   entry and is closed on stage exit:

   - the transformer's model loads during `_resolve_queries` and is closed as
     soon as the transformation timing is taken;
   - the retriever's evaluation LLM loads on the first query of the retrieval
     stage and is closed when retrieval ends (composite retrievers close every
     child, including nested agentic ones);
   - the generation LLM loads after the prompt is built and is closed right
     after generation.

   An outer `finally` releases all three again as a safety net, so an early
   failure cannot leak a model, and cleanup errors never replace the stage
   error. Peak memory is the largest **top-level** stage model rather than the
   sum of the stages: the generation model, the retriever LLM and the
   transformer are never resident at the same time. Stage timings include the
   first-use model construction inside that stage and exclude that stage's
   teardown; `total_ms` includes all teardowns. A nested agentic retriever
   can still keep its parent and child evaluation models live together; see
   [known limitations](./05-known-limitations.md). The proxies survive the turn,
   so the next turn reloads whichever models it needs.

   The generation call runs with no database session open. The save session
   (`_save_turn_output`) then calls `RAGWorkflow.process_output()`, which
   serializes five typed rows in pipeline-chronological order:
   the `Queries` list, the chunk map (`Dict`), the retrieval `Trace` (per-query
   retriever node trees whose chunk refs join the `Dict` keys), the `Timings`
   object (per-stage wall-clock milliseconds), and the answer (`str`). The
   save session clears the `progress` column and marks the process finished.
   The `progress` column is also cleared when the turn errors or is cancelled
   (`fail_process` and `RAGJob._set_end_status` clear it).

### 6. Displaying the Answer

The frontend polls the process while the turn runs. `RAGChatProgress`
(`components/generative/RAGChatProgress.jsx`) renders
the current stage from `process.progress`: `loading_model` (a model is being loaded
into the cache), `transforming` (query rewriting), `retrieving` with the resolved
queries (which are shown in the status line), or `generating`. When the payload carries an LLM-authored `message`, it replaces
the localized stage line, and `justification` renders as a smaller secondary
line. A justification-only retriever update (which omits `queries`) renders the
justification itself. A null or unrecognized payload with no narrative falls
back to the generic waiting bubble. When the job is delivered, the chat renders the answer plus its
`referenceOutput` (the chunk map) and `traceOutput` (the retrieval trace), and
`SourcesDisplay` (`components/generative/SourcesDisplay.tsx`) shows the
referenced-document count with **Chunks** and **Pipeline** toggles. They expand
an inline `TraceChunksPanel` (`components/generative/RAG/TraceChunksPanel.jsx`): the Chunks view
lists the user message and the final chunks grouped by document with their
per-query provenance, and the Pipeline view shows the per-query selector, the
retriever trace trees, the selected chunk and the candidates discarded before
the answer. Clicking a trace chunk highlights it when it reached the answer, or
warns when it did not.

`GET /api/v1/rag/sessions/{id}/index-status` reports whether the documents are
indexed for the *current* configuration, distinguishing `no_documents`,
`not_indexed`, `stale` (indexed before, under a different configuration),
`indexing` (an indexing job is running now) and `indexed`. The message it
returns is already localized.
