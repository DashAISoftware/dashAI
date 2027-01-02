export type JobKind =
  | "train"
  | "predict"
  | "report"
  | "explain"
  | "explore"
  | "convert"
  | "dataset"
  | "document"
  | "download"
  | "hubDownload"
  | "generate"
  | "rag"
  | "indexing"
  | "preprocessing"
  | "plugins"
  | "update";

export interface JobNameSource {
  job_name?: string | null;
  task_type?: string | null;
}

export interface JobLabelParts {
  kind: JobKind | null;
  subject: string | null;
  component: string | null;
  run: string | null;
  dataset: string | null;
  fallback: string | null;
}

const TYPE_KINDS: Record<string, JobKind> = {
  ModelJob: "train",
  PredictJob: "predict",
  ReportJob: "report",
  ExplainerJob: "explain",
  ExplorerJob: "explore",
  ConverterJob: "convert",
  DatasetJob: "dataset",
  DocumentJob: "document",
  ComponentDownloadJob: "download",
  DatafileJob: "hubDownload",
  GenerativeJob: "generate",
  RAGJob: "rag",
  RAGIndexJob: "indexing",
  PreprocessingJob: "preprocessing",
  SyncComponentsJob: "plugins",
  UpdateDownloadJob: "update",
};

const PREFIX_KINDS: [RegExp, JobKind][] = [
  [/^Train: /, "train"],
  [/^Model Training\b/, "train"],
  [/^Predict: /, "predict"],
  [/^Prediction\b/, "predict"],
  [/^Report\b/, "report"],
  [/^Explain: /, "explain"],
  [/^(Global|Local) Explanation\b/, "explain"],
  [/^Explore: /, "explore"],
  [/^Exploration\b/, "explore"],
  [/^Converter Job\b/, "convert"],
  [/^Dataset\b/, "dataset"],
  [/^Document\b/, "document"],
  [/^Download update: /, "update"],
  [/^Hub download: /, "hubDownload"],
  [/^Download: /, "download"],
  [/^Generate\b/, "generate"],
  [/^Generative Process\b/, "generate"],
  [/^RAG\b/, "rag"],
  [/^Indexing\b/, "indexing"],
  [/^Preprocessing\b/, "preprocessing"],
  [/^Adding\/removing plugins$/, "plugins"],
];

const IDENTIFIER = /^[A-Za-z][A-Za-z0-9_]*$/;

const stripIds = (text: string) =>
  text
    .replace(/\s*\([^)]*\d[^)]*\)/g, "")
    .replace(/\s*#\d+/g, "")
    .replace(/\bsession \d+\b/gi, "")
    .replace(/[\s:]+$/, "")
    .trim();

const afterColon = (name: string) => {
  const index = name.indexOf(": ");
  return index >= 0 ? name.slice(index + 2).trim() || null : null;
};

const classSegment = (taskType?: string | null) =>
  taskType ? (taskType.split(".").pop() ?? null) : null;

export function isComponentName(value?: string | null): value is string {
  return Boolean(value && IDENTIFIER.test(value));
}

export function parseJobName(job: JobNameSource): JobLabelParts {
  const name = (job.job_name ?? "").trim();
  const typeKind = TYPE_KINDS[classSegment(job.task_type) ?? ""];
  const prefixKind = PREFIX_KINDS.find(([pattern]) => pattern.test(name))?.[1];
  const kind = typeKind ?? prefixKind ?? null;
  const parts: JobLabelParts = {
    kind,
    subject: null,
    component: null,
    run: null,
    dataset: null,
    fallback: null,
  };

  if (!kind) {
    parts.fallback = name ? stripIds(name) || null : null;
    return parts;
  }

  const rest = afterColon(name);

  switch (kind) {
    case "predict": {
      const match = /^Predict: (.+) on (.+)$/.exec(name);
      if (match) {
        parts.run = match[1];
        parts.dataset = match[2];
      }
      return parts;
    }
    case "convert": {
      if (/^Converter Job\b/.test(name)) return parts;
      const [converter, ...target] = name.split(": ");
      parts.component = converter?.trim() || null;
      parts.subject = target.join(": ").trim() || null;
      return parts;
    }
    case "report":
    case "explain":
    case "explore":
    case "download":
      if (rest) {
        if (isComponentName(rest)) parts.component = rest;
        else parts.subject = rest;
      }
      return parts;
    case "generate": {
      const model = /^Generate with (.+)$/.exec(name);
      if (model) parts.component = model[1].trim();
      else if (rest) parts.subject = rest;
      return parts;
    }
    case "hubDownload":
      parts.subject = rest && !/^\d+$/.test(rest) ? rest : null;
      return parts;
    case "preprocessing":
    case "plugins":
      return parts;
    default:
      parts.subject = rest ? stripIds(rest) || null : null;
      return parts;
  }
}
