# Query Transformation

The optional **pre-retrieval query transformation** stage turns the user's message
into one or more search queries before anything is retrieved. It exists because a
chat message is rarely a good search string: it may be a follow-up that only
makes sense with the previous turns ("and the second one?"), it may use words
the documents do not use, or it may bundle several questions into one.

This page documents the contract, the three techniques, the shared LLM engine and
its two routes, the tolerant output parser, the parameters (and the three
different kinds of "default" they carry), the optional reranker, validation,
presets, and how multiple queries are combined in the pipeline.

> **Position in the pipeline.** Stage 0 of
> [`01-overview.md`](./01-overview.md): it runs before Document Loading,
> Chunking and Retrieval, and its output feeds the retrieval stage. It is the
> only optional stage.

---

## 1. What the stage is and where it sits

The stage consumes:

| Input | Source |
| --- | --- |
| The current user message | `input_data[-1]["content"]` |
| The last `history_window` prior messages | `input_data[:-1]`, oldest first, as `{"role", "content"}` mappings |

and produces:

| Output | Meaning |
| --- | --- |
| `queries: List[str]` | The search queries retrieval will run over. Always non-empty on success. |
| `message: str` | Optional short user-facing sentence the model wrote about what it did |
| `justification: str` | Optional short rationale the model wrote |

The full typed result is `QueryTransformationResult`
(`DashAI/back/models/RAG/transformation/base_query_transformation.py`). The
pipeline wraps it in `ResolvedQueries`, which also keeps
`transformed_queries=None` for a run where the stage never executed.

**When the stage is disabled** (the `query_transformation` key is absent or
explicitly `null`), nothing is built and the raw message is the only query:

```python
# DashAI/back/models/RAG/RAG_pipeline.py
if self.query_transformation is None:
    return ResolvedQueries(queries=[input_message], transformed_queries=None)
```

Retrieval therefore always has a non-empty query list, and
`transformation_ms` is exactly `0.0`.

**There is no silent fallback when the stage is enabled.** `prompt` and
`llm_model` are mandatory component references with no implicit defaults, and
`transform()` contains no `try/except` around the model call. An unparseable
output, a wrong function name, a backend exception or an empty query list fails
the stage; the pipeline wraps it as `RAGQueryTransformationError` and the chat
turn errors out. This is deliberate: a raw follow-up message retrieved verbatim
would silently answer the wrong question. See
[`05-known-limitations.md`](./05-known-limitations.md#query-transformation).

### Where the code lives

The contract and result type are in
`DashAI/back/models/RAG/transformation/base_query_transformation.py`; the shared
engine, the parser and the three techniques sit beside it
(`llm_query_transformation.py`, `llm_output_parser.py`, `rewriting.py`,
`expansion.py`, `decomposition.py`), with
`transformation_factory.py` for assembly. Prompts live in
`DashAI/back/models/RAG/prompts/transformation/`, validation in
`DashAI/back/services/RAG/query_transformation_validation.py`, presets in
`.../query_transformation_presets.py`. The pipeline hook is
`DashAI/back/models/RAG/RAG_pipeline.py` (`_resolve_queries`,
`_run_transformation_stage`), wiring happens in
`DashAI/back/services/RAG/setup_service.py`, and the keys live in
`RAG_constants.py` / `RAG_defaults.py`. See the code-location table in
[`01-overview.md`](./01-overview.md).

---

## 2. The three techniques

All three are LLM-backed subclasses of `LLMQueryTransformation`, registered in
`get_initial_components()` and offered by the registry under the base type
`QueryTransformation`.

| Class | Function the model must call | Argument key | Output contract | Cap | Prompt family |
| --- | --- | --- | --- | --- | --- |
| `LLMQueryRewriter` | `rewrite_query` | `query` (string) | exactly **one** self-contained query | n/a (always 1) | `QueryRewritingPrompt` |
| `LLMQueryExpander` | `expand_query` | `queries` (array) | **up to** `n_queries` queries | `n_queries`, default `3` | `QueryExpansionPrompt` |
| `LLMQueryDecomposer` | `decompose_query` | `queries` (array) | the model's own number of sub-queries | `max_subqueries`, optional | `QueryDecompositionPrompt` |

Each declares its technique metadata, which the frontend and the presets read
instead of hardcoding class names:

```python
metadata = {
    "technique": "rewriting",              # or "expansion", "decomposition"
    "prompt_parent": "QueryRewritingPrompt",
    "recommended_for": MultilingualString(...),
}
```

### 2.1 `LLMQueryRewriter`: 1-to-1

"A single query that folds the conversation context into the current request
when needed." The prompt asks for exactly one self-contained search query and
says to use the history *only* when the new message depends on earlier context.

* Parsing requires a `query` string with text, else
  `RAGTransformationOutputError("The rewriting model did not return a 'query' string with text.")`.
* `_finalize_queries` is the base no-op, so a successful rewrite always yields
  exactly one query.
* It is the only technique whose schema has **no** `reranker` field.

**When:** follow-up questions and anaphora. Recommended by the shipped metadata
for *"follow-up questions that depend on the conversation (for example "and the
second one?"), since the query becomes self-contained."*

### 2.2 `LLMQueryExpander`: 1-to-n with a fixed count

Expansion broadens coverage. The count is an **upper bound expectation**, not a
guarantee: the docstring states expansion is best-effort, so the model may return
fewer *distinct* queries without the transformation failing.

* The prompt asks for "exactly {n}" queries, at least one of which must closely
  preserve the original request; the others should cover related terms,
  synonyms or angles.
* `n_queries` is rendered into the prompt as `{n}` and enforced after cleaning:
  more than `n_queries` → truncated to the first `n_queries` (logged at INFO);
  fewer → kept as-is (logged at INFO). Neither case is an error.

**When:** the documents may use different words than the question. Recommended
for *"when the documents may use different words than the question, because
several queries broaden the coverage."*

### 2.3 `LLMQueryDecomposer`: 1-to-n, count decided by the model

Decomposition splits a multi-topic question into independently retrievable
sub-queries. The model decides how many are needed; `max_subqueries` only caps
the result.

* The prompt asks for "the minimal set of simple, independent sub-queries" and
  to "decide by yourself how many sub-queries are needed and use as few as
  possible".
* `max_subqueries` is rendered as the **optional** `{n_max}` placeholder; when it
  is `None` the entire cap sentence disappears from the prompt (see §10).
* After cleaning, more than `max_subqueries` → truncated to the first
  `max_subqueries` (logged at INFO); `None` → no truncation at all.
* **Ordering:** the model's order is preserved verbatim. There is no dependency
  analysis, no reordering and no merging of similar sub-queries anywhere in this
  subsystem.

**When:** complex questions that combine several topics. Recommended for
*"complex questions that combine several topics, since each part is searched
independently."*

---

## 3. The shared engine: `LLMQueryTransformation.transform`

`BaseQueryTransformation` only declares the contract; all three techniques share
one implementation in `llm_query_transformation.py`.

```python
def transform(self, message: str,
              history: Sequence[Dict[str, str]]) -> QueryTransformationResult
```

### 3.1 Step by step

1. **`format_history(history, self.history_window)`** builds the `{history}`
   text block (see §3.2).
2. **`_obtain_arguments(message, history_block)`** renders the technique prompt
   **once** and obtains the raw arguments mapping, through function calling or
   through the text route (§3.3).
3. **`_parse_arguments(arguments)`**: technique-specific validation of the
   shape (`query` vs non-empty `queries` list), returning raw entries as strings.
4. **`_clean_queries(parsed)`**: coerce to `str`, repair lone surrogates and
   strip invisible format/bidi controls (`sanitize_text`), `.strip()`, drop
   empties, and de-duplicate **preserving first-appearance order** (exact match;
   no case folding, no stemming, no fuzzy merge).
5. **Optional narrative**: `arguments["message"]` and
   `arguments["justification"]` are normalised with `normalize_progress_text`
   (strings only, whitespace collapsed, invisible controls removed, truncated at
   600 characters). Anything that is not a string becomes `""`.
6. **`_finalize_queries(cleaned)`**: the technique cap/truncation (`n_queries`
   or `max_subqueries`; no-op for the rewriter).
7. If either narrative field survived, emit a progress event
   `report_progress("transforming", message=..., justification=...)`. The payload
   carries no `queries` key; the full list is published by the pipeline in the
   `retrieving` payload.

Note that the narrative is **cosmetic and non-fatal**: a model that omits it
changes nothing, and a model that returns a number there cannot raise.

### 3.2 `format_history`

```python
def format_history(history: Sequence[Dict[str, str]], window: int) -> str
```

* Empty history, or `window <= 0` → `""`.
* Otherwise the **last** `window` entries (`history[-window:]`), when the history
  is shorter every entry is used.
* Each retained entry is **validated**, never coerced:

| Condition | Error (`RAGTransformationConfigError`) |
| --- | --- |
| entry is not a mapping | `"Conversation history entry at index {i} is not a mapping (got {type})."` |
| `role` missing/not a non-empty string | `"Conversation history entry at index {i} must have a 'role' string with text."` |
| `content` missing/not a string | `"Conversation history entry at index {i} must have a string 'content'."` |

`{i}` is the index in the **full** history list, not in the slice, so it matches
what the caller passed. The rationale in the docstring: feeding an artificial
role or empty content to the model "is worse than failing the phase".

* The block is one `"role: content"` line per entry, joined with `"\n"`, no
  trailing whitespace. History is **text inside the prompt**: both routes send a
  single `role: user` chat message, never the real turns as chat messages.

### 3.3 The two routes

```mermaid
flowchart TD
    A[prompt_text = _render_prompt<br/>message + history] --> B{llm_model<br/>supports_function_calling?}
    B -- yes --> C[_function_call_spec<br/>name + description + parameters]
    C --> D[generate_function_call<br/>messages=[user prompt_text], functions=[spec]]
    D --> E{FunctionCallResult?}
    E -- no --> E1[RAGTransformationOutputError]
    E -- yes --> F{name == EXPECTED_FUNCTION?}
    F -- no --> F1[wrong-name error]
    F -- yes --> G[resolve_arguments_dict<br/>JSON string or mapping]
    G --> H{JSON object?}
    H -- no --> H1[arguments error + 200-char preview]
    H -- yes --> R[args mapping]
    B -- no --> I[llm_model.generate<br/>one user message with prompt_text]
    I --> J[_extract_raw_output<br/>first element must be str]
    J --> K[parse_function_call_output<br/>tolerant parser]
    K --> R
    D -. output or generation error .-> L[retry, up to function_call_max_trials]
    L --> D
```

* **Function-calling route** (chosen when
  `TextToTextGenerationTaskModel.supports_function_calling()` is true, i.e. when
  `SUPPORTS_FUNCTION_CALLING` is set on the class; true for the GGUF base):
  `generate_function_call(messages=[...], functions=[spec])` with the technique's
  `EXPECTED_FUNCTION`, `FUNCTION_DESCRIPTION` and `FUNCTION_PARAMETERS`. The
  backend constrains the output (llama.cpp derives a GBNF grammar and forces
  `functions[0]`), so the shape is deterministic and the duplicated format
  contract in the prompt text is harmless.
* **Text route** (every other model): a plain `generate([{...}])` followed by the
  tolerant parser. The prompt's "Respond with ONLY one JSON object ..." contract
  is what the parser exploits.

The prompt is rendered once and sent **verbatim on both routes**.

### 3.4 Retries

`function_call_max_trials` is the maximum number of function-call attempts
**including the first**; default `3`, hard maximum `10`, and only the
function-calling route has it.

```
for attempt in range(1, max_trials):        # attempts 1 … N-1
    try:  return attempt_function_call(...)
    except (RAGTransformationOutputError, RAGTransformationGenerationError):
          log a warning, retry
return attempt_function_call(...)           # final attempt, errors propagate
```

Invariants worth knowing:

* Total attempts are exactly `max_trials`; with `1` only the final attempt runs.
* The retried `messages` list is **identical**: the failure is not fed back to
  the model, so a deterministic failure repeats until the limit is spent. Only
  sampling randomness changes the outcome.
* `RAGTransformationConfigError` is **never** retried.
* The **text route makes a single attempt**.
* The bound exists so "a typo cannot turn a single RAG turn into an effectively
  unbounded LLM retry loop" (`RAG_defaults.py`).

### 3.5 Errors and what the user sees

Every failure is one of four types (see
[`05-known-limitations.md`](./05-known-limitations.md#query-transformation)):

| Type | Raised when |
| --- | --- |
| `RAGQueryTransformationError` | the pipeline wraps the stage; also raised for "returned no queries" |
| `RAGTransformationConfigError` | missing prompt/model, no function spec, FC reported but not implemented, malformed history entry |
| `RAGTransformationOutputError` | output shape unusable: no JSON, wrong function, non-object arguments, empty/non-string generation, missing or empty argument list, blank rewritten query |
| `RAGTransformationGenerationError` | the backend was reached but failed to emit a call |

Representative messages (verbatim):

| Situation | Message |
| --- | --- |
| no prompt / no model | `"A prompt instance is required to build a query transformer; no default is assumed for 'prompt'."` / `"An LLM model instance is required to build a query transformer; no default is assumed for 'llm_model'."` |
| bad trials | not raised by the transformer: `function_call_max_trials` is bounded by the schema (strict integer, 1 to 10), so a bad value fails schema validation before construction |
| no JSON at all | `"The model output does not contain a JSON object. Preview: …"` |
| unusable JSON | `"Failed to parse the 'rewrite_query' output as JSON (expected argument 'query'). Preview: …"` |
| wrong function | `"The model called 'x' instead of the expected 'y'."` |
| wrong FC shape | `"The function-calling model returned an unexpected output shape: {type}."` |
| empty list | `"The model output does not contain a 'queries' list with at least one entry."` |
| backend failure | `"Function calling failed: {err}"` |

The pipeline re-wraps component errors as
`RAGQueryTransformationError("Query transformation failed: …")` keeping the
original as `__cause__`, except when the error is already a stage-level
`RAGQueryTransformationError` (no double prefix). An empty final list (for
example `["", null]` cleaned away on a 1-to-n technique) raises
`"Query transformation returned no queries."`.

Nothing above the transformer distinguishes the subtypes: the job error message
shows their text only, not their class.

---

## 4. The tolerant parser (`llm_output_parser.py`)

```python
def parse_function_call_output(raw: str, expected_name: str, argument_key: str, *,
                               list_argument_key: str | None = None) -> Dict[str, Any]
```

Models are asked for one JSON object shaped like an OpenAI function call, and in
practice they drift: markdown fences, prose around the object, stray braces,
`arguments` serialized as a JSON string, the arguments object returned directly,
or a bare list. The parser tolerates all of that while still refusing to guess.

### 4.1 Pipeline of the parser

1. **Strip fences**: every ```` ```[a-zA-Z0-9_-]* ```` occurrence is removed
   (open *and* close, with or without a language tag), then the text is stripped.
2. **Balanced-brace scan** (`_iter_json_objects`): from every `{`, attempt
   `json.JSONDecoder().raw_decode`. On success the decoded value is kept only if
   it is a dict, and scanning resumes **after** the object (so nested objects are
   not harvested again). On failure scanning advances **one character**, which
   lets a valid inner object rescue a malformed wrapper. At most **64**
   candidates are decoded.
3. **Selection** by the precedence in §4.2.
4. When no object exists at all, a leading bare top-level JSON array of strings
   may be wrapped (1-to-n only), then diagnostics are raised.

### 4.2 Exact precedence

| Step | Rule | Outcome |
| --- | --- | --- |
| 1 | **Named wrapper** matching `EXPECTED_FUNCTION` with resolvable `arguments` containing `argument_key`, or with `argument_key` directly and no `arguments` key | return the arguments mapping |
| 2 | **Name-less non-empty**: `arguments` resolves to a non-empty mapping (or one carrying `argument_key`), or a truthy bare `argument_key` | return the arguments mapping |
| 3 | Any candidate whose name is a **different** usable name | `"The model called '{wrong}' instead of the expected '{expected}'."` |
| 4 | Any candidate named `EXPECTED_FUNCTION` (an attempt was made) | `"Failed to parse the '{fn}' output as JSON (expected argument '{key}'). …"` |
| 5 | **Leading bare string array** (only when `list_argument_key` was requested) | wrap as `{list_argument_key: [...]}` |
| 6 | **Name-less empty** bare `argument_key` (last resort) | returned so the technique raises its precise "non-empty" error |
| 7 | nothing applicable | failed-parse error |

Consequences:

* A name-less example embedded in prose can **never** outrank a later named call.
* An empty `argument_key` never outranks a later non-empty one.
* A matching name with keyless arguments is deliberately rejected so it cannot
  shadow a later candidate.
* A named call with empty `arguments` reports a **parse failure**, not a
  bare-array or example hijack.

### 4.3 Accepted shapes

Accepted (`argument_key="query"` for rewriting, `"queries"` plus
`list_argument_key="queries"` for the 1-to-n techniques):

1. `{"name": "rewrite_query", "arguments": {"query": "…", "message": "…", "justification": "…"}}`
2. the same with `arguments` as a **JSON string** (`"{\"query\": …}"`)
3. `{"name": "rewrite_query", "query": "…"}` (no `arguments` wrapper)
4. `{"arguments": {"query": "…"}}` (name-less)
5. `{"query": "…"}` (name-less, bare key)
6. any of the above inside prose or fences, with stray braces elsewhere
7. **1-to-n only**: `["q1", "q2"]`: a *leading* top-level array whose elements
   are **all strings**; trailing prose is tolerated, and braces elsewhere in the
   text do not disqualify it

Rejected:

| Output | Why |
| --- | --- |
| `["q1", {"a": 1}]` | an element is not a string |
| `[1, 2]` | elements are not strings |
| `{"queries": []}` | reaches the technique, which raises its precise error |
| prose without any JSON object | `"The model output does not contain a JSON object."` |

### 4.4 Diagnostics and previews

Every parse error carries a **preview truncated to 200 characters**, with a
trailing `"..."`, built by `truncate_preview`. This is intentional: the failure
must be diagnosable without leaking full user text
(`RAGTransformationOutputError` docstring).

`resolve_arguments_dict` is the one place that dereferences the OpenAI tool-call
wire format: a `str` holding a JSON object is decoded, a mapping is returned
as-is, anything else yields `None`.

---

## 5. Parameters and schemas

### 5.1 Shared by all three (`LLMQueryTransformationSchema`)

| Field | Type and constraints | Placeholder | Effect |
| --- | --- | --- | --- |
| `prompt` | `component_field(parent="QueryTransformationPrompt")`, **required** | `{"component": "DefaultQueryRewritingPrompt", "params": {}}` (overridden per technique) | The instruction template sent to the model |
| `llm_model` | `component_field(parent="TextToTextGenerationTaskModel")`, **required** | `default_function_calling_llm()` = `Qwen3_8B` with the RAG sampling parameters | The model that performs the transformation |
| `history_window` | `int_field(ge=0)` | `2` | How many prior messages are rendered into `{history}`; `0` disables history |
| `function_call_max_trials` | `int_field(ge=1, le=10, strict=True)`, pydantic default `3` | `3` | Function-call attempts including the first; only used on the FC route |

All descriptions are multilingual (en/es/pt/de/zh), with display aliases
("History window", "Function call max trials").

The default LLM recipe is `default_function_calling_llm()` (`RAG_defaults.py`):
`Qwen3_8B` with `temperature=0.1` and `enable_thinking=False` (the recipe's
`_FUNCTION_CALLING_LLM_PARAMS`). Its other parameters are not set by the recipe:
they resolve to the placeholders of the model's own schema. The sampling
temperature is applied by `merge_rag_helper_llm_params()` (`RAG_defaults.py`)
to helper LLMs whose schema declares a `temperature`: the helper value
(`DEFAULT_RAG_HELPER_LLM_TEMPERATURE = 0.1`) is placed over the schema defaults,
and a value the caller sent always wins. The same helper merge applies to the
agentic retrievers' LLMs. See
[`05-known-limitations.md`](./05-known-limitations.md#query-transformation).

### 5.2 Added by the multi-query schema

| Field | Type | Placeholder | Pydantic default | Technique |
| --- | --- | --- | --- | --- |
| `n_queries` | `int_field(ge=1)` | `3` | required | expansion |
| `max_subqueries` | `none_type(int_field(ge=1))` | `3` (`DEFAULT_MAX_SUBQUERIES`) | `3` | decomposition |
| `reranker` | `none_type(component_field(parent="ChunkScorer"))` | default semantic retriever | `None` | expansion, decomposition |

`reranker` lives on `MultiQueryTransformationSchema`, shared by expansion and
decomposition only; the rewriter merges nothing, so it has no pool to reorder
(§6).

### 5.3 Three kinds of "default", and why they differ

This is the single most confusing part of the stage, and the source of several
deliberate asymmetries:

| Kind | Where it is declared | What it governs |
| --- | --- | --- |
| **Schema placeholder** | `schema_field(..., placeholder=...)` | the UI value and a **new** session's starting point |
| **Pydantic default** | assigned after the field (`= 3`, `= None`) | what a **stored** config that omits the key validates to |
| **Constructor default** | `kwargs.pop(key, default)` in `__init__` | what a **directly built instance** uses |

They are not interchangeable, and for some fields they deliberately disagree:

| Field | Placeholder | Pydantic default | Constructor default |
| --- | --- | --- | --- |
| `history_window` | `2` | *(none, required)* | `2` |
| `function_call_max_trials` | `3` | `3` | `3` |
| `n_queries` | `3` | *(none, required)* | `3` |
| `max_subqueries` | `3` | `3` | **`None`** (uncapped) |
| `reranker` | semantic retriever recipe | `None` | `None` |

`function_call_max_trials` and `reranker` keep a Pydantic default **on purpose**:
sessions persisted before those parameters existed must keep validating on the
job path. The placeholder still drives the UI and new-session defaults.

`max_subqueries` is the interesting one: the constructor treats an omitted cap as
*no cap*, because a stored decomposition without the key must keep running
uncapped (§5.4).

### 5.4 `STORED_ABSENT_VALUES`

A stored configuration is a `{component, params}` dict. Pydantic fills an omitted
key with its default before the transformer is built, which would silently turn a
missing `max_subqueries` into `3`. `STORED_ABSENT_VALUES` overrides that:

```python
# decomposition.py
STORED_ABSENT_VALUES: ClassVar[Dict[str, Any]] = {"max_subqueries": None}
```

The factory applies it **after** schema validation, and only for keys the stored
params did not carry (`validated.model_fields_set`):

```python
for key, absent_value in model_class.STORED_ABSENT_VALUES.items():
    if key not in validated.model_fields_set:
        resolved[key] = absent_value
```

Semantics of `max_subqueries` are therefore: **omitted → uncapped;
`null` → uncapped; integer → cap.** Only a new session (or an explicit value)
receives `3`.

### 5.5 Factory assembly

`TransformationFactory.create(component_name, params)`: normalise the payload
(unwrapping the frontend `{"properties": ...}` envelope), resolve the component
(`RAGComponentNotFoundError` if unknown), check it is a `BaseQueryTransformation`
(`RAGTransformationConfigError` otherwise), validate against `SCHEMA`, build the
nested fields with `build_rag_component_fields` (the LLM becomes a `LazyLLM`
through a builder), hand `None` to the constructor for every
`DEFERRED_COMPONENT_FIELDS` entry (the reranker), and apply `STORED_ABSENT_VALUES`
for the keys the stored params did not carry, before constructing the class.

Two consequences: the **prompt is built eagerly** (a bad template fails at
assembly) while the **LLM is a `LazyLLM`** whose schema is still validated now, so
bad parameters fail before any weights load; and no DB row or model-cache slot is
created on this path, unlike the generation LLM, which goes through `LLMService`.
`RAGModelsFactory.create_query_transformation` is the delegating entry point used
by `SetupService`.

---

## 6. The optional reranker

The reranker is the only place where a 1-to-n technique's *pool* is re-ordered
after merging. It is optional, and `null` disables it.

### 6.1 Component family

`reranker` is a component field whose parent is the `ChunkScorer` subtype, so the
offered components are the retrievers that derive from it: dense, sparse,
cross-encoder, MMR, sequential, and the agentic reranker.

`ParallelRetriever` and `AgenticEnsembleRetriever` do **not** inherit it. They
average children that may score different chunks, so their scores are not
comparable across the pooled candidates and cannot order a pool consistently.

The default is the **semantic retriever** (`DenseEmbeddingRetriever` with the
multilingual paraphrase MiniLM L12 v2 embedding, `top_k=10`), so a default-ordered
pool is ordered the same way semantic search orders it. The value is produced by
`default_query_reranker()`.

### 6.2 When it runs

```mermaid
flowchart LR
    Q[q1 … qn] --> R1[retrieve q1]
    Q --> R2[retrieve qn]
    R1 --> M[merge_round_robin<br/>dedupe by document_id, position]
    R2 --> M
    M --> C{len queries ≥ 2<br/>and reranker set?}
    C -- no --> P[pool as-is]
    C -- yes --> S[rerank_chunks pool<br/>against ORIGINAL message]
    S --> P
```

* Reranking runs **only when there are at least two queries**; a single query
  merges nothing, so the retriever's own order is kept rather than overridden by
  a bi-encoder.
* It scores against the **original user message**, not a transformed query, so
  query drift from expansion/decomposition cannot silently redefine relevance.
* It keeps its own `retrieval_top_k` (`ChunkScorer.rerank_chunks`), i.e. the
  reranker's `top_k` bounds the pool that reaches the prompt.
* Failure is fail-closed: a chunk the scorer cannot score raises
  `RAGRetrieverRerankError`, re-raised by the pipeline as
  `RAGPipelineRuntimeError("Failed during pool reranking: …")`.
* The trace gains one trailing entry
  `{"stage": "rerank", "reranker": <node>}` where the node's `chunks` are the
  kept chunks and `pool` every candidate. It has no `retriever` key; see
  [`19-frontend-documents-and-trace.md`](./19-frontend-documents-and-trace.md)
  and the reranker limitations in
  [`05-known-limitations.md`](./05-known-limitations.md#query-transformation-reranker).

### 6.3 Validation of the reranker reference

The `reranker` reference is checked by the nested-component strategy of the
`ChunkScorer` family (`nested_components.py`): the component must be registered and
must derive from `ChunkScorer`, and its params are merged over the class defaults. The
scoring rules of composite scorers are enforced by the retriever classes and their
schemas, not by the transformation validator: a `SequentialRetriever` scores through
its last child, its later children must be `ChunkScorer`s (doc [`11`](./11-composite-and-agentic-retrievers.md) §2.1),
and a `ParallelRetriever` is not a scorer at all (doc 11 §3.6).

### 6.4 Lifecycle and cleanup

The factory deliberately does **not** build the reranker: a retriever needs the
retrieval infrastructure (chunks, persistence, index), which only the index setup
has. `SetupService.build_index` builds it as part of the index (`_build_reranker`,
progress step "Building the reranker") and `SetupService._pipeline_from_index`
attaches it to the transformer, so its embedding
work is part of the indexing run rather than a silent cost of the first chat
turn. The transformer is closed at the end of the **transformation** stage, but
the reranker it owns is used by the **retrieval** stage, so the pipeline releases
it at the end of retrieval (`_release_retrieval_stage`) and again in the `finally`
safety net; releases are idempotent. Index reuse and re-indexing rules for the
reranker are documented in
[`05-known-limitations.md`](./05-known-limitations.md#query-transformation-reranker)
and in [`10-retrievers.md`](./10-retrievers.md).

---

## 7. Validation

`QueryTransformationValidationService`
(`DashAI/back/services/RAG/query_transformation_validation.py`) owns the
structural and class checks for the optional stage, and resolves its defaults.
`PromptService.validate_prompt_template` is injected as a callable so the service
never reaches into `PromptService` internals.

It is invoked twice per write path: `validate()` before component-ref validation,
`apply_defaults()` after the generation-model defaults, then the strict
per-component schema check (`SessionValidationService.prepare_RAG_params` for
create, `validate_update_payload` for update).

### 7.1 Rules

| # | Condition | Result |
| --- | --- | --- |
| 1 | key absent | no-op, stage stays disabled |
| 2 | value `null` | no-op, `null` preserved so a PUT can disable the stage |
| 3 | value not a dict | `"'query_transformation' must be a dict or null, got {type}."` |
| 4 | `component` missing/not a string | `"Missing or invalid 'component' in 'query_transformation'."` |
| 5 | `params` missing/not a dict | `"Missing or invalid 'params' in 'query_transformation'."` |
| 6 | component unregistered | `"Component '{n}' at 'query_transformation.component' is not registered."` |
| 7 | not a `BaseQueryTransformation` | `"... must be a BaseQueryTransformation."` |
| 8 | `params.prompt` not a ref dict | `"'prompt' is required in 'query_transformation' and must be a component reference."` |
| 9 | prompt `component` not a string | `"'component' of 'query_transformation.params.prompt' must be a string, got {type}."` |
| 10 | prompt unregistered / not a `QueryTransformationPrompt` | `"Component '{p}' at 'query_transformation.params.prompt' is not registered."` / `"... must be a QueryTransformationPrompt."` |
| 11 | **prompt family mismatch** (the family's `PromptStrategy`) | `"Component '{p}' at 'query_transformation.params.prompt' must be a {Family}."` (for example `QueryRewritingPrompt`) |
| 12 | `prompt.params` present but not a dict | `"'params' of 'query_transformation.params.prompt' must be a dict, got {type}."` |
| 13 | template blank/absent on a **default** prompt | accepted; the language template is injected later |
| 14 | template blank/absent on a **custom** prompt | `"'query_transformation.params.prompt.params.template' must not be blank; provide a template containing the required placeholders."` |
| 15 | template not a string | `"... template' must be a string, got {type}."` |
| 16 | template doesn't contain the required tokens | injected validator raises `RAGPromptValidationError("Invalid template for prompt {name}. Required tokens are: [...]")` |
| 17 | `params.llm_model` not a ref dict | `"'llm_model' is required in 'query_transformation' and must be a component reference."` |
| 18 | model `component` not a string | `"'component' of 'query_transformation.params.llm_model' must be a string, got {type}."` |
| 19 | model unregistered / not a `TextToTextGenerationTaskModel` | `"Component '{m}' at ... is not registered."` / `"... must be a TextToTextGenerationTaskModel."` |
| 20 | `llm_model.params` present but not a dict | `"'params' of 'query_transformation.params.llm_model' must be a dict, got {type}."` |
| 21 | `reranker` is `null` | accepted, reranking off |
| 22 | `reranker` on a transformer **without** the field (the rewriter) | `"Transformer '{n}' emits a single query, so it has no pool to rerank; remove 'reranker' or set it to null."` |
| 23 | `reranker` not a ref dict | `"'reranker' in 'query_transformation' must be a component reference or null."` |
| 24 | `reranker.params` present but not a dict | `"'params' of 'query_transformation.params.reranker' must be a dict, got {type}."` |
| 25–28 | scorer chain (§6.3) | see §6.3 |

Rule 22 is keyed on the transformer's **schema fields**, not on a hardcoded class
name, so a future single-query technique is covered automatically. Rule 11 is the
cross-field guard that pairs a technique with its prompt family: a rewriter with a
`DefaultQueryExpansionPrompt` is rejected at the validation boundary instead of
failing at runtime.

On success the service logs
`debug("Query transformation stage enabled with %s", class name)`.

### 7.2 HTTP status

Every rule raises `ValueError`. On the write path it becomes
`WorkflowSessionError` (`RAG_workflow_session_service._write_errors`) and the
endpoints translate it to **HTTP 400 Bad Request** with the raw message as
`detail`, for both create (`POST /api/v1/generative-session/`) and update
(`PUT /api/v1/generative-session/{id}/parameters`). The other write-path
errors keep their own statuses: a prompt collision (`WorkflowConflictError`) is
**409 Conflict** and a storage failure (`WorkflowStorageError`) is
**500**, in both endpoints. Pydantic errors from the
later strict schema pass are collected into the same `ValueError` channel, so a
bad `n_queries` (say `0`) is also a 400.

A stored stage that predates validation is not patched: `validate_update_payload`
re-validates whatever is sent, and the job path re-validates through the
factory's schema construction.

### 7.3 Default resolution (`apply_defaults`)

```
1. ref not a dict, or no component / non-dict params → return
2. merged = {**resolve_component_defaults(name, registry), **params}
3. if not is_new:
       for key in ("reranker", "max_subqueries"):
           if key in merged and key not in params: merged[key] = None
4. llm_model params  → LLMStrategy: merge_rag_helper_llm_params(schema defaults, caller)
5. prompt params     → schema defaults under the caller's values
6. reranker params   → schema defaults under the caller's values (null stays null)
7. ref["params"] = merged
```

`resolve_component_defaults` turns **placeholders** into a real params dict
(`schema_field` never sets a Pydantic default; the placeholder is the only UI
hint), recursively for nested refs.

The default prompt **template** is not injected here: it happens later, in
`SessionValidationService._validate_component_params`, which for the three
`Default*Query*Prompt` names replaces a blank/absent `template` with
`metadata["templates"][language]` before schema validation, so an empty template
can never be persisted.

---

## 8. Presets

`GET /api/v1/rag/query-transformation-presets` returns one recipe per registered
technique, in the order rewriting → expansion → decomposition, localized from the
`Accept-Language` header. Each preset is
`{key, display_name, description, what_it_does, recommended_for, component, params}`.

The backend owns the recipe: a preset is only a params dict in the same shape a
session stores, produced by running the **real** `apply_defaults` rather than
hardcoding values, so a stored stage can be compared with its preset.

### 8.1 The three recipes

| Preset (`key` = `component`) | `params` produced |
| --- | --- |
| `LLMQueryRewriter` | `prompt` = `DefaultQueryRewritingPrompt` with `language` + resolved `template`; `history_window: 2`; `function_call_max_trials: 3` |
| `LLMQueryExpander` | the same shape with `DefaultQueryExpansionPrompt`; `n_queries: 3`; `reranker: null` |
| `LLMQueryDecomposer` | the same shape with `DefaultQueryDecompositionPrompt`; `max_subqueries: null`; `reranker: null` |

`llm_model` is **always stripped** after defaulting
(`ref["params"].pop("llm_model", None)`): which model runs the technique is the
user's choice and must not decide which preset a stage is.

`what_it_does` duplicates `description`; `recommended_for` comes from the
transformer's `metadata["recommended_for"]` and must be a `MultilingualString`,
otherwise preset building raises
`"Transformer {name!r} must declare 'recommended_for' in its metadata."`.

Presets are built with `apply_defaults(..., is_new=False)`, because *enabling the
stage on an existing session is an update*.

### 8.2 `apply_defaults(is_new=True / False)`

```python
if not is_new:
    for key in STORED_OPTIONAL_KEYS:          # ("reranker", "max_subqueries")
        if key in merged and key not in params:
            merged[key] = None
```

* **`is_new=True`** (session creation): the schema placeholders apply, so a new
  expansion stage gets `n_queries=3`, a new decomposition gets
  `max_subqueries=3`, and a multi-query stage gets the **default semantic
  reranker**.
* **`is_new=False`** (session update, and every preset): an omitted `reranker`
  or `max_subqueries` is set to `None`, i.e. **off / uncapped**.

This is what prevents silent capability changes. An update that resends a stored
stage without `reranker` keeps reranking off; it never turns reranking (and its
index) on, and it never silently caps sub-queries that were running uncapped. The
job path agrees: an absent `reranker` key resolves to `None` and an absent
`max_subqueries` key is restored to "no cap" by `STORED_ABSENT_VALUES`.

To enable reranking on a stored session, send the key explicitly (a name alone is
enough: a reference without `params` takes the reranker's schema defaults). To
cap a stored decomposition, send an integer.

**Consequence for presets:** applying the expander or decomposer preset produces
`reranker: null`, and the decomposer preset produces `max_subqueries: null`.
Applying a preset to a *new* session stores those explicit `null`s, so the preset
deliberately does not enable reranking or impose a cap. Users who want either set
it in the form.

Presets expose the technique's own defaults for everything else; the model, the
prompt language, and any manual edit are ordinary params replacements validated
exactly like a hand-written stage.

---

## 9. Multi-query combination in the pipeline

The transformer only emits a list. `RAGPipeline` is where the lists become one
chunk set, and this contract is what makes the 1-to-n techniques meaningful.

1. **One retrieval per query, in query order** (`multi_query_retrieval`). Each
   query goes to the same configured retriever; a failure on any query aborts the
   whole retrieval with `RAGPipelineRuntimeError("Document retrieval failed: …")`,
   so callers see one consistent failure mode.
2. **Round-robin merge** (`merge_round_robin`): the first result of every list,
   then the second of every list, and so on. This is a fairness rule, not a score
   fusion: there is **no score combination** anywhere, which is why a
   cross-retriever score comparison never happens.
3. **De-duplication** by `(document_id, document_position)`: the same identity
   the rest of the pipeline uses for chunk keys.
4. **First wins**: a repeated key is skipped, so the merged list never grows
   beyond the number of distinct keys and the order of first appearance is
   preserved.
5. **Optional rerank** (§6.2) when there are at least two queries and a reranker
   is attached.
6. **Prompt**: the optional `{queries}` placeholder receives
   `"; ".join(transformed_queries)`; when no transformation ran it is `None` and
   the placeholder's whole line disappears. See
   [`14-prompts-and-llm.md`](./14-prompts-and-llm.md).

### 9.1 Cost and latency

* **One transformer LLM call per turn** (text route), or up to
  `function_call_max_trials` calls on the FC route when the model misbehaves. The
  retries are identical requests, so a systematically broken configuration costs
  the full budget: 3× by default, 10× at the maximum.
* **`n` queries mean `n` retriever calls and `n` trace nodes.** Retrieval work
  scales linearly with the emitted query count; the per-turn query count that
  configuration and the context budget use comes from `n_queries` /
  `max_subqueries`, or the transformer's declared value, falling back to `1` for
  the rewriter.
* **The transformation model is loaded per turn.** It is a `LazyLLM`: it loads on
  first use and is closed at the end of its stage (with `gc.collect()` and, on
  CUDA, `empty_cache()`), which is why `transformation_ms` includes the load cost
  and why the transformer and generation models are never resident together.
* **Reranking adds one scoring pass over the merged pool** (at most
  `len(queries) × top_k` candidates, fewer after dedupe), growing the prompt cost
  only through the reranker's `top_k`.
* **The generation prompt grows too**, because `{queries}` lists every emitted
  query.

The general performance caveats live in
[`05-known-limitations.md`](./05-known-limitations.md#performance).

---

## 10. Prompt rendering for this stage

### 10.1 Placeholders

| Placeholder | Required by | Value |
| --- | --- | --- |
| `{input}` | all techniques | the current user message |
| `{history}` | all techniques | the formatted history block, `""` when there is no history |
| `{n}` | expansion | `n_queries` |
| `{n_max}` | decomposition, **optional** | `max_subqueries`; when `None` the cap line is removed |

The anchors are `QueryRewritingPrompt` (required `{input}`, `{history}`),
`QueryExpansionPrompt` (plus `{n}`) and `QueryDecompositionPrompt` (plus optional
`{n_max}`). Each technique validates the configured prompt against its own anchor
through the family's `PromptStrategy` (`nested_components.py`): each template must contain
the class's `required_placeholders`, checked by `validate_nested_template`, at the
validation boundary (§7.1 rule 11).

### 10.2 Rendering rules

Templates are rendered with literal `.replace`, **not** `str.format`, because the
function-call JSON contract embedded in every template contains braces that
`str.format` would try to interpret.

Order matters:

1. **Optionals first, on the raw template.** `render_optional` replaces the token
   in place, or, when the value is `None`, removes **every physical line**
   containing it. That is how "Do not produce more than {n_max} sub-queries."
   disappears entirely instead of leaving a dangling fragment.
2. **Required tokens last, in a single pass.** `render_placeholders` builds one
   regex alternation over the tokens, **longest token first** (so `{n}` cannot
   shadow `{n_max}`), and matches only the original template; an inserted value
   is never re-scanned, so a user message containing `{input}` survives verbatim.

`format()` re-validates the template on every call and raises
`RAGPromptTemplateError("Template is missing required placeholders: [...]")` when
a required token is gone.

### 10.3 Defaults per language

The three `Default*Prompt` classes ship `en`, `es` and `pt` templates in a
module-level `TEMPLATES` dict, expose them as `metadata["templates"]`, and select
one from the `language` parameter (`enum_field(["en", "es", "pt"])`,
placeholder `"en"`). An unknown language raises
`RAGPromptTemplateError("No template available for language: {language}")`.

The templates carry both the instruction and the expected output contract, e.g.
the rewriting template ends with:

```
Respond with ONLY one JSON object in this exact OpenAI-style function call format,
with no markdown fences and no extra text:
{"name": "rewrite_query", "arguments": {"query": "...", "message": "...",
"justification": "..."}}
```

That contract is what the tolerant parser targets on the text route, and it is
harmless on the function-calling route because the schema constrains the output
anyway.

### 10.4 Custom prompts

`CustomQueryRewritingPrompt`, `CustomQueryExpansionPrompt` and
`CustomQueryDecompositionPrompt` take a user `template` and validate it in their
constructor. A custom prompt must be non-blank and must contain the family's
required tokens; unlike a default prompt it cannot leave the template empty,
because nothing will inject a language template for it (§7.1 rules 13–14). They
are forked from the defaults through `CUSTOM_CLASS`.

See [`14-prompts-and-llm.md`](./14-prompts-and-llm.md) for the prompt system as a
whole (forking, storage, localization and template injection).

---

## 11. Design decisions

| Decision | Why |
| --- | --- |
| The stage is optional but **fail-closed** | A wrong or missing rewrite would retrieve the wrong documents silently; an explicit error is the honest outcome. |
| `prompt` and `llm_model` are mandatory | "No default prompt is assumed", "no default model is assumed": the technique/model pairing is a user decision, and both are validated components. |
| One prompt rendered once, sent verbatim on both routes | Keeps the text and function-calling routes behaviourally identical apart from output shape. |
| Function calling when available, tolerant parser otherwise | Constrained sampling makes the shape deterministic; the parser keeps every other model usable. |
| Retries resend the identical request | Keeps retry semantics simple and predictable: a deterministic failure is not magically repairable, and the bound prevents runaway cost. |
| `function_call_max_trials` capped at 10 | A typo must not turn one turn into an effectively unbounded LLM loop. |
| History is validated, never coerced | An artificial role or empty content is worse than failing the phase. |
| History is text in the prompt, not chat turns | The transformation is one instruction, not a conversation; it keeps both routes to a single message. |
| Queries are cleaned, deduped and truncated tail-first | Preserves the model's own priority order and never invents synonyms. |
| Three kinds of default coexist | The UI (placeholder), persisted sessions (Pydantic default) and direct construction need different answers; see §5.3. |
| `STORED_ABSENT_VALUES` restores "no cap" | A stored decomposition without a cap must keep running uncapped instead of silently gaining `3`. |
| Absent optional keys mean "off" on update | Editing a session must never silently enable reranking (and its index) or add a cap. |
| Reranker is any `ChunkScorer`, not any retriever | Its scores must be comparable across the pool; parallel/ensemble averages are not. |
| The factory never builds the reranker | A retriever needs chunks, persistence and an index, which only the index setup has. |
| Reranking runs only for ≥2 queries and scores the original message | With one query there is no pool; scoring the user's message prevents transformed-query drift from redefining relevance. |
| Merge is round-robin, with no score fusion | No cross-retriever score fusion is sound; round-robin keeps coverage fair and dedupe keeps the prompt small. |
| Presets are produced by the real defaulting code | A preset must equal what a session stores, so it can be compared and applied without a second source of truth. |
| Transformation config errors are pipeline runtime errors | Existing `RAGPipelineRuntimeError` handlers keep catching the optional stage; see 05. |

---

## 12. Sharp edges

* **A 1-to-n query list is coerced with `str()` before cleaning.** A JSON `null`
  element becomes the literal query `"None"`, and a nested object becomes its
  Python `repr`. Only the rewriter type-checks its value (it rejects non-strings
  and blanks). Validate custom prompts/models with `["a", "b"]` in mind.
* **All cleaned-away queries yield an empty list, not an error.** `transform`
  returns `queries=[]`; the pipeline then raises
  `"Query transformation returned no queries."` The failure surfaces one layer
  up, not inside the transformer.
* **A deterministic FC failure burns the whole retry budget** because retries are
  identical. A `function_call_max_trials` of 10 on a misconfigured model means 10
  calls per turn.
* **`history_window` is not clamped at runtime.** `0` (or negative) disables
  history; a large value includes the whole conversation, truncated only by the
  model's context window.
* **`max_subqueries` has three different meanings by path**: placeholder/default
  `3`, constructor default `None`, stored-absent `None`. Read §5.3 before
  debugging "why did it emit five sub-queries".
* **The progress event from the transformer has no `queries` key.** The full list
  is published by the pipeline in the `retrieving` payload; a consumer that
  treats any narrative update as a query list will corrupt its view (this is
  documented in `RAG_constants.py`).
* **`{queries}` in the generation prompt is `"; ".join(...)`**, so a very large
  query list inflates the generation prompt as well.
* **Preset params include explicit `null`s** (`reranker`, and `max_subqueries` for
  the decomposer). Sending a preset unchanged to a new session keeps those `null`s.
* **The rewriter cannot take a reranker**, by schema and by validation. Adding one
  returns the "emits a single query" error, not a silent ignore.
* **`RAGTransformationConfigError` is a `RAGPipelineRuntimeError`**, so a generic
  pipeline error handler also catches configuration mistakes; the job message
  shows the text only, never the class.

---

## 13. Where to change what

| You want to change… | Change |
| --- | --- |
| The instruction sent to the model | the `TEMPLATES` dict of the matching `Default*Prompt` in `DashAI/back/models/RAG/prompts/transformation/`, or a custom prompt's `template` |
| A new technique | subclass `LLMQueryTransformation`, set `EXPECTED_FUNCTION`, `ARGUMENT_KEY`, `FUNCTION_DESCRIPTION`, `FUNCTION_PARAMETERS` and `TRANSFORMATION_PROMPT_BASE`, implement `_render_prompt` / `_parse_arguments` (and `_finalize_queries`), add `metadata`, register it |
| A new prompt family | subclass `QueryTransformationPrompt` in `prompts/transformation/transformation_prompt.py` with its `required_placeholders`, then a `Default*` + `Custom*` pair and register them |
| The accepted output shapes | `DashAI/back/models/RAG/transformation/llm_output_parser.py` (selection precedence, bare arrays, previews) |
| Retry policy or history formatting | `llm_query_transformation.py` (`_call_function_calling`, `format_history`) |
| A new parameter on all techniques | `LLMQueryTransformationSchema` + the corresponding `kwargs.pop` in `__init__` |
| A new parameter on multi-query techniques only | `MultiQueryTransformationSchema` (and `STORED_OPTIONAL_KEYS` if absence must mean "off") |
| Per-technique caps | `_finalize_queries` in `expansion.py` / `decomposition.py` |
| Default LLM or helper-LLM sampling | `RAG_defaults.py` (`default_function_calling_llm`, `_FUNCTION_CALLING_LLM_PARAMS`, `DEFAULT_RAG_HELPER_LLM_TEMPERATURE`, `merge_rag_helper_llm_params`) |
| Default reranker | `RAG_defaults.py` (`default_query_reranker`) |
| Validation rules or messages | `DashAI/back/services/RAG/query_transformation_validation.py` |
| Preset ordering, texts or recipe shape | `DashAI/back/services/RAG/query_transformation_presets.py` and the transformer's `metadata` |
| How multiple queries are merged or reranked | `DashAI/back/models/RAG/RAG_pipeline.py` (`multi_query_retrieval`, `merge_round_robin`, `_rerank_pool`) |
| Where the transformer is attached to the pipeline | `DashAI/back/services/RAG/setup_service.py` (`_pipeline_from_index`) |

When you change a schema, remember the three defaults (§5.3) and that stored
sessions are **not** migrated: a new placeholder only reaches new sessions, and
an omitted key on an update keeps its "off" meaning. The rebuild procedure after
schema changes is in
[`05-known-limitations.md`](./05-known-limitations.md#maintenance).

---

## 14. Related docs

- [`01-overview.md`](./01-overview.md): pipeline stages, component types and the
  component catalog (the three transformers and their prompts).
- [`02-backend-architecture.md`](./02-backend-architecture.md): service layer,
  pure factories, validation and `RAGPipeline`.
- [`05-known-limitations.md`](./05-known-limitations.md): the authoritative list
  of constraints for this stage
  ([Query Transformation](./05-known-limitations.md#query-transformation) and
  [Query transformation reranker](./05-known-limitations.md#query-transformation-reranker)).
- [`10-retrievers.md`](./10-retrievers.md): retrievers, `ChunkScorer`,
  `rerank_chunks` and index setup.
- [`14-prompts-and-llm.md`](./14-prompts-and-llm.md): prompts, template
  injection, forking and the LLM components.
- [`19-frontend-documents-and-trace.md`](./19-frontend-documents-and-trace.md):
  how the per-query trace and the trailing rerank entry are rendered.
