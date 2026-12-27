# Testing, Verification and Debugging

This page is for whoever has to change the RAG module and prove that the change
is safe: how the backend suite boots, what each group of tests pins, how to run
one test, how to verify the frontend (which has no test runner), and how to
diagnose the failures that look like RAG bugs but are usually environmental.

It does not describe what the pipeline does; start at
[01-overview.md](./01-overview.md) for that.

## At a glance

| Concern | Where |
| --- | --- |
| RAG backend tests | `tests/back/RAG/` (93 modules plus `conftest.py`) |
| RAG-related migrations | `tests/back/migrations/` |
| Workflow dispatch tests | `tests/back/workflows/test_workflows_unit.py` |
| Workflow session service tests | `tests/back/services/test_workflow_session_services.py` |
| Document pipeline service | `tests/back/services/test_document_pipeline_service.py` |
| Shared fixtures | `tests/back/conftest.py` |
| RAG fixtures | `tests/back/RAG/conftest.py` |
| Frontend verification | `yarn lint`, `yarn typecheck`, `yarn build` |

## How the backend suite boots

Three fixtures in `tests/back/conftest.py` decide the environment:

- `test_path` is the **relative** `Path("tmp")`. Everything a test app writes
  (SQLite file, datasets, runs, RAG artefacts) lands under it. Because it is
  relative, the suite must be started from the repository root.
- `_migrate_the_database_once` builds a template database with every Alembic
  migration and copies it for each app whose database file does not exist yet,
  so a module does not pay for the full migration chain. If `DATABASE_URL` is
  set, the template is skipped and the configured database is used.
- `test_job_queue` creates a `HueyJobQueue` with
  `set_test_mode(immediate=True)`, so `job_queue.put(...)` runs the job
  synchronously instead of waiting for a consumer.

`tests/back/RAG/conftest.py` adds a module-scoped `client`:

```python
app = create_app(local_path=test_path, logging_level="ERROR")
job_queue.set_test_mode(True)          # immediate execution
_mark_download_required_components_present(app)
test_client = TestClient(app)
test_client.get("/api/v1/auth/launch")  # API secret cookie, as the frontend does
```

`_mark_download_required_components_present` writes placeholder artefacts under
`COMPONENT_PATH` for every component with `REQUIRES_DOWNLOAD`, so creating a
session does not need Hugging Face. GGUF components get a file matching their
`GGUF_PATTERN`; every other component gets a `config.json`. An autouse fixture
also monkeypatches `TextEmbeddingConverter.is_downloaded` to `True` and points
`_pretrained_source` at the model name, so a dense retriever can be selected
without a download. Nothing fakes the encoder
itself: a test that really encodes still fetches the checkpoint from the Hub.

The `client` fixture disposes the engine and removes the app's local directory
at module teardown. The `orm_db` fixture is the isolated alternative: an
in-memory SQLite with `Base.metadata.create_all`, no app, no Huey.

The RAG `conftest.py` also ships helpers that most modules reuse:
`rag_session_columns()`, `assert_rag_identity()`, `_create_rag_session()`,
`_create_data_document()`, `_insert_data_document()`,
`_add_document_to_session()`, `bm25_retriever_params()`, and the shared
`RAG_E2E_DOC_TEXT`. Use them instead of hand-building rows: they encode the
invariants the application depends on (`workflow_name="RAGWorkflow"`,
`task_name="TextToTextGenerationTask"`, `parameters["documents"]` mirrored from
the links, a `FINISHED` Data document with a real parsed folder).

### One test process per worktree

`TEST_PATH` is relative, and each client fixture deletes it. **Never run two
suites against the same working directory**, and never run a suite while a
`python -m DashAI` started from that directory is live: the second process wipes
the first one's database mid-run. Symptoms are phantom failures such as
`WinError 32` on `tmp/db.sqlite`, `table dataset already exists`, an online
migration that expects one row and finds zero, or a `409` "must be downloaded
first".

To run a suite while the application is using `tmp/`, start it from an isolated
directory with `PYTHONPATH` pointing at the repository root:

```bash
mkdir /tmp/rag-tests && cd /tmp/rag-tests
PYTHONPATH=/path/to/DashAI pytest /path/to/DashAI/tests/back/RAG -q
```

On Windows, use a separate `TEMP`-style directory and set `PYTHONPATH`
accordingly.

## Running the suite

```bash
# Everything RAG
pytest tests/back/RAG -q

# One module
pytest tests/back/RAG/test_RAG_pipeline_unit.py -v

# One test
pytest tests/back/RAG/test_RAG_session_validation.py::test_name -v

# A keyword across the RAG suite
pytest tests/back/RAG -k "reranker" -q

# Migrations and the cross-cutting services
pytest tests/back/migrations tests/back/services tests/back/workflows -q
```

`pytest` discovers the repository `pyproject.toml`/`pytest.ini` configuration;
there are no custom markers, no network marker and no opt-in for slow tests.
A test that needs a real checkpoint is a test that will download it.

### What each group pins

The RAG directory is organised by the layer it exercises, not by file name
prefix. The map below is the quickest way to find the test to extend.

| Area | Modules |
| --- | --- |
| Pipeline core | `test_RAG_pipeline_unit.py`, `test_RAG_pipeline_transformation.py`, `test_RAG_pipeline_lazy_lifecycle.py`, `test_RAG_pipeline_progress.py`, `test_RAG_pipeline_api_configs.py`, `test_rag_progress_utils.py` |
| Jobs and processes | `test_RAG_job_completes_flow.py`, `test_RAG_job_e2e.py`, `test_RAG_job_errors.py`, `test_RAG_job_progress.py`, `test_RAG_job_transformation_records.py` |
| Session API and validation | `test_RAG_session_flow.py`, `test_RAG_session_validation.py`, `test_RAG_strict_validation.py`, `test_RAG_session_configuration_api.py`, `test_RAG_session_transformation_api.py`, `test_RAG_workflow_sessions_api.py`, `test_session_configuration_references.py` |
| Setup and indexing | `test_RAG_setup_service.py`, `test_RAG_indexing.py`, `test_index_cleanup.py`, `test_chunk_set_ownership.py` |
| Chunking | `test_token_chunk_model.py`, `test_document_chunking.py`, `test_chunk_storage.py`, `test_chunking_presets.py` |
| Retrievers | `test_dense_retriever_converters.py`, `test_dense_retriever_id_space.py`, `test_sparse_retriever_converters.py`, `test_sparse_retriever_state.py`, `test_cross_encoder_retriever.py`, `test_similarity_metrics.py`, `test_retriever_expansion.py`, `test_retriever_identity.py`, `test_retriever_trace.py`, `test_retriever_categories.py`, `test_retriever_representation.py`, `test_retriever_schema_summary.py`, `test_retriever_presets.py` |
| Composite retrievers | `test_retrieval_pool.py`, `test_retriever_evaluation_validation.py`, `test_bridge_tree_cleanup.py` |
| Agentic retrievers | `test_agentic_retriever_unit.py`, `test_agentic_retriever_factory.py`, `test_agentic_retriever_prompts.py`, `test_agentic_reranker_retriever.py`, `test_agentic_reranker_prompts.py` |
| Query transformation | `test_RAG_query_transformation_unit.py`, `test_RAG_transformation_smoke.py`, `test_RAG_transformation_prompts.py`, `test_query_transformation_reranker.py`, `test_query_transformation_reranker_defaults.py`, `test_reranker_cleanup_combinations.py`, `test_reranker_review_followups.py` |
| Prompts and prompt library | `test_RAG_prompts.py`, `test_RAG_prompt_api_crud.py`, `test_RAG_prompt_api_hardening.py`, `test_RAG_prompt_bindings.py`, `test_RAG_prompt_library_api.py`, `test_RAG_prompt_scopes.py`, `test_RAG_prompt_session_integration.py`, `test_RAG_prompt_template_validation.py`, `test_RAG_prompt_updates.py`, `test_RAG_generation_prompt_queries.py` |
| LLM services | `test_llm_service_lazy.py`, `test_RAG_llm_service_collision.py`, `test_retrieval_llm_service.py` |
| Documents and sessions | `test_session_documents_api.py`, `test_session_document_model.py`, `test_session_document_service.py`, `test_session_service_deletion.py` |
| Cleanup | `test_cleanup_session_scope.py`, `test_deferred_fs.py`, `test_legacy_retriever_backfill.py`, `test_config_equality.py` |
| Export/import | `test_generative_session_package.py` |
| Defaults | `test_rag_defaults.py`, `test_RAG_update_download_gate.py` |
| Generic component API | `test_RAG_component_api_configs.py`, `test_retriever_categories.py` |

The migration directory covers the RAG schema changes specifically:
`test_store_rag_chunks_as_documents.py` (chunks moved from the database to
Arrow files), `test_add_rag_prompt_library_flag.py`, and
`test_rag_data_documents_migrations.py` (documents moved to the Data module).

### Conventions for new tests

- Prefer the module-scoped `client` and the helpers in `RAG/conftest.py` for
  anything that crosses the API, the database and the filesystem.
- Use `orm_db` for pure persistence assertions that do not need the app.
- Use `MagicMock(spec=...)` for the pipeline: `test_RAG_pipeline_unit.py` shows
  the pattern (`_valid_kwargs`, `_make_pipeline`, `_retriever_stub`). A
  retriever stub must return `(chunks, trace)`, never a bare list.
- Assert on exact status codes and on the error `detail` when the message is
  part of the contract (the frontend often branches on it).
- Never depend on a downloaded checkpoint for a unit test. If the behaviour
  needs an encoder, monkeypatch the converter instead of downloading.
- Clean up what you create under the test app; the fixture removes the app's
  local directory, not arbitrary paths.

## Frontend verification

The frontend has **no test runner**. `DashAI/front/package.json` declares
`start`, `build`, `preview`, `lint` and `typecheck`; no Jest suite is configured, and
the RAG components have no automated coverage.

```bash
cd DashAI/front
yarn lint         # eslint over .js/.jsx/.ts/.tsx
yarn typecheck    # tsc --noEmit
yarn build        # vite build
```

A RAG UI change is verified by those three commands plus a manual pass over the
affected flow. The flows worth re-running after a change to the configuration
panel, documents bar or trace panel are listed in the manual checklist below.

## Debugging

### Where the state lives

| What | Where |
| --- | --- |
| Database | `<LOCAL_PATH>/db.sqlite` (default `~/.DashAI/db.sqlite`) |
| RAG artefacts | `<LOCAL_PATH>/RAG/`: `chunk_sets/`, `sparse_retrievers/`, `embeddings/` |
| Data documents | `<LOCAL_PATH>/documents/<uuid>/` (`source/`, `document/`) |
| Component downloads | `<COMPONENT_PATH>/<ComponentName>/<repo>/` |
| Job queue | Huey's SQLite file under its storage path; `task_copy` is authoritative |
| Backend log | stdout of `python -m DashAI`; `--logging-level DEBUG` for detail |

### Failure signatures and their usual cause

| Symptom | Likely cause |
| --- | --- |
| `409` "must be downloaded first" on session create/update | The selected LLM/embedding/cross-encoder has no local artefacts. Download it from the component manager, or use the placeholder helper in tests. |
| `400` on `PUT /parameters` with a component name | The stored reference names a component that is not registered, or a nested `params` fails its `SCHEMA`. The message names the path. |
| `422` on `POST /sessions/{id}/index` | The stored retriever cannot be validated (usually a legacy or hand-edited configuration). Re-select the retriever in the panel. |
| `409` on index start with a prompt/config message | The session's prompt slot or a required model key cannot be resolved. Open the panel once and save. |
| Chat turn fails with "Failed during retrieval" | Retriever construction or `retrieve()` raised; the job error row carries the original message. Check the index status first. |
| Chat turn fails with "Failed during prompt formatting: Document with ID N not found" | `parameters["documents"]` and `rag_session_document` disagree. Files were removed outside the app, or a row was edited by hand. |
| `no_documents` never leaves `not_indexed` | The session has no links, or the documents are not `FINISHED`. |
| Status stays `indexing` forever | The queue job died. `index_job_id` is only a pointer; the queue's watchdog flips a dead task to `killed` within ~10 s, and the next index request overwrites the pointer. |
| `WinError 32`, `table ... already exists`, phantom `409`s | Two test suites, or a suite and a running app, share `tmp/`. See "One test process per worktree". |
| Trace panel shows false "discarded" chips | Retrieve-then-expand windows: a raw child ref is not a key of the references map even though its text is inside a kept unit. Documented in [19](./19-frontend-documents-and-trace.md#210-pitfalls-and-a-verified-bug-trace-side). |

### Inspecting a session by hand

The database is plain SQLite, so the quickest diagnosis is a query:

```bash
sqlite3 ~/.DashAI/db.sqlite \
  "select id, name, workflow_name, task_name, model_name, index_job_id
     from generative_session where id = 1;"

sqlite3 ~/.DashAI/db.sqlite \
  "select id, signature, session_id, parameters from rag_chunk_set
     where session_id = 1;"

sqlite3 ~/.DashAI/db.sqlite \
  "select prompt_id, slot_path, language from rag_session_prompt
     where session_id = 1;"
```

`generative_session.parameters` is JSON. It should contain `documents`,
`chunking_model`, `retriever_model` and `generation_model`, plus
`query_transformation` only when the stage is enabled. The prompt is not stored
there: the `rag_session_prompt` rows are the bindings, the API adds `prompt`
back when it materializes parameters, and `rag_pipeline.prompt_id` is only a
last-build snapshot.

On disk, the chunk set folder name is the `rag_chunk_set.id`:

```text
<LOCAL_PATH>/RAG/chunk_sets/<chunk_set_id>/<document_id>/text.arrow
<LOCAL_PATH>/RAG/chunk_sets/<chunk_set_id>/<document_id>/document.json
<LOCAL_PATH>/RAG/sparse_retrievers/sparse_retriever_id-<16 hex>/
<LOCAL_PATH>/RAG/embeddings/doc_id-<d>__content-<hash>__embedding_model_id-<m>/embeddings.npy
```

A missing `text.arrow` for a document the membership row claims is a corrupt
chunk set. Deleting the `rag_chunk_set` row (and the folder) makes the next run
re-chunk; the same is true for a sparse or embedding folder, which is rebuilt on
demand.

### Reading a job failure

A failed turn leaves:

- `generative_process.status = ERROR`;
- `generative_process.progress = NULL`;
- a `process_data` row of type `str` containing the error message (truncated to
  500 characters for the chat), while the job-level detail is truncated to
  2000 characters.

The queue's `task_copy` row carries the full traceback. `GET /api/v1/job/...`
and the frontend's job poller read from it.

## Manual checklists

### Backend smoke test (after a backend change)

1. Create a session with a downloaded LLM.
2. Attach a text document (`FINISHED`).
3. `POST /api/v1/rag/sessions/{id}/index` and watch `index-status` reach
   `indexed`.
4. Send one message. Confirm the five output rows in pipeline order:
   `Queries`, `Dict`, `Trace`, `Timings`, `str`.
5. Change `top_k` in the panel and save. Confirm the index is **not**
   invalidated and the next turn uses the new value.
6. Change the chunking model and save. Confirm the status becomes `stale` and
   the next index/turn re-chunks.
7. Delete the session. Confirm the chunk set, retriever rows, prompt bindings
   and on-disk folders are gone (or kept only if another session references
   them).

### Frontend smoke test (after a UI change)

1. `/app/generative/rag` creates a session and lands on
   `/app/generative/rag/sessions/:id`.
2. The left panel lists the attached documents grouped by Data folder; attach,
   detach and preview all work.
3. Upload a small folder: batch creation, one job per file, attach at the end,
   folder list refresh.
4. The configuration panel opens each section, shows the resolved parameters,
   marks dirty sections, discards, saves, and shows the stale-index notice
   after a chunking change.
5. The prompt library lists built-in and user prompts; create, fork, edit,
   delete with and without dependent sessions.
6. An answered turn shows the sources count and opens the Chunks and Pipeline
   views; clicking a chunk highlights it, clicking a discarded candidate warns.
7. Closing and reopening a session keeps the conversation and the saved
   configuration.

## Related documents

- [02-backend-architecture.md](./02-backend-architecture.md): services and
  factories the tests exercise.
- [05-known-limitations.md](./05-known-limitations.md): the behaviours that are
  intentional and should not be "fixed" by a failing expectation.
- [09-session-lifecycle-and-indexing.md](./09-session-lifecycle-and-indexing.md)
  Index states and invalidation rules used by the smoke test.
- [16-jobs-and-model-lifecycle.md](./16-jobs-and-model-lifecycle.md): job
  statuses, progress payloads and error truncation.
