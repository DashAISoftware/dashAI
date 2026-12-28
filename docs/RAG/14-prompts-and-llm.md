# Prompts and LLM Resolution

This page describes the two halves of the RAG module's text machinery:

- **Prompts**: the component classes that render templates, and the
  content-addressed library that stores them, binds them to sessions and
  versions them through history snapshots.
- **LLMs**: how a model reference becomes a database record and a lazily
  constructed backend, and which parameters RAG overrides.

The two meet in `SetupService.build_pipeline()`, which instantiates the prompt
model eagerly and hands every LLM to the pipeline as a `LazyLLM` proxy.

Related pages: [`01-overview.md`](./01-overview.md) for the stage map,
[`02-backend-architecture.md`](./02-backend-architecture.md) for the service
layer, [`05-known-limitations.md`](./05-known-limitations.md) for the
behaviours that surprise people, [`10-retrievers.md`](./10-retrievers.md) for
the agentic retrievers that consume evaluation prompts,
[`12-query-transformation.md`](./12-query-transformation.md) for the stage that
consumes transformation prompts, and
[`16-jobs-and-model-lifecycle.md`](./16-jobs-and-model-lifecycle.md) for the
job/cache side of model loading.

---

## 1. Map of the prompt system

Every prompt component registers under the single generic type `"Prompt"`:

```python
# DashAI/back/models/RAG/prompts/base_prompt.py:31
class BasePrompt(ConfigObject):
    TYPE: Final[str] = "Prompt"
```

There is no `"GenerationPrompt"` or `"EvaluationPrompt"` registry type. The
families are expressed by Python inheritance only, and the abstract anchors are
**not registered**: they exist as `component_field(parent=...)` filters and as
`isinstance`/`issubclass` guards. `ComponentRegistry.get_child_components()`
matches by class-name string against `__bases__` (non-recursive) or `__mro__`
(recursive), so an unregistered anchor still works as a parent
(`dependencies/registry/component_registry.py:513-547`).

### 1.1 The four families

| Family | Stage | Abstract anchor(s) | Registered concretes | Output contract |
|---|---|---|---|---|
| **Generation** | answer synthesis | `RAGGenerationPrompt` | `DefaultRAGGenerationPrompt`, `DefaultQARAGGenerationPrompt`, `CustomRAGGenerationPrompt` | free-form text; `RAGPipeline._generate_answer` requires a `str` |
| **Transformation** | pre-retrieval query rewriting / expansion / decomposition | `QueryTransformationPrompt`, `QueryRewritingPrompt`, `QueryExpansionPrompt`, `QueryDecompositionPrompt` | `DefaultQueryRewritingPrompt`, `CustomQueryRewritingPrompt`, `DefaultQueryExpansionPrompt`, `CustomQueryExpansionPrompt`, `DefaultQueryDecompositionPrompt`, `CustomQueryDecompositionPrompt` | one OpenAI-style function call (`rewrite_query`, `expand_query`, `decompose_query`) |
| **Agentic-retriever evaluation** | retrieval sufficiency | `AgenticRetrieverPrompt` | `DefaultAgenticRetrieverPrompt`, `CustomAgenticRetrieverPrompt` | function call `evaluate_agentic_retrieval` |
| **Agentic-reranker evaluation** | candidate filtering | `AgenticRerankerPrompt` | `DefaultAgenticRerankerPrompt`, `CustomAgenticRerankerPrompt` | function call `select_best_chunks` |

Registration lives in one place,
`DashAI/back/initial_components.py:1090-1105` (imports at `:400-418`): thirteen
concrete classes, no aliases; the registered name always equals the class
name.

### 1.2 Unregistered anchors

| Class | File | Role |
|---|---|---|
| `BasePrompt` | `models/RAG/prompts/base_prompt.py:31` | `TYPE`, `SCHEMA`, `check_template`/`validate_nested_template`, rendering primitives |
| `RAGGenerationPrompt` | `generation/RAG_generation_prompt.py:6` | generation contract, `{input}`/`{chunks}`/`{queries}` |
| `AgenticRetrieverPrompt` | `evaluation/agentic_retriever_prompt.py:30` | sufficiency contract + `format(...)` |
| `AgenticRerankerPrompt` | `evaluation/agentic_reranker_prompt.py:27` | filter contract + `format(...)` |
| `QueryTransformationPrompt` | `transformation/transformation_prompt.py:17` | `_render`, `_validate`, `{input}`/`{history}` |
| `QueryRewritingPrompt` | `transformation/transformation_prompt.py:123` | 1-to-1 anchor |
| `QueryExpansionPrompt` | `transformation/transformation_prompt.py:153` | 1-to-*n* anchor (`{n}`) |
| `QueryDecompositionPrompt` | `transformation/transformation_prompt.py:185` | 1-to-*n* anchor (`{n_max}` optional) |

Where the anchors are used as parents:

- `component_field(parent="QueryTransformationPrompt")` on the transformer's
  `prompt` parameter (`models/RAG/transformation/llm_query_transformation.py:133`).
- `component_field(parent="AgenticRetrieverPrompt")` on both agentic retriever
  components (`retrievers/composite/agentic_single_retriever.py:182`,
  `agentic_ensemble_retriever.py:183`).
- `component_field(parent="AgenticRerankerPrompt")` on the agentic reranker
  (`agentic_reranker_retriever.py:203`).

Construction also enforces the family, independently of the UI: each prompt reference
is checked by the `PromptStrategy` of its family (`models/RAG/nested_components.py`).
The strategy checks the template through the prompt class's `validate_nested_template`,
which requires the class's `required_placeholders`, and a component outside the family
fails in `resolve_subclass`.

### 1.3 How a prompt becomes a live object

```
Registry (type "Prompt", 13 classes)
   │
   ▼
Session parameters: {"component": "<Class>", "params": {"template": ..., "language": ...}}
   │  RAGPipelineConfig.from_kwargs
   ▼
RAGModelsFactory.create_prompt → PromptFactory.create   (pure: no DB, no FS)
   │  registry[name]["class"]      → RAGComponentNotFoundError on miss
   │  prompt_class.SCHEMA(**params) → pydantic validation
   │  prompt_class(**params)        → instance
   ▼
RAGPipeline(prompt_model=...)
   ├─ generation:     prompt_model.format(input=..., chunks=..., queries=...)
   ├─ transformation: transformer.prompt.format(input=..., history=..., n/n_max=...)
   └─ evaluation:     retriever/reranker prompt .format(...) inside the evaluators
```

`PromptFactory` is explicitly "Pure factory for prompt models. Phase 1 only, no
DB." (`models/RAG/prompts/prompt_factory.py:1`) and returns a frozen dataclass
with a single `model` field. All persistence happens in `PromptService`.

---

## 2. Generation prompts

### 2.1 `RAGGenerationPrompt`: the contract

`DashAI/back/models/RAG/prompts/generation/RAG_generation_prompt.py:6-67`.

```python
required_placeholders = ["{input}", "{chunks}"]
optional_placeholders = ["{queries}"]
```

`render_queries(template, queries)` delegates to
`BasePrompt.render_optional(template, "{queries}", queries)`. The class docstring
states the contract for the optional token: the pipeline supplies the
transformed queries joined with `"; "` when the transformation stage ran, and
`None` otherwise, in which case "the whole physical line containing the token is
removed, so no dangling 'search queries' section is left behind" (`:11-17`).

`format(input, chunks, queries=None, **kwargs)` is abstract
(`NotImplementedError`); the signature documents the three values the pipeline
passes.

### 2.2 `DefaultRAGGenerationPrompt`

`generation/default_RAG_generation_prompt.py:97-188`.

**Templates.** `TEMPLATES` has `"en"`, `"es"` and `"pt"`, same placeholder
layout. The English text:

```
You are a helpful AI assistant with access to a set of retrieved documents.
Use the documents below to support your answer. Prioritize information from the
documents over your own knowledge. If the documents do not contain relevant
information, say so clearly rather than guessing.

User message:
{input}
Search queries used for retrieval: {queries}

Retrieved documents:
{chunks}

Answer the user's message based on the documents above. Cite the source of each
claim with its document number in square brackets, such as [1], right after the
claim. Prefer inserting the marker directly over using phrases such as "as stated
in", "according to" or "as mentioned in", unless the user asks otherwise.
Expected usage: "Dense retrieval encodes text into vectors [1] and enables
semantic matching [2]."
Usage to avoid: "As mentioned in [1], dense retrieval encodes text into vectors."
Use ONLY the numbers of the retrieved documents shown above and never invent
numbers.
```

the Spanish and Portuguese versions translate the instructions, the citation
rule and the headers
(`Mensaje del usuario:`, `Consultas de búsqueda utilizadas para recuperar:`,
`Documentos recuperados:` / `Mensagem do usuário:`,
`Consultas de pesquisa utilizadas para recuperar:`, `Documentos recuperados:`)
and keep the same three placeholders.

**Schema** (`DefaultRAGGenerationPromptSchema`, `:71-94`): `language`
(`enum_field(enum=["en", "es", "pt"])`, placeholder `"en"`) and `template`
(`string_field()`, placeholder `""`). Both are user-editable.

**Class attributes.** `SCHEMA` (`:102`), `CUSTOM_CLASS =
"CustomRAGGenerationPrompt"` (`:104`, comment: "Registered component used when a
user forks this default"), multilingual `DESCRIPTION`/`DISPLAY_NAME`, and
`metadata` (`:122-139`) with `"type": "generation"`, the two placeholder lists,
`placeholder_descriptions`, and `"templates": TEMPLATES`.

**Constructor** (`:144-152`):

```python
self.language = kwargs.pop("language")
self.template = kwargs.pop("template")
```

Bare `kwargs.pop` means `KeyError` if either is missing, **no fallback to
`TEMPLATES`**, and no validation. The template is injected earlier: either by
`SessionValidationService._validate_component_params()`, which writes
`metadata["templates"][language]` into the payload before schema validation
(`services/RAG/session_validation_service.py:531-543`), or by
`PromptService.resolve_prompt_id_to_component()` when a stored prompt id is
materialized (`services/RAG/prompt_service.py:1312-1380`).

**`format`** (`:154-188`) validates, drops the `{queries}` line when needed,
then substitutes `{input}` and `{chunks}` in one pass:

```python
if not self.validate_template(self.template):
    raise RAGPromptTemplateError(
        "Template is missing required placeholders:"
        f" {self.required_placeholders}"
    )
buffer = self.render_queries(self.template, queries)
return self.render_placeholders(buffer, {"{input}": input, "{chunks}": chunks})
```

### 2.3 `DefaultQARAGGenerationPrompt`: the extractive variant

`generation/default_QA_RAG_generation_prompt.py:103-196`.

The QA default is not a cosmetic variant. Its template imposes a stricter
epistemic contract, in all three languages:

- answer **using ONLY the information found in the documents below**;
- on failure, respond with a fixed refusal and explain what is missing
  (`"I don't know"`, `"No lo sé"`, `"Não sei"`);
- cite the source of each claim with its `[n]` marker, as the general default
  does (§2.2);
- end with an answer cue (`Answer:`, `Respuesta:`, `Resposta:`) and call the
  input a *question* rather than a *message*.

The general default instead says "Prioritize information from the documents over
your own knowledge"; it permits world knowledge, the QA one forbids it. Nothing
selects between them automatically; the session default is
`DefaultRAGGenerationPrompt` (`services/RAG/session_defaults_service.py:25`,
`services/RAG/prompt_service.py:68`).

**The `CUSTOM_CLASS` quirk.** `DefaultQARAGGenerationPrompt.CUSTOM_CLASS` is
`"CustomRAGGenerationPrompt"` (`:155`), the *same* class the general default
forks into. Forking a QA prompt therefore produces a row whose class does not
signal "QA"; the behaviour survives only because the fork copies the template
text into the new row (`PromptService.fork_prompt`, `:946-1046`). If you need a
QA-specific class, changing `CUSTOM_CLASS` here is the only lever.

Otherwise the QA class mirrors the general one: same schema shape, same
multilingual metadata (`"type": "generation"`), no own
`required_placeholders`/`optional_placeholders` (inherited), identical
`__init__`/`format` logic. Because it declares no `"templates"`-only metadata
difference, it is seeded exactly like the general default.

### 2.4 `CustomRAGGenerationPrompt`

`generation/custom_RAG_generation_prompt.py:9-73`.

- The class a user forks to and the one the "new prompt" flow offers for
  generation.
- `SCHEMA` inherited (`PromptSchema`): only `template`.
- `metadata` has `"type": "generation"` and the placeholder lists but **no
  `"templates"` key**, so `PromptService._default_prompt_specs()` skips it:
  custom classes are never seeded.
- `__init__`: `self.template = kwargs.pop("template")` (KeyError if absent, no
  validation); `format` validates then renders exactly like the default.
- No `language` field and no `DESCRIPTION`; its `DISPLAY_NAME` is
  "Custom RAG Generation Prompt" (`custom_RAG_generation_prompt.py:16-22`).

### 2.5 What the pipeline actually passes

`RAGPipeline._build_prompt()` (`models/RAG/RAG_pipeline.py:872-918`):

| Argument | Value |
|---|---|
| `input` | the current user message (last chat entry's `content`) |
| `chunks` | one block per retrieved chunk, joined with `"\n\n"` |
| `queries` | `"; ".join(transformed_queries)` when transformation ran, else `None` |

The chunk block is built by `_build_chunk_references()` (`RAG_pipeline.py:695`).
Each distinct chunk gets a citation number, counted from `FIRST_CITATION_NUMBER`
(`1`) in retrieval order, and is rendered with a `[n]` marker
(`CITATION_MARKER_TEMPLATE`, `citations.py`):

```python
citation_number = FIRST_CITATION_NUMBER + len(chunk_dict)
marker = CITATION_MARKER_TEMPLATE.format(number=citation_number)
chunks_texts.append(
    f"{marker} Document {document.file_name}{location}, "
    f"{_chunk_label(retrieved_chunk)}, text:\n {chunk_text}"
)
```

A chunk returned twice keeps its first number, so each number in the prompt has
one reference. The blocks are joined with `"\n\n"`.

`_chunk_label()` (`RAG_pipeline.py:195`) emits `chunk nº <position>` for a stored chunk and
`chunks nº <first>–<last>` (or a comma list) for a retrieve-then-expand window.
`chunk_ref(chunk)` is `f"{chunk.document_id}_{chunk.document_position}"`
(`retrievers/trace_utils.py:24`) and is both the key of the returned
reference map and the identifier used by trace nodes.

**No truncation** happens on this path: the whole chunk text is inserted. That is
the main structural difference from the evaluation prompts (§4).

**Citations are requested and checked, never resolved into the text.** The
general default and the QA default both ask the model to cite each claim with
its `[n]` marker (§2.2, §2.3). After generation, `RAGPipeline.generate()`
extracts the markers from the answer (`extract_citation_numbers`) and compares
them with the citation numbers of the retrieved chunks (`find_invalid_citations`).
A marker that matches no chunk is **not fatal**: it is logged as a warning
(`describe_invalid_citations`) and the answer keeps it as plain text, because an
answer may quote a document's own bracketed footnotes. The backend does not
rewrite the markers. Provenance travels separately as `RAGGenerationOutput.chunks`,
a `Dict[str, ChunkReference]` whose entries carry `document_id`, `document_name`,
`document_position`, `text`, `page`, `source_positions` and `citation_number`. A
model that ignores the citation instruction therefore produces unchecked prose,
and the UI attribution still comes from `chunks`.

---

## 3. Transformation prompts

### 3.1 Placeholders and anchors

`transformation/transformation_prompt.py` defines one base and three anchors:

| Class | Required | Optional | Method signature |
|---|---|---|---|
| `QueryTransformationPrompt` | `{input}`, `{history}` | n/a | `format(input, history, **kwargs)` (abstract) |
| `QueryRewritingPrompt` | `{input}`, `{history}` | n/a | `format(input, history, **kwargs)` |
| `QueryExpansionPrompt` | `{input}`, `{history}`, `{n}` | n/a | `format(input, history, n, **kwargs)` |
| `QueryDecompositionPrompt` | `{input}`, `{history}` | `{n_max}` | `format(input, history, n_max=None, **kwargs)` |

`{history}` is always required, even when the conversation is empty: the caller
passes an empty string, not `None`, so the "Conversation history (may be empty):"
block stays in place.

The class docstring records two decisions (`:18-29`):

- templates are rendered with plain `.replace` rather than `str.format`
  "because the function-call JSON contract embedded in the templates contains
  braces that `str.format` would try to interpret";
- optional placeholders vanish together with their whole physical line, so
  "Do not produce more than {n_max} sub-queries." disappears when no cap is
  configured instead of leaving a dangling fragment.

`QueryTransformationPrompt._render()` (`:47-82`) applies every optional value to
the raw template first, then substitutes the required values in one pass, the
same order as `chunk_prompt_rendering.render_template`. `_validate()` raises
`RAGPromptTemplateError("Template is missing required placeholders: [...])").

### 3.2 The default classes

| Class | `CUSTOM_CLASS` | `metadata` | `{n}`/`{n_max}` in text |
|---|---|---|---|
| `DefaultQueryRewritingPrompt` | `CustomQueryRewritingPrompt` | `"type": "transformation"`, `"technique": "rewriting"`, `"variant": "default"` | n/a |
| `DefaultQueryExpansionPrompt` | `CustomQueryExpansionPrompt` | `"technique": "expansion"`, `"variant": "default"` | `{n}` three times |
| `DefaultQueryDecompositionPrompt` | `CustomQueryDecompositionPrompt` | `"technique": "decomposition"`, `"variant": "default"` | `{n_max}` on its own line |

Each ships `TEMPLATES` for `en`, `es`, `pt`, a schema with `language`
(enum `en/es/pt`, placeholder `"en"`) and `template` (placeholder `""`), and a
constructor that is *stricter* than the generation defaults:

```python
self.language = kwargs.pop("language")                  # KeyError if absent
if "template" in kwargs:
    self.template = kwargs.pop("template")
else:
    self.template = TEMPLATES.get(self.language, "")
if not self.template:
    raise RAGPromptTemplateError(f"No template available for language: {self.language}")
self._validate()                                        # missing placeholders fail here
```

`metadata["variant"] == "default"` matters beyond documentation:
`PromptService._is_default_component()` treats a class as code-owned when it has
`variant == "default"` **or** a name starting with `Default`, and that is what
makes the four-row (`Default*`) seeding and the fork-to-`Custom*` rule work.

The English rewriting template is representative (abridged to the operative
lines):

```
You are a query rewriting assistant. Rewrite the user message into exactly one
self-contained search query that captures the real information need, folding in
details from the conversation history only when the new message depends on
earlier context.

Conversation history (may be empty):
{history}

Current user message:
{input}

Respond with ONLY one JSON object in this exact OpenAI-style function call
format, with no markdown fences and no extra text:
{"name": "rewrite_query", "arguments": {"query": "...", "message": "...",
 "justification": "..."}}
```

Expansion adds `Produce exactly {n} concise, independent search queries or
keyword phrases.`; decomposition adds the single line `Do not produce more than
{n_max} sub-queries.` whose line-drop behaviour is the reason the cap is
optional (`es`: `No generes más de {n_max} subconsultas.`, `pt`: `Não gere mais de
{n_max} subconsultas.`).

### 3.3 Custom transformation prompts

`CustomQueryRewritingPrompt`, `CustomQueryExpansionPrompt`,
`CustomQueryDecompositionPrompt` share one shape: no `SCHEMA` (so
`PromptSchema`, template only), no `language`, no `templates`,
`variant: "custom"`, `__init__` pops `template` and calls `_validate()`, and
`format` validates then renders. Requirements are the same placeholder sets as
their anchors, so a custom expansion prompt without `{n}` is rejected at
construction time, which is what the API surfaces as a 400 when saving it to
the library.

### 3.4 What the stage passes

| Transformer | Call | Function / argument key | Bare-list tolerance |
|---|---|---|---|
| `LLMQueryRewriter` | `prompt.format(input=message, history=history_block)` (`transformation/rewriting.py:114-116`) | `rewrite_query` / `query` | no |
| `LLMQueryExpander` | `format(input=..., history=..., n=self.n_queries)` (`expansion.py:159-165`) | `expand_query` / `queries` | yes |
| `LLMQueryDecomposer` | `format(input=..., history=..., n_max=self.max_subqueries)` (`decomposition.py:172-178`) | `decompose_query` / `queries` | yes |

The history block is produced by the module-level `format_history(history, window)`
in `transformation/llm_query_transformation.py` (`:65-120`) and is a `"role: content"` line list. The
prompt is rendered **once** and sent verbatim on both routes (function call when
`supports_function_calling()` is true, tolerant text parser otherwise).

---

## 4. Evaluation prompts

These two families are what the agentic retrievers use to decide whether the
pool is good enough and how to filter it. They share a rendering module,
`evaluation/chunk_prompt_rendering.py`, and own the only structured output
contracts in the prompt subsystem.

### 4.1 Agentic retriever (sufficiency)

`evaluation/agentic_retriever_prompt.py:30-188`.

```python
required_placeholders = ["{input}", "{chunks}"]
optional_placeholders = [
    "{pool_size}", "{topk}", "{round}", "{max_rounds}", "{remaining}",
    "{retriever.description}", "{documents.names}", "{documents.description}",
]
```

`format()` (`:116-188`) takes `input`, `chunks` (preformatted `str` or structured
`ChunkPayload`s), `pool_size`, `top_k`, `retrievers`, `documents`,
`round_number`, `max_rounds`, `remaining`. Notes:

- the **argument** is `top_k`, the **token** is `{topk}` (no underscore);
- `retrievers` maps to `{retriever.description}` (singular) and holds the whole
  JSON catalog;
- when `remaining` is omitted and both `pool_size` and `top_k` are known, the
  prompt derives `remaining = max(top_k - pool_size, 0)` (`:170-171`).
  `RetrievalEvaluator.evaluate()` also passes it explicitly
  (`retrievers/composite/retrieval_evaluator.py:209`), so the derivation is a
  guarantee rather than the usual path.

**The default text** (`DefaultAgenticRetrieverPrompt.TEMPLATES["en"]`) is a long
instruction set. Its load-bearing sentences:

- `This is evaluation round {round} of at most {max_rounds}.`
- `Chunk positions are ZERO-BASED: a document with C chunks has valid positions
  0 through C-1. Never use C or a larger number as a position.`
- `The listed chunks ARE the current pool.`
- `Any configured top_k shown in the catalog is the child's own default, not a
  cumulative-call ceiling.`
- `"call_retrievers" maps 1-based retriever indices ... to the number of
  ADDITIONAL chunks to retrieve from that retriever next.`
- `"request_specific_chunks"` and `"discard_specific_chunks"` are mutually
  exclusive for the same chunk.
- `Respond with ONLY one JSON object, with no markdown fences and no extra text.`

Constructor (`:397-423`): `language` is mandatory; `template` is optional and
falls back to `TEMPLATES.get(language, "")`; an empty or unknown result raises
`RAGPromptTemplateError("No template available for language: ...")`; `_validate()`
runs immediately, so a broken default fails at assembly, not at first answer.

`metadata` carries `"type": "evaluation"`, `"technique": "retriever"`,
`"templates"`, both placeholder lists and descriptions for all ten tokens.

### 4.2 Agentic reranker (filter)

`evaluation/agentic_reranker_prompt.py:27-136`.

```python
required_placeholders = ["{input}", "{chunks}"]
optional_placeholders = ["{topk}", "{documents.names}", "{documents.description}"]
```

`format(input, chunks, top_k=None, documents=None)` renders the same chunk and
document helpers and nothing else; there is no pool, round or remaining concept
here. The default text numbers the candidates and asks for a selection:
`Select at most {topk} best chunks, best first.`, then the function call
`{"selected_chunks": [<1-based candidate numbers>], "message": ...,
"justification": ...}` with "Invalid selections are rejected and must be retried"
spelled out.

Do not confuse the two index bases: the **reranker** selects *1-based candidate
numbers* from its numbered list, while the **retriever** prompt asks for
*zero-based document chunk positions*. They are different namespaces in different
prompts, and each template states its own rule.

`DefaultAgenticRerankerPrompt` follows the same constructor contract as the
retriever default (mandatory `language`, optional `template`, immediate
`_validate()`), and its `CUSTOM_CLASS` is `CustomAgenticRerankerPrompt`.

### 4.3 Chunk and document rendering

`evaluation/chunk_prompt_rendering.py`:

| Symbol | Behaviour |
|---|---|
| `CHUNK_TEXT_LIMIT = 400` | maximum characters of each chunk's text put in a prompt |
| `format_chunks(chunks)` | `str` returned verbatim; otherwise one line per chunk: `[i] (document_id=<id>, position=<pos>) <text>`, numbered **1-based**, text cut to 400 chars with a trailing `"..."` |
| `format_documents(documents)` | `(names, json)`; names joined with `", "` (`document <id>` when the name is falsy); json is the indented summary list |
| `render_optional_value(value)` | mappings/sequences → `json.dumps(..., ensure_ascii=False, indent=2)`; scalars unchanged |
| `render_template(template, required, optional=None)` | optionals first on the raw template, then one-pass required substitution |

A malformed structured payload aborts the render with `RAGPromptTemplateError`:

- `"Chunk payload {i} must be a mapping, got {type}."`
- `"Chunk payload {i} is missing required keys: {keys}."`

which the pipeline wraps as `RAGPipelineRuntimeError("Document retrieval
failed: ...")`.

### 4.4 Output parsing and the function-calling requirement

The prompts produce text; the parsers are the other half of the contract:

- **Sufficiency**: `retrievers/composite/evaluation_output.py`. `sufficient`
  must be a present boolean; `call_retrievers` values are *additional* counts
  (positive integers, index ≥ 1); request/discard maps use document ids and
  positions; the same chunk in both is rejected; an insufficient verdict with no
  action is rejected; `message`/`justification` degrade to `""`.
- **Filter**: `retrievers/composite/filter_selection.py`. Every index must be
  1-based, in range, unique; `len(selected) <= top_k`; **any** violation rejects
  the whole selection.
- **Transformation**: `transformation/llm_output_parser.py`, the tolerant one
  (fences, prose, stray braces, JSON-string `arguments`, bare nameless object,
  bare string array for expansion/decomposition, 64-candidate cap).

Unlike the transformation stage, the agentic evaluators have **no text
fallback**: `LLMRouteRunner.run()` refuses a model whose
`supports_function_calling()` is false with
`RAGRetrieverEvaluationError(f"{type(model).__name__} does not support function
calling; the LLM-backed retrievers require a model with function calling
support.")` (`retrievers/composite/llm_route_runner.py:114-119`). The agentic
retriever constructor (inherited from `LLMJudgedComposite`) performs the same
check earlier and raises `RAGRetrieverCompositeValidationError`
(`retrievers/composite/llm_judged_composite.py:115-119`).

Rejected verdicts are retried with the error appended:
`f"{prompt_text}\n\nYour previous decision was rejected: {feedback}. Correct it
and call the function again."` (up to `function_call_max_trials`, default 3,
maximum 10).

---

## 5. Rendering internals

### 5.1 `render_placeholders`: one regex pass

`base_prompt.py:73-101`:

```python
if not values:
    return template
tokens = sorted(values, key=len, reverse=True)
pattern = re.compile("|".join(re.escape(token) for token in tokens))
return pattern.sub(lambda match: str(values[match.group(0)]), template)
```

Consequences, all stated in the docstring:

- matching happens against the **original** template, in one left-to-right pass;
- a value that itself contains a token (a user message containing `"{input}"`, a
  chunk containing `"{chunks}"`) is **not** re-expanded;
- tokens are sorted **longest first**, so `"{n}"` cannot shadow `"{n_max}"`;
- values are coerced with `str`, so `None` would become `"None"`; this helper is
  never used for optional placeholders;
- an empty `values` mapping returns the template unchanged and compiles nothing.

### 5.2 `render_optional`: the line-drop contract

`base_prompt.py:104-132`:

```python
if value is None:
    kept = []
    for line in template.split("\n"):
        if key not in line:
            kept.append(line)
    return "\n".join(kept)
return template.replace(key, str(value))
```

- `None` removes **every physical line** containing the token, newline-joined
  back; the blank lines around it survive, which is why the templates read
  cleanly with and without the optional block;
- `""` is not `None`: the line stays and the token becomes empty;
- because it runs on the raw template, inserted user/chunk text is never
  scanned.

### 5.3 The ordering rule

Every family resolves optionals first, then requireds:

```python
buffer = self.render_queries(self.template, queries)          # generation
buffer = self._render(self.template, required, optional)      # transformation
render_template(self.template, required, optional)            # evaluation
```

The comment repeated in all three generation `format` implementations states why:
"Optional placeholders resolve on the raw template first so input text containing
a token such as `{queries}` is never mistaken for the template's own token.
Required substitution is then single-pass, so inserted text is not re-expanded."
(`default_RAG_generation_prompt.py:183-186` and siblings).

### 5.4 What "validation" actually checks

`BasePrompt.validate_template()` is a substring test with the braces included:

```python
return all(placeholder in template for placeholder in cls.required_placeholders)
```

It does **not** check that a token appears exactly once, that optional tokens are
well-formed, that JSON output shape is present, or that `{input}` is not
commented out. `all(...)` over an empty list would accept anything. The real
strictness lives in the parsers at run time, not at save time.

Exact messages:

| Condition | Message | Raised as |
|---|---|---|
| missing required token | `"Template is missing required placeholders: ['{input}', '{chunks}']"` | `RAGPromptTemplateError` (in `format`/`_validate`) |
| unknown/unregistered class | `"Component {class} is not registered in the registry."` | `RAGPromptValidationError` |
| registered but not a prompt | `"Component {class} is not a valid Prompt subclass."` | `RAGPromptValidationError` |
| placeholders missing (service) | `"Invalid template for prompt {class}. Required tokens are: [...]"` | `RAGPromptValidationError` |
| wrong family for a slot | `"Component {component} cannot be used for this prompt slot."` | `RAGPromptValidationError` |
| both template keys | `"Prompt parameters must not include both 'template' and 'templates'."` | `RAGPromptValidationError` |
| non-string template | `"'template' must be a string, got {type}."` | `RAGPromptValidationError` |
| blank template where text is required | `"'{where}' must not be blank; provide a template containing the required placeholders."` (`BasePrompt.check_template`) | `RAGPromptValidationError` |
| neither key where text is required | `"Prompt parameters must include 'template' or 'templates'."` | `RAGPromptValidationError` |
| bad `templates` container | `"'templates' must be a non-empty object mapping languages to templates."` | `RAGPromptValidationError` |
| bad language key | `"'templates' keys must be non-empty language codes."` | `RAGPromptValidationError` |
| blank language entry | `"'templates' entry '{lang}' must be a non-empty string."` | `RAGPromptValidationError` |
| unknown language at construction | `"No template available for language: {language}"` | `RAGPromptTemplateError` |
| missing `language` kwarg | `KeyError` | not a prompt error |

The service-level shape check,
`PromptService.validate_prompt_params_shape(parameters, *, allow_missing=True,
allow_blank_template=True)`, is what the API and session validation call. The
strict call (`allow_missing=False, allow_blank_template=False`) is used by
`create`, `update_library_prompt`, `fork_prompt` and the draft path.

### 5.5 Construction-time validation matrix

| Family | `language` required | `template` falls back to `TEMPLATES` | Validated at `__init__` |
|---|---|---|---|
| `DefaultRAGGenerationPrompt` | yes | no | no |
| `DefaultQARAGGenerationPrompt` | yes | no | no |
| `CustomRAGGenerationPrompt` | n/a | n/a | no |
| `DefaultAgenticRetrieverPrompt` | yes | yes | yes |
| `CustomAgenticRetrieverPrompt` | n/a | n/a | yes |
| `DefaultAgenticRerankerPrompt` | yes | yes | yes |
| `CustomAgenticRerankerPrompt` | n/a | n/a | yes |
| `DefaultQuery{Rewriting,Expansion,Decomposition}Prompt` | yes | yes | yes |
| `CustomQuery{Rewriting,Expansion,Decomposition}Prompt` | n/a | n/a | yes |

The two generation defaults are the exception because the backend injects their
template from metadata before they are constructed; they only fail when
formatted.

---

## 6. The prompt library

### 6.1 Tables

`rag_prompt` (`dependencies/database/models.py:1238-1284`):

| Column | Meaning |
|---|---|
| `id` | primary key, `sqlite_autoincrement=True` so ids are never reused |
| `class_name` | registered prompt component |
| `name` | display name; `NULL` for drafts |
| `parameters` | `{"template": ...}` or `{"templates": {...}, "language": ...}` |
| `parameters_hash` | SHA-256 of `{"class_name", normalize(parameters)}`, **globally UNIQUE** |
| `is_library` | user-owned and editable |
| `is_default` | code-owned and immutable |
| `based_on_id` | fork lineage, deliberately a **soft** reference (no FK) |
| `created`, `last_modified` | timestamps, `onupdate` on any UPDATE |

`rag_session_prompt` (`models.py:1287-1308`): primary key
`(session_id, slot_path)`, `prompt_id` FK with `ON DELETE RESTRICT`, and
`language`: "Only meaningful for default prompts, whose parameters carry one
template per language."

`rag_pipeline.prompt_id` is a `SET NULL` snapshot of the last build, not the
source of truth.

### 6.2 Scopes and the hash

`parameters_hash` covers the class name as well as the parameters, so a
rewriting prompt and an expansion prompt may share template text without
colliding:

```python
payload = {"class_name": class_name, "parameters": normalize_params(params)}
sha256(json.dumps(payload, sort_keys=True))
```

`normalize_params()` is a JSON round-trip with `sort_keys=True`, so key order
cannot produce two hashes for the same payload. `services/RAG/utils.py` holds
both helpers; the LLM service reuses `build_parameters_hash` with a
`{"__class__": ...}` key instead.

| Scope | Flags | Created by | Visible in library | Editable | Deletable |
|---|---|---|---|---|---|
| default | `is_default=1` | seeding from registry metadata | yes | no (fork) | no |
| library | `is_library=1` | `create`, `fork_prompt`, draft promotion | yes | yes (`PATCH`) | yes |
| draft | neither | `get_or_create`, session-local edits | no | no | no |

### 6.3 Default seeding

`PromptService._default_prompt_specs()` walks
`registry.get_components_by_types(select="Prompt")` and keeps a component when
its class subclasses `BasePrompt`, declares a non-empty
`metadata["templates"]`, and is "default" by `variant == "default"` or a
`Default` name prefix. Each spec becomes

```python
{"templates": copy.deepcopy(templates), "language": "en"}
```

so the canonical row owns **every** language and `"en"` is only the default
selection. The deep copy is deliberate: a seeded row is a mutable DB object, and
sharing the class dict would let an edit leak into every other prompt built from
that metadata.

Seeding runs lazily (`_ensure_default_prompts`) inside one SAVEPOINT per spec, so
a concurrent insert cannot abort the rest. It also **demotes** a second
`is_default` row for the same class whose hash is not canonical, keeping it as a
draft so bound sessions keep their text.

### 6.4 Slots, bindings and precedence

`slot_path` names the pipeline location:

- `generation` → top-level `parameters.prompt` (no container);
- `query_transformation.prompt`;
- `retriever_model.prompt`, `retriever_model.children[0].prompt`, etc.

Slot discovery walks component references and treats a schema property as a slot
when its `placeholder` is itself a prompt component reference; the placeholder's
class supplies `expected_base`. The generation slot is always first and typed as
`RAGGenerationPrompt`.

At **save** time (`sync_session_bindings`):

```mermaid
flowchart TD
  A[slot discovered in the prompt-free parameters] --> B{input sent for this slot?}
  B -- yes --> C[materialize_prompt_input: by prompt_id or component]
  B -- no --> D{existing binding?}
  D -- yes --> E[re-read row and re-check class is still valid for the slot]
  D -- no --> F[slot default: generation default or schema placeholder]
  C --> G[upsert rag_session_prompt row, flush]
  E --> G
  F --> G
  G --> H[delete bindings for slots that do not exist]
```

At **read** time (`inject_prompt_slots`) the order is: explicit `overrides`
(legacy sessions) → a caller-supplied id map → the stored binding → the slot
default. Nothing is written.

A session may therefore never hold a prompt that its slot does not accept: the
existing binding is re-validated on every save, and an invalid one raises
`"Prompt {id} bound to slot {slot} is not valid for that slot."` rather than
being silently kept.

### 6.5 Copy-on-write and forking

```mermaid
flowchart LR
  D[default row<br/>is_default=1] -->|session edits the template| E[draft row<br/>Custom* class, based_on_id=D]
  D -->|POST /prompt/{id}/fork| F[library row<br/>Custom* class, based_on_id=D]
  E -->|create with same content| G[library row<br/>promoted draft]
  L[library row<br/>is_library=1] -->|session edits the template| H[draft row<br/>same class]
  L -->|bound sessions read| L
```

Rules that go with it:

- editing a **library** row in place propagates to every session bound to it:
  bindings read the row fresh;
- a **session-local edit** of a default becomes a draft of the default's
  `CUSTOM_CLASS` storing only the template text (the `language` selector is
  dropped so both paths hash the same content), with `based_on_id` recording
  lineage;
- sending a template that merely restates the default's active text is **not**
  an edit: `_template_matches_default()` keeps the live default binding, so
  round-tripping a session does not fork it;
- forking a default produces a **library** row of the `CUSTOM_CLASS` with
  `based_on_id`, single-language;
- forking a library row keeps its class and content and is idempotent when the
  content already exists, but a different requested name raises
  `PromptConflictError("A library prompt named '{name}' already owns this
  content.")` instead of silently dropping the name;
- drafts are private: they are hidden from listings, `GET /prompt/{id}` returns
  **409** for them, and a session cannot adopt another session's draft by id.

### 6.6 Deletion and refusals

`DELETE /api/v1/prompt/{id}` refuses:

| Condition | Status | Message |
|---|---|---|
| `detach` and `cascade_sessions` together | 400 | `Choose either detach or cascade_sessions, not both.` |
| default row | 409 | `Built-in default prompts cannot be deleted.` |
| draft row | 409 | `Only prompts created from the prompt library can be deleted.` |
| in use, no option given | 409 | `This prompt is used by these RAG sessions: <names>. Delete them with it to continue.` (plus a `sessions` list in the body) |
| `cascade_sessions` without a session service | 409 | `Deleting a prompt in use requires the session service.` |

Two options resolve the in-use case:

- `cascade_sessions=true` deletes the sessions with the prompt, in one
  transaction (`SessionDocumentService.delete_session(..., commit=False)`), and
  unlinks the `rag_session_prompt` rows explicitly because SQLite does not
  enforce that foreign key.
- `detach=true` keeps the sessions: a content-identical draft is created and
  every binding and pipeline snapshot is repointed at it, then the library row
  is deleted (the draft can only take the hash once the library row releases it).

A plain delete nulls `rag_pipeline.prompt_id` instead of deleting the pipeline
row, because that row is the session's build history.

### 6.7 Endpoint summary

Full request/response detail lives in
[`15-rest-api-reference.md`](./15-rest-api-reference.md). In brief:

| Method and path | Calls | Success | Errors |
|---|---|---|---|
| `POST /api/v1/prompt/` | `create` | 201 `{"id": n}` | 409 duplicate/bound draft, 400 validation, 500 generic |
| `GET /api/v1/prompt/` | `get_all` | 200 list | none handled |
| `GET /api/v1/prompt/library` | `get_library` | 200 list | 500 with message |
| `GET /api/v1/prompt/{id}` | `get` | 200 one | 404, 409 draft, 500 |
| `PATCH /api/v1/prompt/{id}` | `update_library_prompt` | 200 one | 404, 409 default/draft/duplicate, 400 validation, 500 |
| `POST /api/v1/prompt/{id}/fork` | `fork_prompt` | 201 one | 404, 409 draft/default/name clash, 400, 500 |
| `DELETE /api/v1/prompt/{id}` | `delete` | 204 | 400 both options, 404, 409 in-use/default/draft, 500 |

Sessions receive their prompts through the session endpoints: the request body
accepts a `prompts` map (`{slot_path: {"prompt_id": n} | {"component": ...,
"params": {...}}}`) whose entries win over prompts embedded in `parameters`
(`api/api_v1/schemas/generative_session_params.py:12-23`).

---

## 7. `PromptService` responsibilities

`services/RAG/prompt_service.py` (3173 lines) is the only SQL layer for prompts.
Constructor: `PromptService(db: Session, registry: ComponentRegistry)`. Services
are not DI singletons; each request or job builds one.

### 7.1 Method groups

| Concern | Methods | Transaction |
|---|---|---|
| CRUD | `create`, `get_all`, `get_library`, `get`, `update_library_prompt`, `delete` | commit (or rollback on error) |
| Internal rows | `get_or_create`, `_find_by_hash`, `_get_or_create_content_row` | commit / SAVEPOINT + flush |
| Seeding | `_default_prompt_specs`, `_ensure_default_prompts`, `_demote_non_canonical_defaults`, `_default_row_for_component` | SAVEPOINT per spec; commit or flush |
| Copy-on-write | `_promote_or_reject`, `fork_prompt`, `_resolve_fork_target`, `_fork_class_name`, `_fork_parameters`, `_materialize_prompt_by_id`, `_materialize_prompt_by_component` | commit (fork/promote) or flush (draft) |
| Slots | `discover_prompt_slots`, `split_prompts`, `apply_prompt_map`, `sync_session_bindings`, `preview_session_bindings` | flush; the caller owns the transaction |
| Read materialization | `inject_prompt_slots`, `materialize_session_parameters`, `materialize_history_parameters`, `list_bindings`, `snapshot_bindings` | read-only |
| Validation | `validate_prompt_template`, `validate_template`, `validate_prompt_params_shape`, `validate_component_ref`, `validate_prompt_exists`, `require_prompt_id` | read-only |
| Resolution | `resolve_prompt_id_to_component`, `_resolve_prompt_row`, `prompt_id_for_slot` | read-only |
| Relationships | `sessions_using`, `_sessions_for`, `_references_prompt_id`, `_prompt_is_bound` | read-only |

### 7.2 Invariants

- One row per `(class_name, normalized parameters)`.
- At most one canonical `is_default` row per class.
- A default is never mutated by `create`, `update_library_prompt`, `fork_prompt`
  or the materializers; they fork or draft instead.
- A binding always points at a class valid for its slot.
- Deleting a prompt never leaves a dangling binding or pipeline reference.
- `sync_session_bindings` **flushes**; `delete` **commits**. Callers that own a
  larger unit of work call the former, never both expectations.

### 7.3 Error types and what callers do with them

| Exception | Base | Meaning | API mapping |
|---|---|---|---|
| `RAGPromptValidationError` | `RAGPromptError` → `RAGWorkflowError` | malformed request, wrong scope, invalid template | 400 (409 on DELETE) |
| `PromptConflictError` | `RAGPromptValidationError` | content already owned by another row | 409 |
| `PromptInUseError` | `ValueError` | sessions still bind the prompt | 409 with session list |
| `RAGDatabaseError` | `RAGPipelineError` | SQL failure | 500 |
| `LookupError` | builtin | prompt id missing | 404 |

Catch order matters: `PromptConflictError` must be caught before
`RAGPromptValidationError`, or the 409 becomes a 400.

---

## 8. LLMs: factory, service, lazy proxy

### 8.1 Factory versus service

- `models/RAG/llm_factory.py` (pure): resolve the component name in the
  registry, run `SCHEMA(**params)`, instantiate, return `LLMFactoryResult`.
  Raises `RAGComponentNotFoundError` on an unknown name.
- `services/RAG/llm_service.py`: persistence. `LLMService(db, registry,
  db_model=None, result_class=None)` defaults to `rag_generation_model` and
  `LLMServiceResult(db_record_id, model)`. `RetrievalLLMService` is the same code
  with `db_model=RAGRetrievalModel` and its own result class
  (`services/RAG/retrieval_llm_service.py`), so the agentic evaluators get a
  record in their own table.

Both tables hold `class_name`, `parameters`, `parameters_hash` with a unique
constraint on the hash; the LLM hash embeds the class name as
`{"__class__": component_name, **normalized_params}` because two components with
identical parameters must not share a row.

### 8.2 `get_or_create` versus `get_or_create_lazy`

`get_or_create()` builds the model immediately and is kept for callers that need
an instance.

`get_or_create_lazy()` performs the same normalization, hashing, lookup/creation,
`issubclass(..., TextToTextGenerationTaskModel)` check and `SCHEMA(**params)`
validation, then returns a `LazyLLM` instead of an instance. Three orderings are
deliberate:

- the schema is validated **before** the record is committed on the create path,
  so rejected parameters leave no row;
- a stored record is re-validated too, because it may predate a schema change;
- the record is committed before any construction happens; if the later load
  fails, "the valid record is intentionally left persisted for reuse"
  (`llm_service.py:377-378`).

### 8.3 `LazyLLM` semantics

`models/lazy_llm.py`:

- subclasses `TextToTextGenerationTaskModel` but skips the abstract
  `__init__`; it owns `_factory`, `_label`, `_supports_function_calling`,
  `_release`, `_model`;
- `generate()` and `generate_function_call()` call `_ensure_model()`, which runs
  the factory on first use and on every use after a `close()`;
- `supports_function_calling()` returns the flag **captured at proxy creation**
  from the class, so route selection never loads the backend;
- any other public attribute is delegated through `__getattr__` and therefore
  loads the backend; private names raise `AttributeError` so proxy internals
  cannot recurse;
- `is_loaded` reports whether a backend is currently held;
- `close()` clears `_model` first, hands the object to `_release` (the model
  cache) or calls its `close()`, suppresses cleanup exceptions as warnings, then
  `gc.collect()` and `torch.cuda.empty_cache()` when CUDA is available. It is
  safe to call repeatedly and never masks the stage error.

`repr()` is `<LazyLLM label='<Class>' loaded=True|False>`.

### 8.4 Model cache implications

`_build_lazy_factory()` (`llm_service.py:54-125`) decides what happens on load:

- outside a job scope (`cache.in_job_scope()` false) the model is simply built;
- for a class **without** `CACHEABLE`, any cached `llm` slot is cleared
  (`cache.clear("non_cacheable_model", slot="llm")`) and a private model is
  built, so a non-cacheable class never shares the slot;
- for a cacheable class the factory acquires slot `"llm"` with
  `cache_key(model_class, load_params)`, then applies
  `validated_generation_params(...)` to the (possibly reused) object through
  `set_generation_params(...)`, because a reused model skips `__init__` and would
  otherwise receive unvalidated generation parameters.

`split_params()` divides the parameters by the class's `GENERATION_PARAMS`
(`LLAMA_GENERATION_PARAMS` in `gguf_text_generation_base.py:196`: `max_tokens`,
`temperature`, `top_p`, `top_k`, `min_p`, `repeat_penalty`, `presence_penalty`,
`frequency_penalty`, `seed`; Phi-4-mini uses the same set). Practical consequences:

- consecutive chat turns reuse the **same loaded backend** as long as the load
  parameters (device, context window, checkpoint…) are unchanged;
- changing any generation parameter (`temperature`, `max_tokens`,
  `frequency_penalty`, ...) does **not** trigger a reload; the new values are
  applied to the shared object;
- changing `context_window` or `device` changes the key and unloads the previous
  entry (`params_changed`);
- if the slot is busy (an entry already in use), the cache builds a **private,
  uncached** object for that acquisition, so two concurrent jobs never share a
  live model.

For the job-side lifecycle (who closes the proxy, and when), see
[`16-jobs-and-model-lifecycle.md`](./16-jobs-and-model-lifecycle.md).

### 8.5 RAG LLM parameter overrides

`models/RAG/RAG_defaults.py`:

```python
DEFAULT_RAG_HELPER_LLM_TEMPERATURE = 0.1   # sampling temperature of helper LLMs
DEFAULT_FUNCTION_CALL_MAX_TRIALS = 3       # see 12-query-transformation.md
```

There are no RAG-wide context or token overrides any more. The helper LLMs
(the query transformation model and the agentic retrievers' judges) emit a
function call, and their sampling is set by `merge_rag_helper_llm_params()`
(`RAG_defaults.py:312`):

```python
return {**schema_defaults, **helper_params, **(caller_params or {})}
# helper_params = {"temperature": 0.1} only when the schema declares "temperature"
```

Rules, in order:

1. start from the selected model's resolved schema placeholders;
2. overlay `temperature = 0.1` when, and only when, the model's schema declares a
   `temperature` field, so a model without one is never handed it;
3. any value the caller sent wins over both.

The default recipe for the helper function-calling model is
`default_function_calling_llm()` (`RAG_defaults.py:291`): `Qwen3_8B` with the
parameters `_FUNCTION_CALLING_LLM_PARAMS` (`RAG_defaults.py:116-119`):
`temperature = 0.1` and `enable_thinking = False`. All other parameters of that
model (context window, token budget, device, ...) resolve to its own schema
placeholders.

The generation stage does not use a separate override set: its parameters are
the generation model's schema placeholders, with the caller's values on top,
filled by `_apply_generation_model_defaults()`
(`services/RAG/session_validation_service.py:374`), which only completes an
omitted `component` reference's params.

### 8.6 Function-calling capability and the GGUF backend

`TextToTextGenerationTaskModel` declares
`SUPPORTS_FUNCTION_CALLING: ClassVar[bool] = False` and a
`supports_function_calling()` classmethod; `generate_function_call()` raises
`NotImplementedError` unless a backend overrides it
(`models/text_to_text_generation_model.py:41-90`).

`GGUFTextGenerationModel` (in `models/hugging_face/gguf_text_generation_base.py`,
the local llama.cpp family) sets `SUPPORTS_FUNCTION_CALLING = True`
(`:1114`), `CACHEABLE = True` (`:1201`) and `GENERATION_PARAMS` (`:1202`). Its
`generate_function_call()` (`:1437`) passes `functions[0]` to llama.cpp's chat
completion as a forced `tool_choice`, so the output is constrained to that
function (llama.cpp derives the GBNF grammar from its JSON `parameters` schema);
it does not choose among specs (`:1473-1481`). The default RAG function-calling recipe is `Qwen3_8B` with
`temperature=0.1` and `enable_thinking=False`; its other parameters come from its
schema placeholders (`RAG_defaults.py:116-119`, `:291`).

---

## 9. Where prompts and LLMs are wired

### 9.1 `SetupService`

`services/RAG/setup_service.py`:

- `build_index()` builds documents → chunk set → chunking → retriever. Its
  constructor holds `PromptService` and `LLMService` instances (`:108-111`). No
  prompt is rendered and no generation weights are loaded here.
- `build_pipeline()` calls `build_index()`, then:

```python
llm_result = self._llm.get_or_create_lazy(
    config.generation_model.component, config.generation_model.params
)
prompt_result = models_factory.create_prompt(
    config.prompt.component, config.prompt.params
)
prompt_model = prompt_result.model
prompt_id = self._prompts.prompt_id_for_slot(config.session_id, GENERATION_SLOT_PATH)
if prompt_id is None:
    prompt_response = self._prompts.get_or_create(
        class_name=config.prompt.component,
        name=f"pipeline_{config.session_id}_{config.prompt.component}",
        parameters=config.prompt.params,
    )
    prompt_id = prompt_response.id
```

(`:314-338`, inside `_pipeline_from_index`; the transformer's reranker, when the
index built one, is attached just after, at `:347-348`). The comment states the reason for the branch: a session bound to a
prompt keeps that exact row as the pipeline's history, while `get_or_create`
would insert a duplicate draft for the same content; legacy sessions without a
binding keep the old behaviour. `_update_db_record()` then patches
`chunking_model_id`, `prompt_id` and `generation_model_id` and commits
(`:493-526`).

- The transformation stage is built by
  `RAGModelsFactory.create_query_transformation(...)` only when
  `config.query_transformation` is not `None`; its nested prompt is instantiated
  eagerly and its nested LLM becomes a `LazyLLM` through `fill_objects(...,
  lazy_model_classes=(TextToTextGenerationTaskModel,))`.

### 9.2 The two job entry points

`RAGJob` and `RAGIndexJob` both materialize prompts before touching the config:

```python
raw_params = PromptService(db, component_registry).materialize_session_parameters(
    generative_session.id, dict(generative_session.parameters)
)
clean_params = filter_pipeline_params(raw_params, _RAG_PARAM_KEYS)
```

(`job/RAG_job.py:286-293`, `job/RAG_index_job.py:163-169`). Injecting first means
a stored session keeps working with prompts that live in their own table, while
the whitelist still filters anything else out.

### 9.3 `RAGPipeline._build_prompt`

Covered in §2.5. The one remaining detail is the LLM call itself:
`_generate_answer()` sends `list(history) + [{"role": "user", "content":
prompt}]` and requires `output[0]` to be a `str`; otherwise
`RAGPipelineRuntimeError("LLM output is not a string, got ...")`. Output is not
streamed (`# NOTE: Output is not streamed, the user waits for the full
response.`, `RAG_pipeline.py:897`).

### 9.4 Agentic retrievers

`RetrievalEvaluator.evaluate()` (`retrievers/composite/retrieval_evaluator.py:114`)
renders the sufficiency prompt with the query, structured chunks, pool size,
top-k, retriever catalog, document payload, round number, max rounds and
remaining slots (`remaining=max(top_k - pool_size, 0)` at `:181`).
`FilterEvaluator.evaluate()` (`filter_evaluator.py:73`) renders the reranker
prompt with the query, structured chunks, top-k and document payload. Both then run the function-call route through
`LLMRouteRunner`, whose LLM is the `LazyLLM` created by
`RetrievalLLMService.get_or_create_lazy()` in
`RetrieverSetupService._resolve_retrieval_llm()` (`services/RAG/retriever_setup_service.py:427`).

Two sharing details from that method: identical configurations (same
`db_record_id`) inside one setup share a single lazy proxy, so sibling retrievers
nesting the same helper LLM load its backend once; sharing is safe because
`LazyLLM` reloads after `close()`.

---

## 10. Session and stored-value caveats

1. **Stored sessions keep their stored text.** The library propagates edits, but
   a session that stored its own template (legacy sessions before the prompt
   table existed, or any session that took the copy-on-write draft path) keeps
   it. The default agentic templates changed meaning twice (zero-based
   positions and additional-chunk semantics) and existing sessions were never
   migrated (`05-known-limitations.md`, sections "Query Transformation" and its
   neighbours). Clear the prompt template or reselect the default to adopt the
   new instructions.

2. **A missing reranker key means "off".** The multi-query schema declares
   `reranker` as a nullable component field with a Pydantic default precisely so
   configurations persisted before the parameter existed keep validating and run
   without reranking
   (`transformation/llm_query_transformation.py:273-303`). The placeholder is
   what new stages store; `null` disables.

3. **A missing `max_subqueries` means "uncapped".** `LLMQueryDecomposer` reads
   `kwargs.pop(MAX_SUBQUERIES_KEY, None)` (`transformation/decomposition.py:169`)
   and declares `STORED_ABSENT_VALUES = {MAX_SUBQUERIES_KEY: None}`
   (`transformation/decomposition.py:136`): a stored config that omits
   the key runs unrestricted, which is *different* from a new session, whose
   schema default is 3.

4. **Language is a binding, not a row field.** A default row stores every
   template; `rag_session_prompt.language` selects one. New sessions pick it from
   `Accept-Language` (`_resolve_prompt_language()` parses the first tag, lowercases
   it, falls back to `"en"` for anything outside `en/es/pt`). A library or custom
   prompt is single-language by construction, so switching language on it means
   editing the text.

5. **Legacy rows are readable, not rewritten.** `resolve_prompt_id_to_component`
   and `_resolve_prompt_row` fall back to `metadata["templates"]` when a stored
   default body carries only `{"language": "en"}`, so an old session keeps
   answering; `_ensure_default_prompts` demotes non-canonical defaults to drafts
   instead of deleting them.

6. **Prompt-only edits do not invalidate the index.** Because prompts live
   outside `session.parameters`, `apply_update()` can change a prompt without
   touching the retriever or the chunk set, and the change still appears in
   parameter history through the `prompt_bindings` snapshot
   (`services/workflows/RAG_workflow_session_service.py:475-509`).

---

## 11. Parameter tables

### 11.1 Registered prompt components

"Schema fields" are the user-editable parameters; "Templates" are the languages
shipped in `metadata["templates"]`.

| Registered name | Stage | Technique / variant | Schema fields | Templates | Required | Optional | `CUSTOM_CLASS` |
|---|---|---|---|---|---|---|---|
| `DefaultRAGGenerationPrompt` | generation | n/a | `language` (en/es/pt, `en`), `template` | en/es/pt | `{input}`, `{chunks}` | `{queries}` | `CustomRAGGenerationPrompt` |
| `DefaultQARAGGenerationPrompt` | generation | QA variant | `language`, `template` | en/es/pt | `{input}`, `{chunks}` | `{queries}` | `CustomRAGGenerationPrompt` |
| `CustomRAGGenerationPrompt` | generation | custom | `template` | n/a | `{input}`, `{chunks}` | `{queries}` | n/a |
| `DefaultQueryRewritingPrompt` | transformation | rewriting / default | `language`, `template` | en/es/pt | `{input}`, `{history}` | n/a | `CustomQueryRewritingPrompt` |
| `CustomQueryRewritingPrompt` | transformation | rewriting / custom | `template` | n/a | `{input}`, `{history}` | n/a | n/a |
| `DefaultQueryExpansionPrompt` | transformation | expansion / default | `language`, `template` | en/es/pt | `{input}`, `{history}`, `{n}` | n/a | `CustomQueryExpansionPrompt` |
| `CustomQueryExpansionPrompt` | transformation | expansion / custom | `template` | n/a | `{input}`, `{history}`, `{n}` | n/a | n/a |
| `DefaultQueryDecompositionPrompt` | transformation | decomposition / default | `language`, `template` | en/es/pt | `{input}`, `{history}` | `{n_max}` | `CustomQueryDecompositionPrompt` |
| `CustomQueryDecompositionPrompt` | transformation | decomposition / custom | `template` | n/a | `{input}`, `{history}` | `{n_max}` | n/a |
| `DefaultAgenticRetrieverPrompt` | evaluation | retriever | `language`, `template` | en/es/pt | `{input}`, `{chunks}` | `{pool_size}`, `{topk}`, `{round}`, `{max_rounds}`, `{remaining}`, `{retriever.description}`, `{documents.names}`, `{documents.description}` | `CustomAgenticRetrieverPrompt` |
| `CustomAgenticRetrieverPrompt` | evaluation | retriever | `template` | n/a | `{input}`, `{chunks}` | same eight | n/a |
| `DefaultAgenticRerankerPrompt` | evaluation | reranker | `language`, `template` | en/es/pt | `{input}`, `{chunks}` | `{topk}`, `{documents.names}`, `{documents.description}` | `CustomAgenticRerankerPrompt` |
| `CustomAgenticRerankerPrompt` | evaluation | reranker | `template` | n/a | `{input}`, `{chunks}` | `{topk}`, `{documents.names}`, `{documents.description}` | n/a |

Notes:

- `CustomAgenticRetrieverPrompt` lists the same eight optional tokens but its
  `placeholder_descriptions` map documents only five of them (no `{round}`,
  `{max_rounds}`, `{remaining}`), so the editor shows no help for those three.
  It declares its own multilingual `DISPLAY_NAME` (it does not inherit
  `BasePrompt`'s "Base RAG Prompt").
- `DefaultQARAGGenerationPrompt` declares no own placeholder lists; the metadata
  references `RAGGenerationPrompt.required_placeholders` explicitly.
- `PromptResponse.prompt_type` and `prompt_subtype` come from `metadata["type"]`
  and `metadata["technique"]`, which is why every family declares them.

### 11.2 Non-registered types

| Class | Purpose |
|---|---|
| `BasePrompt` | `TYPE = "Prompt"`, `PromptSchema`, `validate_template`, `render_placeholders`, `render_optional` |
| `RAGGenerationPrompt` | generation contract, `render_queries` |
| `AgenticRetrieverPrompt` | sufficiency contract and the whole `format(...)` implementation |
| `AgenticRerankerPrompt` | filter contract and `format(...)` |
| `QueryTransformationPrompt` | `_render`, `_validate`, shared metadata |
| `QueryRewritingPrompt` / `QueryExpansionPrompt` / `QueryDecompositionPrompt` | family anchors and their exact placeholder sets |

### 11.3 LLM records

| Table | Service | Hash payload | Used for |
|---|---|---|---|
| `rag_generation_model` | `LLMService` | `{"__class__": name, **normalize(params)}` | answer generation |
| `rag_retrieval_model` | `RetrievalLLMService` | same | agentic retriever judges |

`rag_pipeline` stores the generation record id; the retrieval record id lives on
the retriever bridge rows, not on the pipeline.

---

## 12. Design decisions and maintenance notes

### 12.1 Design decisions

| Decision | Why (source) |
|---|---|
| One registry type, unregistered anchors | every prompt is a `"Prompt"`; families are `component_field(parent=...)` filters and `issubclass` guards (`base_prompt.py:37`; module docstrings of the three bases) |
| `.replace`/regex instead of `str.format` | "the strict JSON output contract embedded in the templates contains braces that `str.format` would try to interpret" (`agentic_retriever_prompt.py:33-35`, `transformation_prompt.py:20-22`) |
| Optional placeholders drop whole lines | "so … a pool-size sentence disappears entirely instead of leaving a dangling fragment" (`agentic_retriever_prompt.py:36-40`, `transformation_prompt.py:24-28`) |
| Optionals before requireds, requireds single-pass | user/chunk text containing a token survives verbatim (`base_prompt.py:75-101`, `chunk_prompt_rendering.py:131-139`) |
| Validation is substring presence only | strictness belongs to the parsers at run time, not to save time (`base_prompt.py:62-71`) |
| Generation chunks are untruncated, evaluation chunks capped at 400 | a verdict must fit the pool plus the prompt in one context window (`chunk_prompt_rendering.py:27-28`, `RAG_defaults.py:294-304`) |
| QA is a separate default, not a flag | extractive posture and refusal are template semantics (`default_QA_RAG_generation_prompt.py:104-124`) |
| Citations are checked, not rewritten | markers are extracted and validated against the chunk numbers (`citations.py`); invalid ones only log a warning; provenance is data in `RAGGenerationOutput.chunks` |
| Content-addressed prompt rows | dedupe across sessions, cheap lookup, stable hash for history (`prompt_service.py:365-388`, `utils.py:44-61`) |
| Hash covers `class_name` | two families may share text without colliding (`utils.py:47-51`) |
| Drafts are invisible | they are session-private content-addressed rows (`prompt_service.py:546-549`) |
| Defaults are code-owned and seeded lazily | the library must show built-ins even with user rows present (`prompt_service.py:439-458`) |
| All stage LLMs are `LazyLLM` | "peak memory is the largest top-level model, not the sum of all three" (`02-backend-architecture.md`; `lazy_llm.py:1-8`) |
| Lazy path still validates the schema | an invalid config must fail at assembly, not on first use (`llm_service.py:373-386`) |
| The helper temperature sits between placeholders and caller values | the frontend writes placeholders on model change, so a helper LLM's schema defaults are overridden only for `temperature` and only when the model declares it (`RAG_defaults.py:312`) |
| Agentic LLMs require function calling | no text fallback for verdicts (`llm_route_runner.py:114-119`) |

### 12.2 Sharp edges

- **`KeyError` from a generation default.** `DefaultRAGGenerationPrompt` and
  `DefaultQARAGGenerationPrompt` pop `language` and `template` unconditionally.
  A caller that reaches the factory without the injected template gets a
  `KeyError`, not a prompt error. The API prevents it by injecting from metadata;
  direct `PromptFactory` use does not.
- **`language` is ignored by the generation defaults.** It is stored on the
  instance and never read by `format`; the template must arrive resolved. The
  agentic and transformation defaults use it only at construction.
- **The QA fork loses its identity.** `CUSTOM_CLASS` points at the generic
  custom class, so a forked QA prompt is a `CustomRAGGenerationPrompt` row whose
  text happens to be extractive.
- **`{topk}` vs `top_k`.** The token has no underscore; `{retriever.description}`
  is singular and holds the whole catalog JSON.
- **`remaining` is derived twice** (in `AgenticRetrieverPrompt.format` and in
  `RetrievalEvaluator.evaluate`).
- **Chunk numbering vs positions.** Evaluation chunks are numbered `[1]`, `[2]`,
  … while document positions are zero-based; the reranker selects 1-based
  candidate numbers, the retriever asks for zero-based positions.
- **`None` vs `""`.** A `None` optional drops its line; an empty string keeps
  the line and empties the token.
- **`PromptService.get_or_create` validates nothing.** It returns whatever row
  owns the hash, including a default or library row, and re-raises a raw
  `IntegrityError` if the re-query after a conflict finds nothing.
- **Lazy proxies hide the model name in one error.** The LLM-judged composite
  base builds `"...; {type(self.llm_model).__name__} does not support function
  calling."` (`llm_judged_composite.py:115-119`); because the retriever holds a
  `LazyLLM`, that placeholder reads `LazyLLM` rather than the offending
  component. Check the stored `rag_retrieval_model` row to find the real class.
- **A read can seed and commit.** `GET /api/v1/prompt/` and `/library` call
  `_ensure_default_prompts()`, which commits when it inserted anything.
- **`get_all` and `get_library` are the same implementation** with different
  docstrings, and only `/library` converts `RAGDatabaseError` into a typed 500.
- **`PromptResponse.parameters` is the live dict**, not a copy, while history
  snapshots are deep-copied.

### 12.3 Where to change what

| Change | Touch |
|---|---|
| Add a prompt family or stage slot | new base class + registered concretes; `initial_components.py`; the slot's `component_field(parent=...)`; `PromptService._PROMPT_BASE_CLASSES` if it shapes slot typing |
| Change a default template's text | the `TEMPLATES` dict of that `Default*` class; existing sessions keep their stored text, so bump nothing; document it |
| Change the extractive QA posture | `default_QA_RAG_generation_prompt.py` templates |
| Change chunk truncation for evaluation | `CHUNK_TEXT_LIMIT` in `chunk_prompt_rendering.py` |
| Change generation chunk rendering | `RAGPipeline._build_chunk_references` and `_chunk_label` |
| Add a placeholder | class `required_placeholders`/`optional_placeholders`, `metadata["placeholder_descriptions"]`, the `format` mapping, and the rendering helper if it is structured |
| Change helper-LLM sampling | `DEFAULT_RAG_HELPER_LLM_TEMPERATURE` and `merge_rag_helper_llm_params()` in `RAG_defaults.py`; the default recipe's own params in `_FUNCTION_CALLING_LLM_PARAMS` |
| Change generation context/answer budget | the generation model's own schema placeholders (its `SCHEMA`); no RAG-wide override remains |
| Change the default prompt or its language policy | `DEFAULT_PROMPT`, `_PROMPT_LANGUAGES`, `_resolve_prompt_language()` |
| Change prompt scopes or deletion rules | `PromptService.delete`, `_detach_bindings_for_delete`, the endpoints in `api/api_v1/endpoints/prompts.py` |
| Change how prompts are stored per session | `rag_session_prompt` model plus `sync_session_bindings` / `inject_prompt_slots` |
| Change LLM record identity | `build_parameters_hash` payload in `LLMService._lookup_record` |
| Change lazy-loading or cache behaviour | `_build_lazy_factory`, `LazyLLM`, `dependencies/model_cache.py` |

### 12.4 See also

- [`01-overview.md`](./01-overview.md): pipeline stages and the component
  catalog, including where prompts sit in a session configuration.
- [`02-backend-architecture.md`](./02-backend-architecture.md): the service
  layer, `SetupService`, `PromptService`, `LLMService` and the lazy-LLM release
  protocol.
- [`05-known-limitations.md`](./05-known-limitations.md): stored-template
  migration caveats, transformation LLM defaults, reranker limits.
- [`09-session-lifecycle-and-indexing.md`](./09-session-lifecycle-and-indexing.md):
  session creation, prompt-free parameters, binding sync and history.
- [`10-retrievers.md`](./10-retrievers.md): the agentic retrievers that consume
  the evaluation prompts and their function specs.
- [`12-query-transformation.md`](./12-query-transformation.md): the stage that
  consumes transformation prompts, its parsers and its retry loop.
- [`15-rest-api-reference.md`](./15-rest-api-reference.md): request/response
  detail for the prompt and session endpoints.
- [`16-jobs-and-model-lifecycle.md`](./16-jobs-and-model-lifecycle.md): job
  execution, model cache and per-stage release.
- [`03-frontend-architecture.md`](./03-frontend-architecture.md) and
  [`19-frontend-documents-and-trace.md`](./19-frontend-documents-and-trace.md):
  the prompt editor, the library page and the session configuration UI.
- [`17-database-schema.md`](./17-database-schema.md): the prompt and LLM
  tables, their uniqueness rules and cascades.
- [`18-testing-and-debugging.md`](./18-testing-and-debugging.md): how the prompt
  and LLM paths are tested.
