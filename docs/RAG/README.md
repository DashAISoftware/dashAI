# RAG Module Documentation

DashAI includes a **Retrieval-Augmented Generation (RAG)** module for chatting
with documents. A session retrieves the parts of its documents that matter for
each message and asks an LLM to answer using them, citing the source chunks.

The pipeline has four fixed stages (Document Loading, Chunking, Retrieval and
Generation) plus two optional stages: a pre-retrieval **query transformation**
(rewriting, expansion or decomposition) and a **pool reranker** that reorders
the merged multi-query candidates. Indexing (loading, chunking and fitting the
retriever) runs ahead of the first message; a chat turn only retrieves and
generates.

```
Documents (Data module)
   → chunks                (chunking, fitted state)
   → queries               (optional transformation)
   → retrieved chunks      (retriever, optional reranker)
   → answer + chunk map + retrieval trace + timings
```

This documentation set describes the code in the working tree at commit
`1ca8cf52e` (2026-12-09). It is written for developers who need to change the
module, review it, or explain its design: it documents the decisions and the
sharp edges, not only the happy path.

## Documentation index

| # | Page | What it covers |
| --- | --- | --- |
| 01 | [Overview](./01-overview.md) | Pipeline stages, code map, component catalog (chunkers, retrievers, embeddings, prompts, LLMs), model reference tables. |
| 02 | [Backend architecture](./02-backend-architecture.md) | Layering, every service and factory, validation contract, pipeline internals, retriever hierarchy, persistence, parameters hash. |
| 03 | [Frontend architecture](./03-frontend-architecture.md) | Routes, session view, configuration panel, prompt editor/library, sources and trace UI, API layer, verification. |
| 04 | [Execution flow](./04-execution-flow.md) | End-to-end: session creation → documents → indexing → chat turn → job → answer and trace. |
| 05 | [Known limitations](./05-known-limitations.md) | Performance, concurrency, lazy-model memory, transformation and reranker caveats, validation gaps, deprecated patterns. |
| 06 | [Document processing](./06-document-processing.md) | Data-module ownership, six loaders, storage layout, upload/parse flow, converter pipelines, RAG loading, attach/detach, endpoints. |
| 07 | [Future work](./07-future-work.md) | Retrieval paradigms, transformation enhancements, OCR-in-loader, table extraction, document library, multimodal. |
| 08 | [Configuration help](./08-configuration-help.md) | The per-section help modal: interaction, content order, parameter explanations, unsaved-changes notice, localization. |
| 09 | [Session lifecycle and indexing](./09-session-lifecycle-and-indexing.md) | What a session row is, creation and defaults, resolved configuration, PUT semantics, index build, index status state machine, invalidation, deletion. |
| 10 | [Retrievers](./10-retrievers.md) | Retriever contract, identity/signature, trace contract, retrieve-then-expand, dense/sparse/cross-encoder internals, similarity metrics. |
| 11 | [Composite and agentic retrievers](./11-composite-and-agentic-retrievers.md) | Sequential, parallel, MMR, the agentic pool/verdict loop, single/ensemble/reranker, evaluation support modules. |
| 12 | [Query transformation](./12-query-transformation.md) | Rewriting/expansion/decomposition, function-calling and text routes, parser, parameters, optional reranker, validation, presets. |
| 13 | [Chunking and embeddings](./13-chunking-and-embeddings.md) | Chunk algorithms and provenance, chunk-set identity/caching, presets, embedding matrices, sparse fitted state, sharing and cleanup. |
| 14 | [Prompts and LLMs](./14-prompts-and-llm.md) | Prompt families and rendering, the prompt library (scopes, slots, copy-on-write), PromptService, LLM services and lazy loading. |
| 15 | [REST API reference](./15-rest-api-reference.md) | Every RAG-relevant endpoint: method, path, request fields, responses, statuses, errors. |
| 16 | [Jobs and model lifecycle](./16-jobs-and-model-lifecycle.md) | Workflow job dispatch, `RAGJob`/`RAGIndexJob`, processes and output rows, progress, failures, lazy LLMs, export/import. |
| 17 | [Database schema](./17-database-schema.md) | Every RAG table and column, relationships, JSON layouts, uniqueness/identity rules, cascades and migrations. |
| 18 | [Testing and debugging](./18-testing-and-debugging.md) | How the suite boots, what each test group pins, running a single test, frontend verification, failure signatures, manual checklists. |
| 19 | [Frontend: documents and trace](./19-frontend-documents-and-trace.md) | Deep dive on the document manager, upload state machine, the retrieval-trace payload and its visualization. |

## Reading paths

**New to the module.** 01 → 04 → 09 → 10 → 11 → 14. That is the pipeline, the
turn, the session/index lifecycle, retrieval, the advanced retrievers and the
prompt/LLM layer.

**Reviewing the design.** 01 → 02 → 05 → 09 → 10 → 11 → 12 → 13 → 14 → 16 → 17.
Each page ends with a design-decisions table, a sharp-edges list and a
where-to-change-what table.

**Working on the UI.** 03 → 06 → 19 → 08. The session view, the documents bar,
the upload dialog, the trace panel and the configuration help.

**Debugging a failure.** 18 → 09 (index status) → 16 (jobs and progress) →
05 (known limitations).

## Conventions used in these pages

- Code paths are relative to the repository root, for example
  `DashAI/back/services/RAG/setup_service.py`.
- Exact identifiers, constants, defaults, status codes and error messages are
  quoted as they appear in the code. When a value matters, the page names the
  file that defines it.
- "Chunk ref" always means the string `"<document_id>_<document_position>"`,
  the key shared by the chunk map (`Dict` row) and the retrieval trace.
- "Fitted state" means what a retriever computes from a corpus: the sparse
  vectorizer/matrix or the embedding matrices. It is content-addressed and
  shared, unlike the per-session chunk set.
- "Slot" means a prompt binding location (`generation`,
  `query_transformation.prompt`, `retriever_model.children[0].prompt`, ...).
- Code blocks with `tree`, `text` or `json` labels are illustrative; Python
  blocks are excerpts from the code, not runnable scripts.

## Glossary

| Term | Meaning |
| --- | --- |
| RAG | Retrieval-Augmented Generation: retrieve document chunks, then generate an answer conditioned on them. |
| Workflow | How a generative session runs a turn. RAG sessions use `RAGWorkflow`; the workflow also declares the components the session may use. |
| Task | What goes into and comes out of a model. RAG uses the generic `TextToTextGenerationTask`. |
| Chunk | A piece of a document: text, document id, position, page and optional `source_positions` for an expanded window. |
| Chunk set | The per-session identity of a chunking run: owner, documents, chunking configuration, unique signature. The chunks live in Arrow files. |
| Retriever | A component that scores and returns chunks for a query. Leaf (dense/sparse) or composite (sequential/parallel/MMR/cross-encoder/agentic). |
| Trace | A JSON tree of retriever nodes with the chunk refs each one returned; it never duplicates chunk text. |
| Reranker | A component that reorders candidates produced elsewhere: cross-encoder, MMR, agentic reranker, or the pool reranker of the transformation stage. |
| Query transformation | The optional stage that turns a message plus history into one or more search queries. |
| Preset | A named recipe for a section (chunking, retriever, query transformation) that the panel shows as a card. |
| Fitted state | Per-corpus output of a retriever (sparse matrix, embedding matrix), content-addressed and shared between sessions. |
| Lazy LLM | A proxy that resolves and validates an LLM configuration during assembly but constructs the backend only on first use, then releases it at stage end. |
| Coalescing (index) | The index endpoint returns the current state instead of enqueueing a second job when one is already running or the index is current. |
| Stale index | The session was indexed, but its documents or chunking configuration changed since. |
| Draft (prompt) | An internal, content-addressed prompt row created by a session's copy-on-write edit; hidden from the prompt library. |

## What this set does not cover

The generic generative module (inference sessions, non-RAG workflows, the model
manager) and the Data module (datasets, folders, notebooks) have their own
documentation. These pages describe them only where a RAG flow depends on them,
and link to the corresponding page instead of repeating it.
