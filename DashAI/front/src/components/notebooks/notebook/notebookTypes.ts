import type { ComponentType } from "react";
import type { TFunction } from "i18next";
import RunStatusDotView from "../../shared/RunStatusDot";
import ArtifactViewerView from "../../shared/ArtifactViewer";
import ExplorerInfoModalView from "../explorer/ExplorerInfoModal";
import { useExplorerResults as useExplorerResultsJs } from "../explorer/useExplorerResults";
import { getExplorerStatus as explorerStatusJs } from "../../../utils/explorerStatus";
import { getConverterStatus as converterStatusJs } from "../../../utils/converterStatus";
import { useExplorersAndConverters as useStepsContextJs } from "../context/ExplorersAndConvertersContext";

export const STEP_FINISHED = 3;
export const STEP_FAILED = 4;
export const STEP_CANCELLED = 5;

export interface ScopeColumn {
  columnName: string;
  [key: string]: unknown;
}

export interface NotebookStep {
  id: number;
  type: "explorer" | "converter";
  status: number;
  created: string;
  exploration_type?: string;
  converter?: string;
  name?: string;
  parameters?: {
    target?: { columnName?: string } | null;
    scope?: { columns?: ScopeColumn[]; rows?: (number | string)[] };
    params?: Record<string, unknown>;
  };
  [key: string]: unknown;
}

export interface NotebookRecord {
  id: number;
  name: string;
  dataset_id?: number | null;
  document_id?: number | null;
  data_kind?: string;
  file_path?: string;
  description?: string;
  created?: string;
  last_modified?: string;
}

export interface ColumnTypeInfo {
  type?: string;
  dtype?: string;
  encoder?: string;
}

export interface StepsContext {
  explorersAndConverters: NotebookStep[];
  setExplorersAndConverters: (
    updater: NotebookStep[] | ((previous: NotebookStep[]) => NotebookStep[]),
  ) => void;
  convertersLoaded: boolean;
  setConvertersLoaded: (loaded: boolean) => void;
  columnTypes: Record<string, ColumnTypeInfo>;
  setColumnTypes: (types: Record<string, ColumnTypeInfo>) => void;
  lastAddedItemId: { id: number; type: string } | null;
  setLastAddedItemId: (value: { id: number; type: string } | null) => void;
  setPendingDropTool: (tool: unknown) => void;
}

export interface Artifact {
  index: number;
  type: string;
  overridden?: boolean;
  [key: string]: unknown;
}

export const useStepsContext =
  useStepsContextJs as unknown as () => StepsContext;

export const useExplorerResults = useExplorerResultsJs as unknown as (
  explorer: NotebookStep,
) => {
  loading: boolean;
  artifact: Artifact | null;
  error: unknown;
  fetchExplorerResults: () => Promise<void>;
};

export const getExplorerStatus = explorerStatusJs as unknown as (
  status: number,
  t: TFunction,
) => string;

export const getConverterStatus = converterStatusJs as unknown as (
  status: number,
  t: TFunction,
) => string;

export const RunStatusDot = RunStatusDotView as unknown as ComponentType<{
  status: number;
  colorKey?: string;
  size?: number;
}>;

export const ArtifactViewer = ArtifactViewerView as unknown as ComponentType<{
  artifact: Artifact;
  onSaveEdit?: (figure: unknown) => Promise<void>;
  onResetEdit?: () => Promise<void>;
  canReset?: boolean;
  height?: number | null;
  expandTitle?: string;
  expanded?: boolean;
  onExpandedChange?: (open: boolean) => void;
}>;

export const ExplorerInfoModal =
  ExplorerInfoModalView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    explorer: NotebookStep;
    explorerComponent: Record<string, unknown>;
  }>;

export const isActiveStatus = (status: number) =>
  status !== STEP_FINISHED &&
  status !== STEP_FAILED &&
  status !== STEP_CANCELLED;

export const stepName = (
  step: NotebookStep,
  displayName: string | undefined,
  fallback: string,
) =>
  displayName ||
  (step.type === "explorer" ? step.exploration_type : step.converter) ||
  fallback;
