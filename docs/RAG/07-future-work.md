# Future Work

This document outlines planned improvements and known gaps in the current RAG
implementation. These are not limitations per se, but rather opportunities for
expansion.

## Retrieval Paradigms

The current pipeline follows a sequential flow: chunk → retrieve → generate,
with the optional pre-retrieval query transformation stage described in
[`01-overview.md`](./01-overview.md). It does not support more complex
retrieval strategies such as:

- **Iterative retrieval**: alternating between retrieval and generation steps, using intermediate LLM outputs to refine subsequent queries. The agentic retrievers already loop over retrieval and LLM judgement inside the retrieve step; what is missing is feeding a draft answer back into retrieval.
- **Generate-then-retrieve**: generating a preliminary answer and using it to retrieve supporting evidence.
- **Corrective RAG**: evaluating retrieved chunks for relevance and triggering re-retrieval when no chunk is relevant.
- **HyDE (Hypothetical Document Embeddings)**: generating a hypothetical ideal document from the query and retrieving by its embedding rather than the raw query.

## Query Transformation Enhancements

The optional transformation stage (rewriting, expansion, decomposition) is implemented. Remaining enhancements:

- **Fusion beyond round-robin**: multi-query retrieval interleaves the per-query ranked lists and de-duplicates; Reciprocal Rank Fusion or score-based fusion would rank the merged results better.
- **Adaptive technique selection**: the transformer is fixed per session; a future stage could choose the technique (or its parameters) per query.
- **Pretrained (non-LLM) transformers**: `BaseQueryTransformation` already admits any implementation; only the LLM + prompt family ships today.

## PDF Parsing

The document-loader system is implemented and documented in
[`06-document-processing.md`](./06-document-processing.md). Remaining parsing
work:

- **OCR inside the loader.** Text extraction from images already ships as the
  document converters `OCRConverter` and `SuryaOCRConverter`, applied after
  parsing, so a scanned PDF needs a loader with `extract_images=True` plus an
  OCR step. Detecting a scanned page and substituting its OCR text as the page
  text would remove that two-step setup.
- **Structured table extraction**: the PDF loaders support table detection
  (`extract_tables`) and layout modes, but tables are still returned as text;
  structured table objects are future work.
- LLM-based preprocessing for structured extraction (tables, headers, figures).
- Loader recommendation based on document characteristics.

## Documents library

The `Documents` library is a simple table of documents without user-editable
metadata or versions. Future work could include:

- Metadata-based filtering: allowing users to filter documents by metadata fields (e.g., author, date, tags).
- Document versioning: supporting multiple versions of the same document and allowing retrieval from a specific version.
- Document similarity search: enabling users to find documents similar to a given document based on content or metadata.
- Import/export functionality: allowing users to import/export documents and their metadata in various formats (e.g., JSON, CSV, XML), including support for BibTeX and Mendeley references.
- **Live folder membership**: a session can select a whole Data folder, but the
  selection is a snapshot of the documents it held at that moment. A persistent
  session-to-folder link (with synchronization when documents are added or
  removed from the folder) would need its own model and endpoints.

## Tree-Based Retrieval

Only flat (sparse + dense), composite (sequential / parallel / MMR /
cross-encoder) and agentic (single / ensemble / reranker) retrievers are implemented. Cross-encoder re-rankers
(`SentenceTransformerCrossEncoderRetriever` with 17 SBERT models) act as
second-stage re-rankers over a child ranker. There is no tree-based indexing
or hierarchical retrieval.

## Document Subset Filtering at Message Level

When chatting, the user might want a given response to use only a specific subset of their uploaded documents (e.g., "use only the documents I referenced in my previous message"). Currently the retriever always searches across all documents assigned to the session. A document-level filter per message would enable more fine-grained control.

## Static (FastText) Embeddings

`FastTextEmbedding` is not part of the current code, and no converter replaces it: every registered one loads a pretrained
transformer checkpoint (Sentence Transformers, plain Hugging Face transformers, Instructor, or a GGUF model run through llama.cpp). None is a static word-vector model. Supporting static word vectors would need a new
`TextEmbeddingConverter` subclass for a `facebook/fasttext-*-vectors` checkpoint,
added to `TEXT_EMBEDDING_CONVERTERS` in
`converters/hugging_face/text_embedding/__init__.py`.

## Multi-Modal Document Support

Currently only text-based documents are supported (txt, pdf, docx, pptx, xlsx, md, rst, tex, csv, html, eml, msg). A major challenge is extending the pipeline to handle other modalities:

- **Graph documents**: knowledge graphs, property graphs, RDF data.
- **Datasets**: structured tabular data as found in the rest of DashAI (e.g., CSV datasets used for ML training).
- **Images**: both extracting text from images (OCR) and, more ambitiously, retrieving chunks based on visual similarity.
- **Audio / video**: transcription and retrieval from spoken content.
