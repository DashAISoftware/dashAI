# Chunking and Fitted Artefacts

This page describes how RAG turns parsed documents into chunks, and how the
artefacts fitted on those chunks (sparse matrices, embedding matrices) are
stored, shared between sessions and invalidated. It is the reference for anyone
changing the chunking layer, adding an embedding model, or debugging why an
index was or was not rebuilt.

Two layers are involved, and they answer different questions:

- **Chunking**: a pure text transformation. `BaseChunkingModel.chunk()` takes
  a parsed `DashAIDocument` and returns a document whose items are chunks.
  Nothing is persisted here; the service around it does that.
- **Fitted artefacts**: what a retriever derives *from* chunks: BM25/TF-IDF
  state and per-document embedding matrices. These are content-addressed on
  disk and reference-counted by database rows.

The split matters because the two have different sharing rules: a **chunk set
belongs to one session**, while its **fitted artefacts are shared by content**.
The rest of this page explains why, and what that implies when configuration
changes.

Storage at a glance (`<RAG_PATH>` is the `RAG_PATH` setting):

```text
<RAG_PATH>/
├── chunk_sets/
│   └── <chunk_set_id>/                 one folder per session-owned chunk set
│       └── <document_id>/              one folder per data_document
│           ├── text.arrow              content/position/page/kind/attrs columns
│           └── document.json           version, metadata, content_counts
├── sparse_retrievers/
│   └── sparse_retriever_id-<16 hex>/   content-addressed, shared
│       ├── tfidf_vectorizer.pkl        (TF-IDF) or bm25_vectorizer.pkl (BM25)
│       ├── tf_idf_matrix.pkl           (TF-IDF) or bm25_tf_matrix.pkl + bm25_matrix.pkl
│       └── matrix_row_to_chunk_id.pkl  (TF-IDF) or bm25_row_to_chunk_id.pkl
└── embeddings/
    └── doc_id-<d>__content-<16 hex>__embedding_model_id-<m>/
        └── embeddings.npy              (rows, dim) float32, one row per chunk
```

---

## 1. The chunking contract

### 1.1 Two methods, one hook

`BaseChunkingModel` (`DashAI/back/models/RAG/chunking_models/base_chunking_model.py`)
is an abstract `ConfigObject` with `TYPE = "ChunkingModel"` and
`CHUNK_UNIT = "characters"`. It defines exactly one abstract method and one
concrete template method:

```python
@abstractmethod
def chunk_text(self, text: str) -> List[str]: ...

def chunk(self, document: DashAIDocument) -> DashAIDocument: ...
```

A chunker therefore implements **only text splitting**. `chunk()` owns
everything else: which items participate, how they are joined, how the
piece is located in the source, and what provenance is attached. That is why
the three built-in chunkers are 20–70 lines each: none of them knows about
pages, positions or `DocumentItem`s.

`CHUNK_UNIT` tells the rest of the backend what `chunk_size` counts. Only
`TokenChunkModel` overrides it (`"tokens"`); the session configuration service
reads it (`getattr(entry["class"], "CHUNK_UNIT", "characters")`) to decide
whether a chunk size is already a token count or must be divided by the
characters-per-token estimate for the context budget.

Construction is uniform: each subclass copies its own parameters out of
`kwargs` and then calls `super().__init__(**kwargs)`, which runs
`ConfigObject.validate_and_transform` → `SCHEMA.model_validate(kwargs)` and
stores the validated dict as `self.parameters`. Every chunker field is
**required**; `placeholder=` in `schema_field()` is only a form seed kept in
`json_schema_extra`, never a pydantic default. A missing key therefore raises
`KeyError` from `kwargs[...]` before validation even runs.

### 1.2 Provenance assembly

`chunk()` (`base_chunking_model.py:53-107`) is the whole contract. In order:

1. **Filter to text.** `items = [item for item in document.items() if item.type is Text]`.
   `DashAIDocument.items()` returns every item across content types in reading
   order, so images are dropped and order is preserved. The test is `is Text`,
   not a name comparison.
2. **Join.** `text = SEPARATOR.join(item.content for item in items)` with the
   module constant `SEPARATOR = "\n\n"` (two characters). Separators exist
   *between* items only.
3. **Offset table.** `starts[i] = Σ_{j<i} (len(content_j) + len(SEPARATOR))`.
   The trailing separator of the last item is counted in the running offset
   but never materialised.
4. **Split.** `chunk_text(text)`, skipped entirely when the joined text is the
   empty string (`for piece in self.chunk_text(text) if text else []`). A
   whitespace-only document is *not* empty and does reach the chunker.
5. **Locate forward.** `found = text.find(piece, cursor)`, then
   `cursor = found + 1`. The search is monotonic and never re-scans before the
   previous match, so duplicated paragraphs are attributed in document order.
   A piece that cannot be found (or an empty piece) falls back to the current
   `cursor`; nothing raises.
6. **Cover.** `covered = _covered_items(items, starts, start, start + len(piece))`.
7. **Emit.** One `DocumentItem` of kind `"chunk"` per piece:

   ```python
   DocumentItem(
       type=Text,
       content=piece,
       page=pages[0] if pages else None,
       kind=CHUNK_KIND,                       # "chunk"
       attrs={
           "pages": [pages[0], pages[-1]] if pages else [None, None],
           "sources": [item.position for item in covered],
       },
   )
   ```

   where `pages = [item.page for item in covered if item.page is not None]`.

8. **Wrap.** `DashAIDocument.from_items(chunk_items, metadata={...})`, which
   assigns `position = 0..n-1` in chunk order and writes
   `metadata = {"chunker": type(self).__name__, "chunker_params": dict(self.parameters)}`.
   `ChunkingService` later adds `source_document_id`.

`attrs` is validated when the document is built: the `"chunk"` element kind
declares `pages` as a `[first, last]` pair of 1-based pages or `None`
(`_is_page_pair`) and `sources` as a list of item positions `>= 0`
(`_is_positions`) in `DashAI/back/dataloaders/classes/document_elements.py`.
A page `0` or a negative position would raise `ValueError` there.

### 1.3 What `_covered_items` decides

`_covered_items(items, starts, start, end)` (`base_chunking_model.py:110-146`)
answers "which source items does this span touch?" with two rules:

- `first = max(bisect_right(starts, start) - 1, 0)`: the item containing the
  span's first character.
- If the span starts **in the separator gap** after that item
  (`start >= starts[first] + len(content)`, which deliberately ignores the
  two-character separator) **and** the next item begins before the span ends,
  shift to the next item.
- Then append every following item whose `starts[index] < end`.

The result always contains at least one item when the document has text, even
for a zero-length span. Worked example: items `A="abc"` (page 1), `B="def"`
(page 2): `starts=[0,5]`, joined text `"abc\n\ndef"`.

| Span | Covered | `page` | `pages` | `sources` |
| --- | --- | --- | --- | --- |
| `(0, 4)` | `[A]` | 1 | `[1, 1]` | `[0]` |
| `(4, 7)` | `[B]` | 2 | `[2, 2]` | `[1]` |
| `(0, 7)` | `[A, B]` | 1 | `[1, 2]` | `[0, 1]` |

Because `pages` filters out `None`, a chunk that starts on a page-less item and
ends on paged ones reports the first page it actually knows about. `pages` is a
pair of the first and last **non-`None`** pages, not a contiguous range.

### 1.4 The `Chunk` object

`DashAI/back/models/RAG/documents/chunk.py` defines the object retrievers see.
It is a plain mutable class, not a dataclass, and computes one field on
construction:

```python
Chunk(id, document_id, document_position, text,
      page=None, source_positions=None)
```

| Field | Type | Meaning | Origin |
| --- | --- | --- | --- |
| `id` | `Optional[int]` | Ordinal of the chunk **inside its chunk set** | Assigned by `ChunkingService.read_chunks` |
| `document_id` | `int` | `data_document` primary key | `rag_chunk_set_document.document_id` |
| `document_position` | `int` | 0-based position within the document | Arrow `position` column |
| `text` | `str` | Chunk content | Arrow `content` column |
| `page` | `Optional[int]` | Page of the item the chunk starts in | Arrow `page` column |
| `source_positions` | `Optional[Tuple[int, ...]]` | Positions concatenated into an **expanded** chunk | `None` for every stored chunk |
| `hash` | `str` | SHA-256 hex of `text` (`models/RAG/utils.py::hash_function`) | Computed in `__init__` |

Two properties are load-bearing:

- **`id` is an ordinal, not an identity.** It is recomputed on every read as a
  running counter over documents sorted by `document_id`, then positions in
  ascending order. It is stable for a given chunk set and document set, and
  shifts as soon as either changes. Retrievers use it as an array index into
  their matrices; anything durable should key on
  `(document_id, document_position)` or `hash` instead.
- **`source_positions` marks an already-expanded chunk.** It is `None` for
  every stored chunk. Retrieve-then-expand (`BaseRetriever`) builds the widened
  unit as a new `Chunk` with `id`, `page` and `document_position` of the first
  covered chunk, `text` the joined window, and `source_positions` the tuple of
  positions. `None` is how a second expansion is prevented.

`hash` is used by `build_corpus_content_hash` and by nothing else in the read
path; it is never persisted.

### 1.5 What survives a round trip

`text.arrow` stores five columns: `content` (string), `position` (int64, not
null), `page` (int64, nullable), `kind` (string, not null), `attrs` (JSON
string, not null). `read_chunks` reads only the first three. Therefore:

| Persisted | Read back into `Chunk` | Consequence |
| --- | --- | --- |
| `content` | `text` | n/a |
| `position` | `document_position` | n/a |
| `page` | `page` | n/a |
| `kind` | no | Always `"chunk"`; no need to read it |
| `attrs.pages` | no | Multi-page span lost on reload |
| `attrs.sources` | no | Source items cannot be recovered from storage |

The document-level metadata (`chunker`, `chunker_params`,
`source_document_id`) is written to `document.json` and is currently
**write-only provenance**: nothing in the backend reads it back.

---

## 2. The chunkers

All three are registered in
`DashAI/back/initial_components.py::get_initial_components()` under the comment
`# Chunking Models`, and exported by
`DashAI/back/models/RAG/chunking_models/__init__.py`. Registry keys are the
class names.

### 2.1 `CharacterChunkModel`

File: `DashAI/back/models/RAG/chunking_models/character_chunk_model.py`.
The default choice in the UI, and the base of every preset, because it needs no
download.

| Parameter | Type / constraint | Placeholder | Effect |
| --- | --- | --- | --- |
| `chunk_size` | `int_field(gt=1)`, strictly `> 1` | `500` | Window width in characters |
| `chunk_overlap` | `int_field(gt=0)`, strictly `> 0` | `50` | Characters repeated between chunks |

Both fields carry multilingual `alias`/`description` (en, es, pt, de, zh). A
`field_validator` on `chunk_overlap` rejects `v >= chunk_size` with
`ValueError("chunk_overlap must be less than chunk_size. Got chunk_overlap=… and chunk_size=…")`.

The algorithm is a fixed-stride walk:

```python
start = 0
while start < len(text):
    end = min(start + chunk_size, len(text))
    chunks.append(text[start:end])
    if end == len(text): break
    start += chunk_size - chunk_overlap        # stride
```

Exact overlap semantics, where `S = chunk_size` and `O = chunk_overlap`:

- The stride is `S - O`, so chunk *k* starts at `k * (S - O)`.
- Between two **full** chunks the shared text is exactly `O` characters:
  `end_k - start_{k+1} = (start_k + S) - (start_k + S - O) = O`.
- The **final** chunk is `text[k*(S-O) : len]`. It is truncated when
  `k*(S-O) + S > len`, and because the loop only reaches chunk *k* when the
  previous chunk was not truncated (`len > (k-1)*(S-O) + S`), its overlap with
  the previous chunk is `len - k*(S-O) > O`. **The last chunk always overlaps
  more than `chunk_overlap`, never less.**
- A text with `0 < len <= S` produces one chunk containing the whole text.
- An empty text produces no chunks (`[]`).

There is no whitespace or word-boundary logic: cuts land on any character. The
runtime `RAGChunkingOverlapError` guard in `chunk_text` duplicates the schema
check; it only fires if an instance is mutated or built without validation.

Note that `gt=0` makes zero-overlap character chunking **inexpressible** through
the API, even though the loop supports it.

### 2.2 `RecursiveCharacterChunkModel`

File: `DashAI/back/models/RAG/chunking_models/recursive_character_chunk_model.py`.

| Parameter | Type / constraint | Placeholder | Effect |
| --- | --- | --- | --- |
| `chunk_size` | `int_field(gt=1)` | `1000` | Maximum characters per emitted chunk |
| `chunk_overlap` | `int_field(ge=0)`, zero allowed | `100` | Overlap, used **only** by the force-split fallback |
| `separators` | `list_field(string_field(), min_items=1)` | `["\n\n", "\n", ".", " ", ""]` | Ordered hierarchy |

Like the character schema, these fields carry multilingual `alias=` labels, and
the same `chunk_overlap < chunk_size` validator applies. The class has **no
`DESCRIPTION`**, only `DISPLAY_NAME`.

Recursion (`chunk_text` → `_split_text` → `_recursive_split` → `_force_split`):

1. `len(text) <= chunk_size` → `[text]` immediately (and `chunk_text("")` is
   `[""]`).
2. `_split_text(text, i)`: if `i >= len(separators)` → `_force_split(text)`.
   If `separators[i]` is `""` or does not occur in `text` → try `i + 1`.
   Otherwise `text.split(separators[i])` → `_recursive_split(splits, i + 1)`.
3. `_recursive_split`: a segment of length `<= chunk_size` is emitted **as
   is**; a longer one is re-split with the first later separator it contains;
   if none qualifies, `_force_split` cuts it at fixed stride.

Three consequences deserve bold:

- **Separators are dropped.** `str.split` discards the delimiter, so
  `"A\n\nB"` becomes `["A", "B"]`. Every chunk is still a contiguous substring
  of the source (a segment, or a slice of one), which is what
  `BaseChunkingModel.chunk`'s `text.find` requires, but concatenating chunks
  does not reproduce the document.
- **`chunk_overlap` does nothing for ordinary prose.** Only `_force_split`
  uses it; separator-derived chunks abut with zero overlap. The parameter is
  validated and stored, and it will not give adjacent retrieved chunks shared
  context.
- **Short segments are never merged.** The output has no lower size bound: a
  one-character chunk is possible, and so is an **empty** chunk. A text made of
  repeated separators longer than `chunk_size`
  (`"\n\n" * 600` with `chunk_size=1000`) splits into `601` empty strings, each
  emitted as a chunk, stored, counted and embedded.

### 2.3 `TokenChunkModel`

File: `DashAI/back/models/RAG/chunking_models/token_chunk_model.py`.
`CHUNK_UNIT = "tokens"`.

| Parameter | Type / constraint | Placeholder | Effect |
| --- | --- | --- | --- |
| `tokenizer_name` | `enum_field`, two values | `intfloat/e5-mistral-7b-instruct` | Hugging Face tokenizer |
| `chunk_size` | `int_field(gt=1)` | `400` | Window width in **tokens** |
| `chunk_overlap` | `int_field(ge=0)` | `40` | Tokens repeated between windows |

Allowed `tokenizer_name` values: `intfloat/e5-mistral-7b-instruct` and
`dccuchile/bert-base-spanish-wwm-uncased`. The tokenizer is loaded lazily on
first use by the `tokenizer` property with
`AutoTokenizer.from_pretrained(name, use_fast=True)`; `transformers` is imported
only inside that property and under `TYPE_CHECKING`, so importing the module
costs nothing.

Splitting works on character offsets, never on decoded token ids:

```python
offsets = tokenizer(text, add_special_tokens=False,
                    return_offsets_mapping=True)["offset_mapping"]
step = chunk_size - chunk_overlap
for start in range(0, len(offsets), step):
    span = _window_span(offsets[start : start + chunk_size])
    if span is None: continue
    piece = text[span[0] : span[1]]
    if piece.strip(): chunks.append(piece)
```

- Window *k* is tokens `[k*step, k*step + chunk_size)`, so consecutive full
  windows share exactly `chunk_overlap` **tokens**. Their character overlap
  varies with tokenisation.
- A chunk is `text[first_nonempty_token_start : last_nonempty_token_end]`.
  Empty token spans (special/added tokens) are ignored so they cannot widen the
  window (`_window_span`).
- The last window may hold fewer than `chunk_size` tokens and is still emitted;
  `range` never starts past the final token, so the tail is covered once.
- Texts that are empty or whitespace-only return `[]` **before touching the
  tokenizer**, and whitespace-only windows are skipped. Coverage is therefore
  not guaranteed, and a whitespace-only document yields zero chunks.
- Chunks are verbatim slices of the input. The docstring explains why decoding
  is avoided: decoding loses original casing and spacing, and the pieces could
  not be located in the source, which is how pages and sources are
  derived.

A tokenizer that cannot report offsets makes the model unusable:

```text
Tokenizer '<name>' cannot report character offsets. TokenChunkModel needs an
offset-capable (fast) tokenizer so every chunk stays a verbatim slice of the
source text; pick a fast tokenizer or another chunking model.
```

raised as `RAGChunkingError` (parent of `RAGChunkingOverlapError`). The check is
`getattr(tokenizer, "is_fast", False)`, with `KeyError` and
`NotImplementedError` from the call also converted. Other failures (a gated or
offline download) propagate unchanged.

### 2.4 Choosing a chunker

| | `CharacterChunkModel` | `RecursiveCharacterChunkModel` | `TokenChunkModel` |
| --- | --- | --- | --- |
| Unit | characters | characters | tokens |
| Boundaries | any character | paragraph/sentence/word | tokenizer |
| Overlap works | yes | only in force-split | yes |
| Zero overlap | rejected (`gt=0`) | allowed | allowed |
| Empty output for `""` | `[]` | `[]` via `chunk()` | `[]` |
| Empty chunks possible | no | **yes** | no |
| Download | none | none | tokenizer |
| Deterministic | yes | yes | yes, per tokenizer version |
| Presets | all four | no | no |

### 2.5 Factory

`ChunkingModelFactory` (`chunking_model_factory.py`) is pure:

```python
def create(self, component_name: str, params: dict[str, Any]) -> BaseChunkingModel
```

It resolves `registry[component_name]["class"]` and returns
`model_class(**params)`. An unknown name (or a registry entry without `"class"`)
becomes `RAGComponentNotFoundError("Component '<name>' not found in registry")`.
`RAGModelsFactory.create_chunking_model()` wraps it and passes `params.copy()`.
The result is bundled as `ChunkingFactoryResult(model, chunks)`, a frozen
dataclass holding the model and `dict[document_id][position] → Chunk`.

---

## 3. Chunk sets: identity, storage, caching

### 3.1 The signature

`ChunkingService.build_chunk_set_signature(session_id, document_ids, pipeline_config)`
(`DashAI/back/services/RAG/chunking_service.py:83-119`) computes:

```python
payload = json.dumps({
    "session_id": session_id,
    "doc_ids": sorted(document_ids),
    "config": dict(sorted(pipeline_config.items())),
}, sort_keys=True)
return hash_function(payload)          # SHA-256 hex, 64 chars
```

with `pipeline_config` shaped by `SetupService.build_index` as
`{"chunking_model": {"component": <class name>, "params": <params>}}`.

Properties worth stating explicitly:

- `sort_keys=True` sorts **recursively**, so nested `params` order is
  irrelevant and the digest is stable across processes.
- Document ids are sorted; **duplicates are preserved**, so a repeated id
  changes the signature (and later breaks insertion; see §9.2).
- The session id is part of the hash **on purpose**: Data documents are shared,
  and a chunk set shared by two sessions would let one session's cleanup delete
  the other's index.
- The document **content** is not part of it. "Documents never change after
  parsing, so their ids identify their text" is the stated assumption.

The signature is `UNIQUE` on `rag_chunk_set.signature`, so it is also the
lookup key.

### 3.2 The three cache layers

```mermaid
flowchart TD
    A["SetupService.build_index"] --> B["signature = sha256(session_id, sorted doc ids, chunking config)"]
    B --> C{"rag_chunk_set row with that signature?"}
    C -- yes --> D["reuse chunk set (no link changes)"]
    C -- no --> E["insert rag_chunk_set + rag_chunk_set_document rows"]
    D --> F{"for each document: link.path set and is_dir?"}
    E --> F
    F -- yes --> G["reuse chunk folder"]
    F -- no --> H["model.chunk(document) + save_document"]
    G --> I{"rag_chunking_model (class_name, parameters)?"}
    H --> I
    I -- yes --> J["reuse row id"]
    I -- no --> K["insert row (flush)"]
    J --> L["read_chunks(chunk_set_id)"]
    K --> L
```

The three layers have different scopes:

| Layer | Key | Reused when | Effect of a miss |
| --- | --- | --- | --- |
| Chunk set | `rag_chunk_set.signature` (unique) | Same session, same doc ids, same chunking config | New set + new membership rows |
| Chunk folder | `rag_chunk_set_document.path` + `Path(path).is_dir()` | The folder still exists | That document is chunked and written |
| Chunking model row | `(class_name, parameters)` (unique) | Exact JSON equality of sorted top-level params | New `rag_chunking_model` row |

The folder test is intentionally cheap and correspondingly weak: contents are
never validated, `n_chunks` is not compared, and an empty or truncated folder
is reused. Conversely, deleting the folder forces a re-chunk, which is safe.

### 3.3 Rows and files

| Table | Columns | Constraint |
| --- | --- | --- |
| `rag_chunk_set` | `id` PK, `signature` str not null, `parameters` JSON null, `session_id` FK `generative_session.id` `ON DELETE CASCADE` null | `signature` UNIQUE; `session_id` NULL only for legacy/detached sets |
| `rag_chunk_set_document` | `id` PK, `chunk_set_id` FK cascade, `document_id` FK `data_document.id` cascade, `path` str null, `n_chunks` int null | UNIQUE(`chunk_set_id`, `document_id`) |
| `rag_chunking_model` | `id` PK, `class_name` str not null, `parameters` JSON null | UNIQUE(`class_name`, `parameters`) |

Relationships: `RAGChunkSet.documents` and `.retriever_links` cascade
`all, delete-orphan`; `.embedding_matrices` does not. `rag_pipeline.chunking_model_id`
points at `rag_chunking_model` with `ON DELETE CASCADE`.

**There is no chunk table.** Chunks live only on disk, at
`<RAG_PATH>/chunk_sets/<chunk_set_id>/<document_id>/`, written by
`save_document` as `text.arrow` (Arrow IPC, format version 2) plus
`document.json`. The directory is replaced atomically, so no file from a
previous version survives.

`n_chunks` is the only in-database chunk count, filled from
`chunked.count(Text)` after each document is written.

### 3.4 Reading chunks back

`ChunkingService.read_chunks(chunk_set_id)`:

1. Query `rag_chunk_set_document` ordered by `document_id`.
2. Skip links whose `path` is NULL or empty: that document is **absent** from
   the result, not an empty entry.
3. `read_content_columns(path, Text)` memory-maps `text.arrow` and copies only
   `content`, `position`, `page` (empty lists when the file is missing).
4. Sort `zip(position, content, page, strict=True)` and build `Chunk`s with a
   monotonically increasing `id`.

A document with a path but zero chunks yields `chunks[doc_id] = {}`. Chunk
ordinals are global across the chunk set, not per document.

`ChunkingService.create()` re-reads after committing, so the returned
`ChunkingFactoryResult.chunks` is exactly what a later reader would see.

### 3.5 Transaction boundaries

`get_or_create_chunk_set` uses **two commits**:

1. insert `rag_chunk_set`, commit, refresh (to obtain `id`);
2. insert one `rag_chunk_set_document` per sorted document id, commit.

A failure in step 2 rolls back only the links, leaving a committed chunk-set
row with no membership. Because the signature is unique, every later attempt
with the same configuration returns that orphan, and `create()` then raises
`"Document N is not part of chunk set M."`.

`create()` runs in **one** transaction: `_get_or_create_record` flushes (no
commit), documents are written to disk and their link rows mutated, then a
single `commit()`. `SQLAlchemyError` triggers `rollback()` +
`RuntimeError("Database error during chunking.")`. Its own `RuntimeError` for a
document outside the chunk set is **not** caught, so pending changes stay in
the caller's session and it is the caller's job to roll back.

Disk writes are not transactional with the database. They are, however,
idempotent: a folder written just before a rollback is reused on retry because
it exists.

### 3.6 Invalidation

Nothing is invalidated in place. A different session, document set or chunking
configuration produces a **different signature**, therefore a new chunk set and
new folders; the old rows keep pointing at their own folder until cleanup
deletes them.

| Trigger | Mechanism |
| --- | --- |
| Chunking parameters or chunker class changed | New signature → new chunk set |
| Documents attached/detached | New signature (doc ids change) |
| Session deleted, or document attach/detach (`_discard_indexes`) | `CleanupService.invalidate_session_artifacts()` deletes every chunk set the session owns |
| Startup after a legacy migration | `invalidate_legacy_artifacts()` removes chunk sets with `session_id IS NULL` |
| Folder manually removed | Re-chunked on next index (folder-existence test) |

Read-only callers compute the same signature: `IndexStatusService._find_chunk_set`
calls `build_chunk_set_signature` and then queries by `(signature, session_id)`
without creating anything. The index-status endpoint never chunks, embeds or
enqueues.

`POST /api/v1/rag/sessions/{id}/index` is idempotent and coalescing, so clients
fire it after any change instead of deciding themselves what invalidates an
index; the signature owns that rule.

---

## 4. Chunking presets

`DashAI/back/services/RAG/chunking_presets.py` owns the friendly names, the
summaries and the concrete `{component, params}` recipes. The frontend renders
what it receives.

### 4.1 The recipes

`DEFAULT_CHUNKER = "CharacterChunkModel"`: "Character based so no download is
needed." Every preset keeps a 10 % overlap.

| Key | `chunk_size` | `chunk_overlap` | Display name (en) | ≈ tokens |
| --- | --- | --- | --- | --- |
| `small` | 250 | 25 | Small chunks | 63 |
| `paragraph` | 500 | 50 | Paragraph length | 125 |
| `page` | 2000 | 200 | Page chunk | 500 |
| `large` | 4000 | 400 | Large sections | 1000 |

`DEFAULT_PRESET_KEY = "paragraph"`: "Preset key that a session gets when it
does not choose one."

The backend defines **four** recipes. The fifth state the UI offers is *custom*:
the Advanced chunking dialog lets the user pick another chunker or edit
parameters, and `match_preset_key` then returns `None`. (Do not look for a
fifth key in the registry; a custom configuration has none.)

Each built preset carries, in order: `key`, `display_name`, `description`,
`what_it_does`, `recommended_for`, `component`, `params`. The two texts come
from `CHUNKING_PRESET_INFO` in `services/RAG/preset_info.py` (keys
`"what_it_does"` and `"recommended_for"`, from `RAG_constants.py`). English
summary of the guidance:

- `small`: short, focused pieces; precise questions about facts or
  definitions.
- `paragraph`: "A good starting point for most documents and questions;
  recommended when you are unsure."
- `page`: keeps surrounding context; explanations and narratives.
- `large`: broad context for summaries or comparisons; fewer chunks fit the
  prompt.

`_build()` resolves the chunker's schema placeholders first
(`resolve_component_defaults`) and then overlays the preset's `chunk_size` /
`chunk_overlap`, so a future chunker parameter would appear in preset params
automatically.

### 4.2 The token estimate

```python
CHARS_PER_TOKEN = 4
estimate_tokens(chars) -> math.ceil(chars / CHARS_PER_TOKEN)
```

This is the only place the backend converts between characters and tokens
("Character based chunking counts characters, so this is the only place that
converts between the two units"). It feeds:

- the preset `description` (`"{chars} characters ≈ {tokens} tokens"`,
  localized in five languages);
- the session configuration summary, which prints raw tokens instead when
  `CHUNK_UNIT == "tokens"`;
- the retriever context budget (`_chunk_tokens`), where a token-based chunker's
  `chunk_size` is used verbatim.

It is an approximation for display and budgeting, not a tokenizer.

### 4.3 Matching and defaults

`match_preset_key(component, params, registry) -> str | None`:

1. Calls `configs_equal(params, params)` purely to validate the stored
   configuration against the equality contract (so a malformed config raises
   instead of silently becoming "custom").
2. Returns `None` unless `component == "CharacterChunkModel"`.
3. Returns the first preset whose **full** recipe equals `params` under
   `configs_equal` (exact key set, ordered arrays, `1 == 1.0`, `True != 1`), or
   `None`.

An extra parameter, a missing one, or a different overlap is therefore custom.
The matching rule is mirrored in the frontend
(`RAGConfigPanel.tsx`, `presetMatching.js`) and pinned by shared test cases.

`get_default_chunking(registry)` returns only
`{"component": "CharacterChunkModel", "params": {"chunk_size": 500, "chunk_overlap": 50}}`;
it raises `ValueError("No chunking preset has the default key 'paragraph'.")`
if the key ever disappears.

### 4.4 HTTP surface

| Route | Behaviour |
| --- | --- |
| `GET /api/v1/rag/chunking-presets` | `get_chunking_presets(registry)`, localized from `Accept-Language` |
| `GET /api/v1/rag/session-defaults` | Includes `get_default_chunking(registry)` under `chunking_model` |
| `GET /api/v1/rag/sessions/{id}/configuration` | Adds `preset_key`, `preset_display_name` and a `summary` (`"500 characters ≈ 125 tokens"` or `"400 tokens"`) |
| `POST /api/v1/rag/sessions/{id}/index` | Builds the index that actually chunks |

---

## 5. Embeddings

### 5.1 The converter layer

`TextEmbeddingConverter`
(`DashAI/back/converters/hugging_face/text_embedding/base.py`) is an Advanced
Preprocessing converter that wraps one `SentenceTransformer` checkpoint. It is
deliberately outside the RAG package: RAG only calls `encode`.

Shared schema (`TextEmbeddingSchema`):

| Parameter | Type / constraint | Default (placeholder) | Effect |
| --- | --- | --- | --- |
| `device` | `device_field()` | `DEVICE_PLACEHOLDER` | Device the checkpoint runs on |
| `batch_size` | `int_field(ge=1)` | `32` | Texts encoded per forward pass |
| `normalize` | `bool_field()` | `True` | L2-normalise every row |
| `overflow_strategy` | `enum_field(["truncate", "aggregate"])` | `"truncate"` | Long-text policy |

`InstructorTextEmbedding` adds `instruction` (string, default
`"Represent the document for retrieval:"`).

The two roles come from `DashAI/back/converters/hugging_face/text_embedding_roles.py`:
`PASSAGE = "passage"`, `QUERY = "query"`, `ROLES = (PASSAGE, QUERY)`. That
module sits outside the package on purpose, so importing the two constants does
not execute the converter package's `__init__`.

`encode(texts, role=PASSAGE) -> np.ndarray`:

- rejects a bare string (or any non-list/tuple) with
  `TypeError("encode() expects a list of strings, got str; pass [text] for a single text.")`
  (otherwise it would iterate characters);
- rejects an unknown `role` with `ValueError`;
- `None` items become `""`; an empty input returns a `(0, dim)` array without
  calling `encode` (the model is still loaded to read its dimension);
- returns `(len(texts), dim)` **float32**;
- calls `model.encode(..., batch_size, prompt=self.prompt(role),
  normalize_embeddings=False, convert_to_numpy=True, show_progress_bar=False)`.
  When `normalize` is on (the default), it normalises the rows itself in float32
  (`l2_normalize`, epsilon `1e-12`); the docstring explains that float16/bfloat16
  checkpoints normalise ~2e-3 off unit length if asked to do it themselves.

`overflow_strategy="aggregate"` splits each text into token windows of
`max_seq_length - 2 - prompt_tokens` tokens, encodes every window and averages
per original text (`pool_owner_vectors`), then normalises. `"truncate"` lets the
model cut.

Prompt conventions, per family:

| Family | `QUERY_PROMPT` | `PASSAGE_PROMPT` |
| --- | --- | --- |
| `SentenceTransformerTextEmbedding` (MiniLM, MPNet, LaBSE) | `None` | `None` |
| `E5TextEmbedding` (multilingual-e5 small/base/large) | `"query: "` | `"passage: "` |
| `InstructorTextEmbedding` (instructor-large) | instruction (overrides `prompt(role)`) | same instruction |
| `Qwen3Embedding06B` | `"Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:"` | `None` |
| `HarrierOSS270MEmbedding`, `HarrierOSS06BEmbedding` | same `Instruct: …\nQuery: ` text, **with a trailing space** | `None` |

`prompt(role)` returns `QUERY_PROMPT` for `"query"` and `PASSAGE_PROMPT`
otherwise; the string is handed to Sentence Transformers, which prepends it to
each input.

`batch_size` and `device` are declared in `NON_PERSISTENT_PARAMS`, so changing
them never forks an embedding model row nor re-embeds anything. `normalize`
and `overflow_strategy` **do** shape the vectors and are persisted parameters.

The converter also implements the generic converter API (`fit`, `transform`
expanding each text column into `emb_{column}_{i}` float32 columns,
`get_output_type` returning `Float(float32)`), which is how it is usable in a
notebook. RAG uses only `encode`.

### 5.2 The dense retriever's matrix layout

`DenseEmbeddingRetriever` (`models/RAG/retrievers/dense/dense_embedding_retriever.py`)
is the only dense leaf. Its schema (`DenseEmbeddingRetrieverSchema`, which
extends `RetrievalExpansionSchema`):

| Parameter | Type / constraint | Placeholder | Persisted? |
| --- | --- | --- | --- |
| `embedding_model` | `component_field(parent="TextEmbeddingConverter")` | `ParaphraseMultilingualMiniLML12V2Embedding` | yes (its own signature) |
| `vector_database` | `component_field(parent="BaseVectorDatabase")` | `InMemoryVectorDatabase` with `CosineSimilarity` | yes, except the database's own non-persistent params |
| `top_k` | `int_field(gt=0)` | `5` | **no** |
| `enable_retrieve_then_expand` | `bool_field()`, default `False` | `False` | **no** |
| `expand_window` | `int_field(ge=1, le=32)`, default `3` | `3` | **no** |

There is no `similarity_metric` on the retriever itself: the distance metric is a
field of the vector database (see §5.4). `NON_PERSISTENT_PARAMS` is the
retriever's two retrieve-then-expand names (from `BaseRetriever`) plus `top_k`.
The vector database declares its own: `InMemoryVectorDatabase` excludes
`similarity_metric`, and the FAISS indexes exclude their query-time knobs
(`ef_search` for HNSW, `nprobe` for IVF).

Each document gets **one `.npy` file**; there is no single concatenated index on
disk. The in-memory vector database loads the per-document arrays into one matrix
in memory; the FAISS databases build an index from them and save it under
`vector_index-*`.

The row-order contract is the thing to remember:

```text
rows = for document_id in sorted(chunks):
           for position in sorted(chunks[document_id]):
               one row
       ⇒ (document id ascending, document position ascending)
```

Nothing in the file records which chunk a row belongs to. The order is implied
by the corpus and is deliberately *not* dict insertion order, so a matrix
written by another session over the same corpus lines up row for row.

### 5.3 Building the index

`init_model()` = `compute_missing_embeddings()` then `init_vector_index()`.

`compute_missing_embeddings()`:

1. `for doc_id in sorted(self.chunks)`.
2. Skip when `persistence.matrix_dirs.get(doc_id)` is `None` **or** the
   document has no chunks (this is how a scanned PDF with no text is skipped).
3. Skip when `<matrix_dir>/embeddings.npy` already exists: **file presence is
   the "already embedded" marker**.
4. Encode `[chunk.text for _, chunk in sorted(doc_chunks.items())]` with
   `role=PASSAGE` (document position ascending, the same order as the row
   contract).
5. `os.makedirs(matrix_dir, exist_ok=True)`.
6. `with atomic_open(matrix_path, "wb") as f: np.save(f, embeddings)`.

The write is atomic because a half-written matrix left by a killed job would be
skipped forever and break every later load. `atomic_open`
(`DashAI/back/core/atomic.py`) writes to a `tempfile.mkstemp(dir=parent,
prefix=".tmp_")` file and `os.replace`s it on clean exit, unlinking on any
`BaseException`. `np.save` on an open file object does not append a second
`.npy` suffix.

`init_vector_index()` collects the rows through `_collect_index_rows`: for each document
in sorted order it loads `np.load(matrix_path)` and maps each row to the chunk's `id`
and `(doc_id, dict_key)`. It then builds the index through the configured vector
database. A database that persists its index (FAISS) first tries `load_vector_index`,
which returns false when no completed index exists and raises `RAGVectorIndexLoadError`
when the stored keys do not match. A document whose matrix is missing contributes no
rows to the index.

### 5.4 Query time

```python
query_embedding = embedding_model.encode([query], role=QUERY)[0]
hits            = vector_database.search(query_embedding, k)  # [(chunk_id, distance)]
results         = [self._require_chunks()[doc_id][chunk_key]
                   for doc_id, chunk_key in
                   (self._chunk_key_by_id[chunk_id] for chunk_id, _ in hits)]
results         = self._finalize_retrieval(results)
```

The metric belongs to the vector database: `search(query, k)` ranks the stored
rows by its own `similarity_metric` and returns chunk ids with their distances
(`retrievers/vector_database/base_vector_database.py`). With the default
`InMemoryVectorDatabase` and `CosineSimilarity` the distance is
`1 - (q·v)/(‖q‖‖v‖)`, and rows are already unit length, so it reduces to
`1 - q·v`. The FAISS databases compute the distances in FAISS and convert them
to the metric's distance. `k` comes from the call or `top_k`. The snippet is a
simplification; the lookup of chunks by id is done inside the retriever.

Retrieve-then-expand happens in `BaseRetriever`, after ranking: windows are
centred on the retrieved chunk, clamped to the document, overlapping windows
merge, and each merged unit is a new `Chunk` (see §1.4).

`close()` releases the converter at the end of the retrieval stage so the
generator does not share memory with it; the persisted matrices mean the next
turn only reloads the model.

### 5.5 Storage service and folder naming

`EmbeddingStorageService`
(`DashAI/back/services/RAG/embedding_storage_service.py`) is a thin path
helper. It holds `env_RAG_path` and a `RetrieverDBService` (stored but unused by
its own methods) and exposes:

```python
EMBEDDINGS_FILENAME = "embeddings.npy"

DenseEmbeddingRetriever.matrix_dir_name(doc_id, content_key, embedding_model_id) -> str
    f"doc_id-{doc_id}__content-{content_key}__embedding_model_id-{embedding_model_id}"

_matrix_dir(...)  -> <RAG_PATH>/embeddings/<dir name>
_matrix_path(...) -> <matrix dir>/embeddings.npy
exists(doc_id, content_key, embedding_model_id) -> bool
delete_storage(storage_folder) -> None      # shutil.rmtree, warns on OSError
```

`delete_storage` is not used by the cleanup path, which queues folders with
`remove_after_commit` instead (so a rollback keeps the files).

The folder name is computed in `DenseEmbeddingRetriever._matrix_dir_for` through
`matrix_dir_name`:

```python
content_key = identity_token({
    "corpus":   build_corpus_content_hash({doc_id: document_chunks}),
    "chunking": service.chunking_key,
})
```

so it depends on **that document's** chunks, the chunking configuration and the
embedding model id, with no chunk-set id and no session id. `chunking_key` is
`build_parameters_hash({"component": …, "params": …})` computed once in
`SetupService.build_index`.

### 5.6 Database rows

| Table | Columns | Constraint |
| --- | --- | --- |
| `rag_embedding_model` | `id`, `class_name`, `parameters` JSON | UNIQUE(`class_name`, `parameters`) |
| `rag_embedding_matrix` | `id`, `document_id` FK cascade, `chunk_set_id` FK cascade, `embedding_model_id` FK cascade, `storage_folder` str, `matrix_shape` JSON, `created`, `last_modified` | UNIQUE(`document_id`, `chunk_set_id`, `embedding_model_id`) |

`matrix_shape` is `[rows, cols]`; the model exposes `num_chunks` (`shape[0]`)
and `embedding_dimension` (`shape[1]` or `0`) properties. `rag_dense_retriever`
points at the model and the chunk set, with
UNIQUE(`class_name`, `parameters`, `chunk_set_id`, `embedding_model_id`).

The embedding model row's identity is the embedding reference's **persistence
signature** (`reference_signature(...)[PARAMS_KEY]`), i.e. its params minus
`batch_size`/`device`. Two sessions using the same converter with different
batch sizes share one row and one set of matrices.

`DenseEmbeddingRetriever.save_rows` records matrices in the same transaction as
the retriever rows:

1. for each `(doc_id, matrix_dir)` whose `embeddings.npy` exists:
   - look up `(document_id, chunk_set_id, embedding_model_id)`; skip if the row
     exists;
   - `shape = list(np.load(path).shape)`: the whole array is loaded just to
     read its shape (memory cost noted in `retriever_db_service.py`);
   - insert the matrix row with `storage_folder=matrix_dir` and `matrix_shape`;
2. insert the `rag_retriever` bridge;
3. insert the `rag_dense_retriever` detail;
4. one `commit()`; any exception → rollback + `log.exception("Failed to persist dense retriever.")`.

The same folder can therefore be referenced by several `rag_embedding_matrix`
rows, each with its own chunk set.

### 5.7 Legacy fallback

A session indexed before folders were content-addressed keeps matrices under
`doc_id-{doc}__chunk_set_id-{set}__embedding_model_id-{emb}`.
`DenseEmbeddingRetriever._matrix_dir_for` resolves in this order:

1. content folder, if it holds `embeddings.npy`, wins;
2. else the legacy folder for **this** chunk set, if it holds
   `embeddings.npy`, reused so the first answer after an upgrade does not
   re-embed;
3. else the content folder, as the write target.

The correctness argument in the docstring: the chunk set fixes the chunks and
they were embedded in the same order (position ascending), so legacy rows line
up.

---

## 6. Sparse fitted state

### 6.1 What is persisted

Sparse retrievers persist the fitted **vectorizer**, the fitted **matrix** (or
matrices) and the **row→chunk-id map**. The retriever object itself and its
converter are not pickled.

| Retriever | Files |
| --- | --- |
| `TFIDFRetriever` | `tfidf_vectorizer.pkl`, `tf_idf_matrix.pkl`, `matrix_row_to_chunk_id.pkl` |
| `BM25Retriever` | `bm25_vectorizer.pkl`, `bm25_tf_matrix.pkl`, `bm25_matrix.pkl`, `bm25_row_to_chunk_id.pkl` |

`bm25_tf_matrix.pkl` holds raw counts so weights could be re-derived without
re-tokenising, but no query path reads it back. `load()` returns a `bool` and
on success sets `self._converter.vectorizer = vectorizer` and
`self._converter.fitted = True`, mutating the injected converter in place.

Each artefact is written with its own `atomic_open`, i.e. **file-level**
atomicity only: a crash between two writes can leave a new vectorizer next to
an old matrix.

### 6.2 `SparsePersistence`

`SparsePersistence(model_dir=...)` is the only infrastructure a sparse
retriever needs. It is built by `SparseRetriever.build_persistence`
before the model exists, and the model never decides its own path.

### 6.3 Row-map validation and rebinding

The persisted map is `{row_index: chunk.id}` over the corpus in
`(document id ascending, position ascending)` order. On load:

- `_row_map_matches_corpus(row_map)` compares the whole mapping with
  `row_map_for_corpus()`; a mismatch logs
  `"Persisted TF-IDF state does not describe the current corpus; refitting from the injected chunks."`
  (or the BM25 wording) and returns `False`, which makes the caller refit.
- A match **rebinds** the persisted rows to the loading session's own `Chunk`
  objects: the file holds chunk ids, but the retriever resolves them through
  its own `_chunk_lookup`, so retrieval returns the current session's chunks.
  This is what makes a shared folder safe across sessions.

A mismatch is the only validity check besides unpicklability; there is no
version stamp, mtime check or shape comparison. Because the folder name
includes the corpus hash, a mismatch normally means corruption or a partially
rewritten folder rather than a normal configuration change.

### 6.4 Folder identity

```python
identity = hash_function(json.dumps({
    "class_name": model_class.__name__,
    "params":     dict(sorted(persistence_signature(...).items())),
    "corpus":     build_corpus_content_hash(self._chunks),
    "chunking":   self._chunking_key,
}, sort_keys=True))[:16]

storage_folder = <RAG_PATH>/sparse_retrievers/sparse_retriever_id-<16 hex>
```

`persistence_signature` removes each class's `NON_PERSISTENT_PARAMS`
recursively and sorts keys at every level; nested component references are
replaced by *their* class's signature.

| Class | Excluded (query-time only) |
| --- | --- |
| `BaseRetriever` / `UnitRetriever` | `enable_retrieve_then_expand`, `expand_window` |
| `TFIDFRetriever`, `BM25Retriever` | the two above + `similarity_function`, `top_k` |
| `DenseEmbeddingRetriever` | the two above + `top_k` (the vector database's own: `similarity_metric` for the in-memory database, `ef_search`/`nprobe` for FAISS) |
| `TextEmbeddingConverter` | `batch_size`, `device` |

Everything else counts: `k1`, `b`, `delta`, the vectorizer component and its
parameters (e.g. `max_features`), the embedding model reference, the corpus and
the chunking key.

### 6.5 When a refit happens

On setup, `load_cached` tries `load()` first; `False` (no folder, unpicklable,
row map mismatch) means `_fit()`. When saving,
`SparseRetriever.prepare_save` calls `model.save()` only if
`model.needs_save()` (i.e. `not self._state_loaded`) or the folder is missing:
a folder that was just loaded is not rewritten.

No lock is taken. Concurrent indexing of two sessions that resolve the same
folder relies on the single Huey worker and on producing identical bytes.

---

## 7. Sharing, reference counting and cleanup

### 7.1 The content hash

`services/RAG/utils.py::build_corpus_content_hash(chunks)`:

```
for document_id in sorted(chunks):
    for position in sorted(chunks[document_id]):
        update(json.dumps({"document_id", "document_position", "hash"}, sort_keys=True))
        update(b"\n")
```

- **Included:** document id, chunk position, chunk text hash (SHA-256 of
  `chunk.text`), plus a newline between records.
- **Excluded:** `Chunk.id`, the chunk-set id, the signature, the session id.

Chunk database ids are "per-session rowids that identify nothing about the
content", so including them would defeat reuse. Two sessions that chunk the same
documents the same way produce the same hash; any different text, position or
document id produces a different one.

### 7.2 What is shared, and what is not

```mermaid
flowchart LR
    S1["Session A"] --> CS1["rag_chunk_set A<br/>(own signature)"]
    S2["Session B"] --> CS2["rag_chunk_set B<br/>(own signature)"]
    CS1 --> D1["chunk folder<br/>chunk_sets/A/doc"]
    CS2 --> D2["chunk folder<br/>chunk_sets/B/doc"]
    D1 -. "same content + config" .-> F1["embeddings/<br/>doc_id-__content-hash__model"]
    D2 -. "same content + config" .-> F1
    CS1 --> M1["rag_embedding_matrix row"]
    CS2 --> M2["rag_embedding_matrix row"]
    M1 --> F1
    M2 --> F1
    CS1 --> SP1["rag_sparse_retriever row"]
    CS2 --> SP2["rag_sparse_retriever row"]
    SP1 --> F2["sparse_retrievers/<br/>sparse_retriever_id-hash"]
    SP2 --> F2
```

- **Chunk sets and chunk folders are per session.** The signature includes
  `session_id`, and cleanup is keyed on the owning session.
- **Sparse state and embedding matrices are per content.** Their folder names
  contain the corpus hash, the chunking key and (for embeddings) the embedding
  model id, none of which contains a session or chunk-set id.
- Each session still owns its own `rag_sparse_retriever` /
  `rag_dense_retriever` / `rag_embedding_matrix` rows pointing at the shared
  folder.

### 7.3 Reference counting

Folders are garbage-collected **by rows**, never by scanning the disk:

- `_sparse_folder_in_use(folder, exclude_ids)` reads every
  `rag_sparse_retriever.storage_folder`;
- `_embedding_folder_in_use(folder, exclude_ids)` reads every
  `rag_embedding_matrix.storage_folder`.

Both compare normalised paths (`os.path.normcase(os.path.realpath(...))`), so a
different separator, trailing slash or drive-letter case still counts as the
same folder. A folder is queued for deletion only when the last row pointing at
it is being deleted in the same batch (`exclude_ids` removes the doomed rows
from the count).

Model rows are reference-counted too:

- `rag_embedding_model` is dropped only when no `rag_dense_retriever` and no
  `rag_embedding_matrix` references it;
- `rag_chunking_model` is dropped only when no `rag_pipeline.chunking_model_id`
  references it (`_drop_chunking_model_if_unused` releases the session's claim
  first, flushes, then re-counts);
- `rag_sparse_retriever` / `rag_dense_retriever` rows are per chunk set and are
  deleted with it.

### 7.4 Deferred deletion

`rmtree` cannot be rolled back, so cleanup never deletes during the
transaction. It calls
`DashAI/back/services/RAG/deferred_fs.py::remove_after_commit(db, path)`, which
records the path in `Session.info["dashai_pending_path_removals"]`; the paths
are dropped on rollback and removed only when the outermost transaction ends
after a commit. A failed cleanup therefore leaves files behind, never deletes
files whose rows survived.

Chunk-set folders have one extra guard: the folder
`<RAG_PATH>/chunk_sets/<id>` is removed only if at least one stored
`rag_chunk_set_document.path` lies **strictly inside** it; otherwise it is kept
with a warning. Every queued path must also lie inside one of
`sparse_retrievers/`, `embeddings/`, `chunk_sets/`, or it is kept with
`"Not removing %s: it is outside the RAG storage folders."`.

### 7.5 What is never deleted

- `data_document` (and its parsed files): owned by the Data module.
- `rag_session_document` links: owned by `SessionDocumentService`.
- `rag_generation_model`, `rag_prompt`, `rag_retrieval_model`: config-keyed,
  global, untouched by index cleanup.
- Folders outside the current `RAG_PATH`, and files no row points at. There is
  no orphan-file scan: if `RAG_PATH` changes, old folders are kept with a
  warning and must be removed by hand.

---

## 8. Cost model

`T` = chunking, `S` = fit sparse, `E` = embed, `R` = retriever rows. "Nothing"
means no re-computation and no new folder.

| Change | Re-chunk? | Refit sparse? | Re-embed? | Why |
| --- | --- | --- | --- | --- |
| `chunk_size`, `chunk_overlap`, separators or chunker class | **yes**, all docs | **yes** | **yes** | New signature → new chunk set; chunking key is in both folder identities |
| Attach a document | yes (new chunk set; every doc is chunked into it) | **yes** | only the new document | Per-document `content_key`, whole-corpus sparse hash |
| Detach a document | yes | yes | remaining docs reuse their matrices | Same as above |
| Reparse/replace a document file under a **new** id | yes | yes | new document only | New id changes the signature |
| Reparse in place under the **same** id | **no** | no | no | Signature hashes ids, not content: stale index (sharp edge) |
| Retriever class (TF-IDF ↔ BM25) | no | **yes** | no | Class name is in the sparse folder identity |
| Vectorizer params, `k1`, `b`, `delta` | no | **yes** | no | They shape the fitted matrix, so they are in the signature |
| Embedding model component or its `normalize` / `overflow_strategy` / `instruction` | no | no | **yes** | New `rag_embedding_model` row → new folder name |
| `batch_size` or `device` | no | no | **no** | `NON_PERSISTENT_PARAMS` of the converter |
| `top_k` | no | no | no | Query-time only |
| `similarity_function` (sparse) | no | no | no | Query-time only |
| `similarity_metric` of the in-memory vector database | no | no | no | Query-time only (excluded from its persistence signature) |
| `enable_retrieve_then_expand`, `expand_window` | no | no | no | Applied to the result list after ranking |
| Prompt text, prompt template, prompt language | no | no | no | Prompts are not part of chunking or retriever identity |
| Generation model, temperature, max tokens | no | no | no | Generation stage only |
| Adding/changing `query_transformation` or its reranker | no (unless the reranker's child retriever changes) | no | no | Optional stage built alongside the index |
| New session, same documents and chunking | yes (its own chunk set) | no | no | Folders are content-addressed and already present |

The rule behind the table: the chunk-set signature decides *rows*; the
persistence signature plus the content hash decide *folders*. A change inside
`NON_PERSISTENT_PARAMS` never reaches either.

---

## 9. Reference

### 9.1 Design decisions

| Decision | Rationale (from docstrings/comments) |
| --- | --- |
| One abstract hook, `chunk_text(text)` | Provenance is centralised so no chunker re-implements pages/sources |
| Join with `SEPARATOR = "\n\n"` | Reading order is preserved while keeping item boundaries visible |
| Forward-only `text.find` search | Duplicate text maps to successive occurrences; each chunk is located once |
| Chunks are verbatim substrings | Required to derive `page`/`sources`; token chunking slices characters instead of decoding |
| Character chunking is the preset base | "Character based so no download is needed" |
| Session id in the chunk-set signature | Prevents one session's cleanup deleting another's index |
| Content hash for fitted artefacts | Lets two sessions share expensive fitting without sharing ownership |
| Excluding `top_k`/metric/expansion | Tuning a query-time knob must not force a re-index |
| Folder existence as the chunk cache | Cheap and idempotent; correctness comes from the signature |
| File presence as the embedding marker | Idempotent resume after a killed job; hence atomic writes |
| Per-row reference counting | Shared folders can be deleted safely without a lock or a scan |
| Deferred deletion | `rmtree` cannot be rolled back, so files follow the commit |
| Backend owns preset metadata | "The frontend only has to render what it receives" |

### 9.2 Sharp edges

1. **The recursive chunker drops separators.** `"A\n\nB"` → `["A","B"]`;
   concatenating chunks does not reconstruct the text.
2. **`chunk_overlap` is inert for the recursive chunker** in the normal case.
   Only `_force_split` uses it, so paragraph chunks have zero overlap.
3. **Empty chunks are possible** with the recursive chunker (repeated
   separators longer than `chunk_size`). They are stored, counted in
   `n_chunks`, and embedded.
4. **Token chunking can leave gaps**, and a whitespace-only document yields
   zero chunks.
5. **The last character/force-split chunk overlaps more than
   `chunk_overlap`**, never less; a document shorter than `chunk_size` has no
   overlap at all.
6. **`CharacterChunkModel` cannot express zero overlap** (`gt=0`), unlike the
   other two.
7. **Duplicate document ids break chunk-set creation.** `sorted()` preserves
   duplicates, the second membership insert violates
   `uix_chunk_set_document`, and the rollback leaves a chunk-set row with no
   links. Every retry then fails with "Document N is not part of chunk set M."
8. **`create()` does not roll back its own `RuntimeError`.** Only
   `SQLAlchemyError` is handled; the caller must roll back.
9. **A folder that exists is trusted.** A truncated, empty or stale chunk folder
   is reused; `n_chunks` is not verified against the file.
10. **Provenance is lossy on reload.** `attrs.pages` and `attrs.sources` are
    written but never read; only `page` survives.
11. **`Chunk.id` is not durable.** It is an ordinal recomputed per read; use
    `(document_id, document_position)` or `hash`.
12. **Two commits in `get_or_create_chunk_set`** can leave an orphan set (§3.5).
13. **No shape check on a reused `embeddings.npy`.** A wrong row count silently
    shifts the row→chunk mapping; only a width mismatch raises.
14. **A document whose matrix is missing is silently dropped** from the dense
    index.
15. **Sparse files are atomic one by one, not as a set.** A crash can mix a new
    vectorizer with an old matrix; the row-map check catches only some cases.
16. **All embedding matrices are loaded into memory.** The standing note in
    `retriever_db_service.py` says this is "not suitable for very large
    document collections".
17. **The signature ignores document content.** Documents are assumed immutable
    after parsing; replacing one in place leaves a stale index.
18. **`match_preset_key` validates before matching**, so a malformed stored
    configuration raises (`TypeError`/`ValueError`) rather than reading as
    "custom".
19. **`EmbeddingStorageService.exists` and `delete_storage` are unused by the
    production paths**, which test the file directly and queue removals through
    `remove_after_commit`.

### 9.3 Where to change what

| Goal | Touch |
| --- | --- |
| Add a chunker | Subclass `BaseChunkingModel`, define `SCHEMA`, implement `chunk_text`, register in `initial_components.py` (`# Chunking Models`) and export in `chunking_models/__init__.py` |
| Change chunk provenance or metadata | `base_chunking_model.py::chunk` (and the `"chunk"` element kind in `document_elements.py` if attributes change) |
| Change what is read back into `Chunk` | `chunking_service.py::read_chunks` |
| Change chunk-set identity | `chunking_service.py::build_chunk_set_signature` (and `IndexStatusService`, which calls it) |
| Change cache granularity or reuse | `chunking_service.py::create` / `get_or_create_chunk_set` |
| Add or retune a preset | `chunking_presets.py::_PRESETS` and `preset_info.py::CHUNKING_PRESET_INFO` (keep the frontend's `presetMatching.js` contract) |
| Add an embedding model | New converter in `converters/hugging_face/text_embedding/` with `MODEL_NAME` (and prompts), registered with the other converters |
| Change the matrix folder layout | `dense_embedding_retriever.py::matrix_dir_name` and `_matrix_dir_for`, and `embedding_storage_service.py` |
| Change sparse persisted state | The retriever's `save()`/`load()` and `SparsePersistence` |
| Change sharing/invalidation | `build_corpus_content_hash`, `SparseRetriever.build_persistence`, `DenseEmbeddingRetriever.persistence_for`, and the folder-in-use tests in `cleanup_service.py` |
| Change what cleanup may delete | `cleanup_service.py::_queue_removal`, `_invalidate_chunk_set`, `_drop_chunking_model_if_unused` |

---

## 10. Related pages

- [06-document-processing.md](./06-document-processing.md): how documents are
  uploaded, parsed and stored, and why RAG never extracts text itself.
- [09-session-lifecycle-and-indexing.md](./09-session-lifecycle-and-indexing.md):
  session creation, attach/detach, and the indexing job that calls this
  layer.
- [10-retrievers.md](./10-retrievers.md): the dense and sparse retrievers that
  consume these chunks and own the fitted state described here.
- [Database Schema](./17-database-schema.md): the tables and constraints
  referenced on this page, including the RAG chunking, embedding and chunk-set
  tables.
