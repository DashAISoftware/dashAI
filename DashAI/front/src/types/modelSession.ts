import type { IDataset } from "./dataset";
import type { IRun } from "./run";

export interface IRawColumnRef {
  kind: "raw";
  name: string;
}

export interface IGroupColumnRef {
  kind: "group";
  step: number;
  // One type's columns of the step's output (mutually exclusive with name).
  slot?: string | null;
  // One column of the step's output whose name is known before fit.
  name?: string | null;
}

export type IColumnRef = IRawColumnRef | IGroupColumnRef;

// Role name to the role's column refs, as the task declares its roles.
export type IColumnRoles = Record<string, IColumnRef[]>;

// What a session stores per role: the refs chosen and the column names they
// resolve to once the preprocessing is fitted.
export interface IRoleColumns {
  refs: IColumnRef[];
  columns: string[];
}

export interface IConverterStep {
  converter: string;
  params: Record<string, unknown>;
  scope: IColumnRef[];
}

// Estimated dataset structure along a session's converter chain, as returned
// by the backend's infer_structure (DashAI/back/preprocessing/structure.py).
export interface IColumnItem {
  kind: "column";
  name: string;
  type: string | null;
  dtype: string | null;
  // null for an original dataset column; otherwise the step that created it.
  origin: number | null;
}

export interface IBlockItem {
  kind: "block";
  step: number;
  slot: string | null;
  label: string;
  type: string | null;
  dtype: string | null;
  // null when the column count is only known after fit.
  count: number | null;
}

export type IStateItem = IColumnItem | IBlockItem;

export interface IStructureMessage {
  code: string;
  params: Record<string, unknown>;
}

export interface IStepStructure {
  status: "ok" | "error" | "blocked";
  state: IStateItem[];
  added: IStateItem[];
  error: IStructureMessage | null;
  warnings: IStructureMessage[];
}

export interface IStructureResult {
  initial: IStateItem[];
  steps: IStepStructure[];
  final: IStateItem[];
  valid: boolean;
}

export type IPreprocessingStatus = "ready" | "pending" | "failed" | "cancelled";

// What a session chose among the options its evaluation strategy declares,
// such as the scaling of a full-dataset session; {} for a strategy with none.
export type IStrategyParams = Record<string, unknown>;

export interface IModelSession {
  id: string;
  dataset: IDataset;
  task_name: string;
  splits: string;
  step: string;
  created: Date;
  last_modified: Date;
  runs: IRun[];
  preprocessing?: IConverterStep[];
  column_roles: Record<string, IRoleColumns>;
  preprocessing_status?: IPreprocessingStatus;
  preprocessing_error?: string | null;
  preprocessing_job_id?: string | null;
  // Null only for a session created before strategies had options.
  strategy_params?: IStrategyParams | null;
}

export interface IExportPreviewRun {
  id: number;
  name: string;
  status: string;
  goal_metric: string;
  goal_metric_value: number | null;
  in_progress: boolean;
  with_model: boolean;
  missing_model_file: boolean;
}

export interface IExportPreview {
  session_name: string;
  dataset_name: string;
  runs: IExportPreviewRun[];
  size_bytes: { with_models: number; recipe_only: number };
}

export interface ISessionImportResult {
  session_id: number;
  dataset_id: number;
  session_name: string;
  dataset_name: string;
  renamed: { session: boolean; dataset: boolean };
  warnings: string[];
  recipe_runs: string[];
  needs_download_trained: IMissingDownload[];
  needs_download_untrained: IMissingDownload[];
}

export interface IMissingDownload {
  name: string;
  display_name: string;
}
