# Frontend Architecture

## Routes

RAG is a standalone entry point of the generative module, not a step inside
generic session creation. All its routes are declared in
`DashAI/front/src/App.jsx` and wrapped in a `RAGScope`, which provides a
`GenerativeProvider` filtered to `workflowName: RAG_WORKFLOW_NAME`
(`"RAGWorkflow"`) so the shared session list stays separate. Route matching is
case-insensitive, so older `/RAG/...` links keep working.

RAG is identified by its **workflow**, not by its task: a RAG session stores
`workflow_name="RAGWorkflow"` and `task_name="TextToTextGenerationTask"`, while
`model_name` is the generation LLM the user picked. The task is the generic
text-to-text task, which is why the same task can also be used by other
generative workflows. See
[09-session-lifecycle-and-indexing.md](./09-session-lifecycle-and-indexing.md)
for what a session row contains.

| Path                               | Component        | Purpose                         |
| ---------------------------------- | ---------------- | ------------------------------- |
| `/app/generative/rag`              | `RAGCreatePage`  | Create a session (name + model) |
| `/app/generative/rag/sessions/:id` | `RAGSessionPage` | Documents, chat, configuration  |
| `/app/generative/rag/new`          | redirect         | → `/app/generative/rag`         |
| `/app/generative/rag/documents`    | redirect         | → `/app/generative/rag`         |
| `/app/generative/rag/prompts`      | `RAGPromptsPage` | Prompt library (create/delete)  |

**The entry point is the creation form.** Picking RAG in the hub lands on
a menu whose only remaining card was "new session", a leftover from when
documents and prompts sat beside it, so starting a session took two clicks.
Existing sessions are listed in the left panel of that same screen.

`/app/generative/sessions/:id` is served by `SessionRouter`, which loads the
session's `workflow_name`, resolves its canonical route and redirects a
non-inference workflow there. A RAG session therefore always ends up at
`/app/generative/rag/sessions/:id`, and an old link to the generic route keeps
working. The workflow-to-route map lives in
`components/generative/workflowEntryPoints.js`; a workflow absent from the map
falls back to the inference routes, so adding a standalone workflow is a
frontend-only change to that object plus its routes in `App.jsx`. If the
session cannot be loaded, `SessionRouter` renders `generative:rag.session.notFound`
instead of an empty view.

The redirects exist because there is no catch-all route: without them a bookmark
of `/rag/new` or of the removed documents page would render a blank page.

## The session view

`pages/generative/RAGSession/RAGSessionPage.tsx` is a three-panel layout:

```
LeftPanel
  SideBar
    LeftBarSearch              ← search, "Show" (documents / sessions) and model filters
    DocumentsSection           ← flex 1 1 55% when sessions are also shown
    SessionBar embedded        ← flex 1 1 45% when documents are also shown
CenterPanel
  GenerativeChat
RightPanel
  RAGConfigPanel
```

Two things about this shape are deliberate:

- **The search bar sits above the split.** `LeftBarSearch` filters both lists with
  one query, and its "Show" filter can hide either list. Both halves may shrink
  (`1 1 X%`, not `0 0 X%`) rather than forcing an outer scroll. The session list
  receives `homeRoute`, which is the way back to the RAG entry screen.

- **The chat is the only centre content.** Opening a session lands straight in
  the conversation, and adjusting retrieval or the model never takes it off
  screen. Reading a document happens in a modal for the same reason.

While a turn is in flight, `GenerativeChat` chooses between two status rows:
`RAGChatProgress` when `process.progress` resolves to a known stage or carries
an LLM narrative, and the generic waiting bubble otherwise. `RAGChatProgress`
maps `loading_model`, `transforming`, `retrieving` (queries joined by `"; "`) and `generating`
through `resolveRAGProgressText`. LLM-backed stages may add `message` and
`justification`; a message replaces the localized stage fallback, and the
justification renders as a smaller secondary line. A justification-only
retriever update (which may omit `queries`) renders the justification itself.
A null, unknown or malformed payload with no narrative resolves to null, so an
unrecognized stage can never leave the row blank. The backend resets `progress`
to null when the answer arrives, and the finished branch replaces the status
row.

`RAGBackCrumb` (`components/generative/RAG/RAGBackCrumb.tsx`) is page chrome for
the RAG entry screen (`RAGCreatePage`) and the prompt library (`RAGPromptsPage`).
The session page renders it only for the not-found state; during a session the
way back is the session list's `homeRoute` link.

## The configuration panel

`components/generative/RAG/RAGConfigPanel.tsx`, fed by
`GET /v1/rag/sessions/{id}/configuration` (typed `IRAGConfiguration`).

```
Fixed header:  session name (editable pencil) · description · index notices
Body:          five accordion sections, exactly one open at a time
Fixed footer:  context budget bar · "unsaved changes in …" · Discard · Save
```

- The five sections are **accordions**, in the order the pipeline applies them:
  `chunking_model`, `query_transformation`, `retriever_model`,
  `generation_model`, `prompt`. `chunking_model` starts open. Labels come from
  `configuration[key].section_name`, already localized by the backend, so the
  panel needs no translation keys of its own.
- An accordion header carries the localized section name, a one-line summary
  resolved from the saved configuration (`sectionSummary`), a warning dot when
  that section has unsaved edits, and the help button (see
  [08-configuration-help.md](./08-configuration-help.md)).
- **Every section body stays mounted**, hidden while collapsed: MUI's collapse
  does not unmount its children. That matters because `GeneratorPicker` reports
  through a callback whether the selected model can actually run, so a section
  the user never opened would otherwise leave Save enabled for a model that
  cannot answer.
- One Save sends the **whole draft**, because edits can be hidden in a
  collapsed section and a per-section save would drop them. The endpoint merges
  the draft over the stored parameters and the panel re-seeds the draft from the
  response, because saving normalizes values backend-side (for example the RAG
  defaults written into nested LLM parameters).
- Because collapsed sections hide pending edits, each edited header gets a dot,
  a line above Save names the dirty sections, and Discard restores the last
  saved draft.
- The footer's context-budget bar is computed by the backend from the session's
  saved configuration (`SessionConfigurationService._context_budget`; chunks
  counted with their expansion window, the prompt priced by characters, and
  `context_window` and `max_tokens` taken from the generator's schema when not
  stored) and shown through `contextSpace.availableChars`: it turns red and shows an
  explanation when the configuration cannot fit the model's window.
- The panel refuses to load a session whose `chunking_model` or
  `retriever_model` is not a valid `{component, params}` reference, and names
  the invalid sections instead of guessing a fallback.

### State and save flow

The panel keeps two objects:

- `draft`: the editable copy, seeded from `session.parameters` with the five
  sections (`query_transformation` normalised to `null` when absent, `prompt`
  and `generation_model` to empty references when missing).
- `savedDraft`: the last configuration the backend confirmed.

`dirty` is a deep comparison of the two (`configEquality.deepEqual`), and
`dirtySections` is the same comparison per section. The panel uses a stable
reference (`useStableConfig`) for the retriever so a re-render does not re-run
the download check, and it verifies the retriever's nested downloads through
`getRequiredDownloads({retriever_model})`, re-checking when any download state
changes and blocking Save with a `mustDownloadNested` message when something is
missing.

`handleSave` sends the **whole draft** to
`PUT /api/v1/generative-session/{id}/parameters` (through
`updateGenerativeSessionParams`), then:

1. Merges the returned `parameters` over the draft it sent, so the forms show
   the normalized stored values (nested defaults are filled backend-side).
2. Adopts the stored value only for sections the user did **not** edit while
   the request was in flight; a section edited during the save keeps the newer
   draft and stays dirty for the next save. The functional `setDraft` updater
   makes that check atomic.
3. Refetches `GET /rag/sessions/{id}/configuration` so the summaries, preset
   labels and context budget describe what was stored, shows a success
   snackbar and calls `onSaved` (the page bumps the parameters version, refetches
   the session list and calls `startIndexing`).

A failed load shows an error alert with a retry action instead of an infinite
spinner. Session name and description are edited separately through
`PATCH /generative-session/{id}`; the panel trims the name and refuses an empty
one with `rag.validation.nameRequired`.

Preset matching is client-side (`presetMatching.findMatchingPreset`): chunking
ignores no keys, the retriever ignores `top_k` only, and any other difference
makes the section "custom". The Top K slider is shared by the preset cards, so
moving it keeps the preset selected and re-fetches the recipes for the new
value (`getRetrieverPresets(presetTopK)`); a value the slider cannot show is
clamped so the advanced dialog and the slider cannot disagree.

### Query transformation

The `query_transformation` section is optional: it holds a `{component, params}`
reference, or `null` when the stage is off. `QueryTransformationPicker` owns its
own option loading, so the panel only wires the section.

- The enable switch is disabled while it is off and the technique list is loading,
  has failed to load, or is empty. Turning it on applies the first technique;
  turning it off writes `null`.
- The techniques are a `PresetList` over the registered transformers.
  A technique is matched on `component` alone, because the server fills each
  transformer's `params` with defaults that differ from the empty `{}` a card
  seeds.
- Enabling builds the `{component, params}` reference the PUT expects: the
  generator declared by the transformer schema's `llm_model` placeholder when it
  is downloaded, otherwise the first downloaded generator (`resolveEnableGenerator`;
  when none is downloaded the stage refuses to enable), and the technique's `default` prompt with
  `language: "en"`. Both are seeded because the backend validates them when the
  stage is enabled; everything else is left to the server.
- If the saved component is not registered, an info alert names it and
  the remaining technique cards stay available to pick a replacement.
- The Advanced button (disabled while the stage is off) opens
  `QueryTransformationAdvancedModal`, which renders the nested LLM parameters
  from the backend schema through `FormSchema`, and the transformer's own
  parameters (prompt included) through `FormSchemaWithPrompts`, whose prompt
  selector only offers the technique's prompts.
- The section summary shows the backend's `display_name` when the draft is
  enabled and the "off" label when it is `null`.

`PresetList` (`components/generative/RAG/PresetList.tsx`) renders the chunking and
retrieval presets, and the query transformation techniques, as a list of rows.
Each row is a `role="button"` with `aria-pressed`, operable from the keyboard
(Enter/Space). The active row has a primary accent bar and a check icon, and an
info button opens `PresetInfoDialog`. It does not reuse `ComponentSelector`: the
search field, category chips and download controls it also brings do not apply
to a preset recipe.

## The prompt

`components/generative/RAG/PromptEditor.jsx` edits the session's own template.
The session still owns the text it sends: Save writes the whole draft, so a
half-finished template never reaches the pipeline. The registry's built-in
templates (`getDefaultPrompts`) seed the editor, and the "Saved prompts" select
seeds it from a template stored in the prompt library.

The prompt library is `/app/generative/rag/prompts` (`RAGPromptsPage`). It lists
the user-created library rows and the built-in defaults (`is_default` rows,
tagged "Built-in" and not editable) from every prompt family:
generation, query transformation and retrieval evaluation. Type
and subtype selects filter the list (for example "Query transformation" +
"Rewriting", or "Retrieval" + "Agentic reranker"). It shows the sessions using
each one and supports create, edit and delete; built-in rows are duplicated instead of
edited. Deleting asks for confirmation. When sessions use the prompt, the dialog
names them and offers two choices: delete them too
(`DELETE /api/v1/prompt/{id}?cascade_sessions=true`) or keep them and detach the
prompt (`detach=true`). Internal draft rows never
appear and cannot be edited or deleted from this page. Editing a library row
updates every session bound to it; editing a prompt from a session creates a
copy-on-write draft instead (see
[14-prompts-and-llm.md](./14-prompts-and-llm.md)).

The create dialog asks for a type, a subtype when the type has one, a name and
a template. It has no "Start from" or "Seed language" controls, so it cannot
look like it edits a built-in. The type/subtype pair selects the concrete
`Custom*` prompt class, and placeholder validation is driven by that class's
metadata. To reuse an existing template, the details panel offers "Copy
template" (to the clipboard) and "Use as base" (opens a new prompt with the
same type/subtype and template pre-filled).

`HighlightedTextarea`, `PlaceholdersList` and `renderTemplateWithHighlights` are
reused. The textarea keeps its highlight backdrop aligned by sharing one grid
cell with the input, and leaves the native placeholder visible rather than
drawing a second copy over it. A template missing `{chunks}` or `{input}` marks
its tab and blocks Save.

## Deleting a document

The Data module's document confirmation reads `document.sessions` from
`GET /api/v1/documents/`. When a RAG session uses the document, the warning
names the sessions that will also be deleted; `useDocuments.deleteDocumentById`
then calls `DELETE /api/v1/documents/{id}?cascade_sessions=true`. Without the
cascade flag the backend still refuses with `409` and the same session list, so
a stale page cannot delete dependent sessions silently.

## Sources and the retrieval trace

Each answered RAG turn with references or a trace renders `SourcesDisplay`
under the answer (`GenerativeChat.jsx` checks
`message.referenceOutput || message.traceOutput`). It reports the number of
distinct documents and offers two toggles, **Chunks** and **Pipeline**, that
expand an inline `TraceChunksPanel` below the header with that turn's
`userMessage`, `trace` (`message.traceOutput`) and `references`
(`message.referenceOutput`). The **Pipeline** toggle is disabled when the trace
has no renderable entry. The panel can be minimized with its X, by clicking the
active toggle again, or with Escape.

When the trace has at least one renderable entry, the panel holds two views,
both kept mounted so chunk expansion and query selection survive a view switch:

- **Chunks**: the final reference chunks grouped by document, with a heading
  that counts chunks and documents and a per-document count. Each card carries
  its provenance ("Found by <retriever> (query N)"), derived from
  `computeProvenance`, plus copy and open-document actions. Bodies longer than
  480 characters collapse behind Show more / Show less, clamped to eight lines.
- **Pipeline**: a one-line summary of whether the query was transformed and
  how many candidates survived (kept vs. total, from `collectTraceStats`), a
  selected-chunk panel (or a hint), a per-query selector ("All" plus one chip
  per query when there are several), one `RetrieverTraceTree` per query (plus
  the pool-reranking tree in the "All" view), and
  the discarded candidates as chips. Clicking a surviving tree chunk
  highlights its final card and fills the selected-chunk panel; clicking a
  discarded one raises a warning snackbar instead. The selected-chunk panel
  carries its own close action, which clears the selection and returns focus to
  the panel body.

`RetrieverTraceTree` mirrors `CompositeRetrieverBuilder`'s geometry: composite
nodes in teal, leaves in brown, each node's own chunks indented beneath it
with cross-encoder scores inline and children rendered recursively.

`traceUtils.js` holds the pure derivations (`isQueryTransformed`,
`filterRenderableEntries`, `groupReferencesByDocument`, `collectTraceStats`,
`computeDiscardedRefs`, `computeProvenance`, `getDocumentTitle`,
`resolveChunkLabel`), so the panel only handles layout and interaction.

Legacy answers degrade rather than break. With no trace (`null`, a non-array,
or entries whose `retriever` is not an object), the panel drops the two views
and renders a single column of the user message and final chunks. An empty or
absent reference map shows the chunks empty state and leaves the tree rows
non-interactive. The view and query selection reset only when the panel closes
and reopens, not when polling rebuilds the props, and a selection that falls
outside a shrunken trace falls back to the All view.

## Creating a session

`pages/generative/RAG/RAGCreatePage.tsx` is what `/app/generative/rag` renders,
and it asks for a name and a model. Documents are attached from the Data module
once it exists. Only the generation model is sent at creation; the remaining
stages load from the backend's resolved configuration in the session view, with
query transformation starting off.

"Back" on this page leaves RAG for the generative hub, because this page is the
RAG root, since there is no menu above it to return to.

## Advanced configuration

In `pages/generative/RAGSession/advanced/`:

- `ChunkingAdvancedModal` / `ChunkingConfigurationStep`
- `RetrieverAdvancedModal` / `RetrieverConfigurationStep`
- `GeneratorAdvancedModal` / `GeneratorConfigurationStep`
- `QueryTransformationAdvancedModal`: the nested LLM parameters, rendered from
  the transformer schema, and the transformer's own parameters (prompt
  included)
- `CompositeRetrieverBuilder`: the composite retriever tree editor.

The editors share `RAGAdvancedDialog`: one title row with a close control, one
scrolling divided body and one action row, so moving between chunking,
retriever, generator and query transformation never moves the controls. The
prompt editor's expanded view and the nested prompt dialog use the same shell.

### Prompt-typed schema fields

Schemas that declare prompt properties, namely the LLM function-calling retrievers
(`AgenticRerankerPrompt`, `AgenticRetrieverPrompt`) and the query transformers
(`QueryTransformationPrompt` and its techniques), are rendered by
`components/generative/RAG/FormSchemaWithPrompts.jsx` instead of `FormSchema`.
It is a drop-in alternative with the same props: it walks the schema in
declaration order, draws each prompt key as a same-level card (component
selector, highlighted template preview, create/edit actions) at the position
that key declares, and delegates every other run of fields to
`FormSchemaRenderFields`, so optimizers, unions, nested component references,
relevance rules and autosave behave exactly as before. Prompt cards honour the
schema's relevance rules too: a hidden prompt is not rendered and a disabled one
keeps its card but cannot be edited.

`PromptFieldCard` reads the current selection from the field value (canonical
`{component, params}` or the legacy subform shape) through `promptSchema.js`,
which also resolves built-in templates per language, required placeholders and
the concrete default prompts. Only prompts with built-in templates populate the
selector; the generic custom classes are reached through the **New prompt**
action instead of being listed as if they were implementations.
`PromptTemplateDialog` writes the template that
is stored in that same ref: it edits the session's own prompt (a
copy-on-write draft on the session, see
[14-prompts-and-llm.md](./14-prompts-and-llm.md)) and never rewrites a prompt
library row in place. Library rows are edited only from the prompt library page.
`usePromptOptions` loads the children of the declared parent, so a schema gains
the richer prompt editor without per-schema prompt code.

## API layer

| Endpoint                                                          | Purpose                                            |
| ----------------------------------------------------------------- | -------------------------------------------------- |
| `/api/v1/generative-session/`                                     | Session CRUD                                       |
| `/api/v1/generative-session/{id}/parameters`                      | Configuration (whole-set)                          |
| `/api/v1/generative-process/`                                     | A chat turn                                        |
| `/api/v1/job/`                                                    | Background jobs (document ingestion)               |
| `/api/v1/rag/sessions/{id}/documents`                             | A session's documents (list, attach, detach)       |
| `/api/v1/documents/{id}`                                          | Document metadata for the preview                  |
| `/api/v1/documents/{id}/content`                                  | Document preview content                           |
| `/api/v1/documents/{id}/outline`                                  | Document preview outline                           |
| `/api/v1/rag/sessions/{id}/configuration`                         | Resolved configuration                             |
| `/api/v1/rag/sessions/{id}/index-status`                          | Whether documents are indexed                      |
| `/api/v1/rag/sessions/{id}/index`                                 | Start or refresh indexing                          |
| `/api/v1/rag/chunking-presets`                                    | Chunking preset recipes                            |
| `/api/v1/rag/retriever-presets`                                   | Retriever preset recipes (optionally `?top_k=`)    |
| `/api/v1/rag/query-transformation-presets`                        | Query transformation technique recipes             |
| `/api/v1/component/{name}/children?recursive=true`                | Child components (retrievers, chunkers, prompts)   |
| `/api/v1/component/?related_component=TextToTextGenerationTask&select_types=GenerativeModel` | Generator components |

## Verification and tests

The frontend is built with **Vite** and has **no test runner**: `package.json`
declares `start`, `build`, `preview`, `lint` and `typecheck` only, there is no
`test` script, no test file and no `src/test-utils`. No Jest suite covers `SourcesDisplay`, `GenerativeChat`, `TraceChunksPanel` and
`traceUtils`, and the document manager and upload components have no automated
coverage.

A frontend change is verified with:

```bash
cd DashAI/front
yarn lint
yarn typecheck
yarn build
```

plus a manual pass over the affected flow. The backend side is covered by
`tests/back/RAG/` (81 modules); see
[18-testing-and-debugging.md](./18-testing-and-debugging.md) for what each
suite pins and how to run a single test.
