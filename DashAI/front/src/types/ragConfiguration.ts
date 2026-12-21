/** A single parameter of a RAG component, already paired with its label. */
export interface IRAGConfigParam {
  name: string;
  label: string;
  description: string | null;
  value: unknown;
  is_component: boolean;
}

/** One section of a session's configuration, resolved for display. */
export interface IRAGConfigSection {
  section_name: string;
  component: string;
  /** Friendly name; falls back to the class name only for unknown components. */
  display_name: string | null;
  description: string | null;
  registered: boolean;
  params: IRAGConfigParam[];
  /** Chunking / retrieval only: the preset this configuration corresponds to. */
  preset_key?: string | null;
  preset_display_name?: string | null;
  /** Chunking only: a human summary of the chunk size. */
  summary?: string;
  /** Retrieval only: how many chunks the configuration actually returns. */
  top_k?: number;
  /** Generation model only: availability, resolved server-side. */
  requires_download?: boolean;
  downloaded?: boolean;
  credentials_satisfied?: boolean;
  required_credentials?: string[];
}

/** How much of the model's context window the configuration already spends. */
export interface IRAGContextBudget {
  context_window: number;
  max_tokens: number;
  used_by_chunks: number;
  used_by_prompt: number;
  available: number;
  is_valid: boolean;
}

/** The full resolved configuration of a RAG session. */
export interface IRAGConfiguration {
  chunking_model: IRAGConfigSection;
  retriever_model: IRAGConfigSection;
  prompt: IRAGConfigSection;
  generation_model: IRAGConfigSection;
  context_budget: IRAGContextBudget;
}

/** Indexing state of one document within a session. */
export interface IRAGDocumentIndexState {
  document_id: number;
  name: string | null;
  file_name: string | null;
  chunks: number;
  indexed: boolean;
}

/** Queue state of the indexing job a session most recently started. */
export interface IRAGIndexJobState {
  status: string;
  /** Percentage 0-100, or null while the total work is unknown. */
  progress: number | null;
  progress_message: string | null;
  error: string | null;
}

/** Whether a session's documents are indexed for its current configuration. */
export interface IRAGIndexStatus {
  /** `no_documents` until the session has something to index. */
  status: "no_documents" | "not_indexed" | "stale" | "indexing" | "indexed";
  chunk_set_id: number | null;
  total_chunks: number;
  retriever_ready: boolean;
  documents: IRAGDocumentIndexState[];
  /** Localized, ready to render as-is. */
  message: string;
  needs_reindex: boolean;
  /** Null once the job is dismissed from the queue, or if none ever ran. */
  job_id: string | null;
  /** Kept after the job ends so a failure survives a page reload. */
  job: IRAGIndexJobState | null;
}

/** A ready-to-apply component configuration offered as a named preset. */
export interface IRAGPreset {
  key: string;
  display_name: string;
  description: string;
  /** What the preset does, shown in its info dialog. */
  what_it_does: string;
  /** The cases the preset is recommended for, shown in its info dialog. */
  recommended_for: string;
  component: string;
  params: Record<string, unknown>;
}
