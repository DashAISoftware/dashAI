import type { ComponentType, ReactNode } from "react";
import type { Theme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import {
  getComponentCredentialState as getCredentialStateJs,
  useCredentialStatuses as useCredentialStatusesJs,
} from "../../credentials/credentialStatus";
import { useModelDownloadGate as useModelDownloadGateJs } from "../model/ComponentDownloadControl";
import type { ParamSchemas } from "../../../utils/paramDisplay";
import DeleteConfirmationModalView from "../../threeSectionLayout/DeleteConfirmationModal";
import RunEditDialogView from "../RunEditDialog";
import {
  ModelIcon as ModelIconView,
  iconByName as iconByNameJs,
} from "../model/ModelIcon";
import {
  canTrainRun as canTrainRunJs,
  getRunStatus as getRunStatusJs,
  getRunStatusColor as getRunStatusColorJs,
  isRunActive as isRunActiveJs,
} from "../../../utils/runStatus";

export type MetricValues = Record<string, number | null | undefined>;

export interface SessionRun {
  id: number;
  name: string;
  model_name: string;
  status: number;
  created?: string;
  start_time?: string | null;
  end_time?: string | null;
  description?: string | null;
  parameters?: Record<string, unknown>;
  optimizer_name?: string | null;
  optimizer_parameters?: Record<string, unknown>;
  goal_metric?: string | null;
  nested?: unknown;
  model_session_id?: number;
  [key: string]: unknown;
}

export interface SessionModel {
  name: string;
  display_name?: string | null;
  color?: string;
  metadata?: {
    icon?: string;
    color?: string;
    requires_download?: boolean;
    [key: string]: unknown;
  } | null;
  required_credentials?: string[];
  optional_credentials?: string[];
  credentials_satisfied?: boolean;
  downloaded?: boolean;
  schema?: { properties?: ParamSchemas };
  [key: string]: unknown;
}

export interface SessionShape {
  id: number;
  name: string;
  task_name?: string | null;
  dataset_id?: number | null;
  evaluation_strategy?: string | null;
  splits?: string | Record<string, unknown> | null;
  description?: string | null;
  created?: string;
  last_modified?: string;
  preprocessing?: { steps?: unknown[] } | null;
  preprocessing_status?: string | null;
  preprocessing_error?: string | null;
  preprocessing_job_id?: string | null;
  column_roles?: Record<string, unknown>;
  [key: string]: unknown;
}

export const useCredentialStatuses =
  useCredentialStatusesJs as unknown as () => {
    statuses: Record<string, boolean>;
    loaded: boolean;
  };

export const getComponentCredentialState = getCredentialStateJs as unknown as (
  component: Partial<SessionModel>,
  statuses: Record<string, boolean>,
  loaded: boolean,
) => { locked: boolean; requiredPlatforms: string };

export const useModelDownloadGate = useModelDownloadGateJs as unknown as (
  model: SessionModel | undefined,
  runModelName: string,
) => { modelNotDownloaded: boolean };

export const DeleteConfirmationModal =
  DeleteConfirmationModalView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    onConfirm?: () => void;
    content?: ReactNode;
    warning?: ReactNode;
    confirmLabel?: string;
  }>;

export const RunEditDialog = RunEditDialogView as unknown as ComponentType<{
  run: SessionRun;
  session: SessionShape | null;
  existingRuns: SessionRun[];
  onRefresh?: () => void;
  open: boolean;
  onClose: () => void;
}>;

export const ModelIcon = ModelIconView as unknown as ComponentType<{
  iconName?: string;
  color?: string;
}>;

export const iconByName = iconByNameJs as unknown as (
  name?: string,
) => ComponentType<SvgIconProps>;

export const canTrainRun = canTrainRunJs as unknown as (
  status: number,
) => boolean;
export const isRunActive = isRunActiveJs as unknown as (
  status: number,
) => boolean;
export const getRunStatus = getRunStatusJs as unknown as (
  status: number,
  t: (key: string) => string,
) => string;
export const getRunStatusColor = getRunStatusColorJs as unknown as (
  status: number,
) => "default" | "info" | "success" | "error" | "cancelled";

export const runStatusTone = (theme: Theme, status: number) => {
  const key = getRunStatusColor(status);
  return key === "default"
    ? theme.palette.text.disabled
    : theme.palette[key].main;
};

export const modelTone = (theme: Theme, model?: SessionModel | null) =>
  model?.color || model?.metadata?.color || theme.palette.primary.main;

export const runDuration = (run: SessionRun) => {
  if (!run.start_time || !run.end_time) return null;
  const seconds = Math.max(
    0,
    Math.round(
      (new Date(run.end_time).getTime() - new Date(run.start_time).getTime()) /
        1000,
    ),
  );
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return minutes > 0
    ? `${minutes}m ${String(rest).padStart(2, "0")}s`
    : `${rest}s`;
};
