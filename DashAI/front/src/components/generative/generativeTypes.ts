import type { Dispatch, SetStateAction } from "react";
import type { TFunction } from "i18next";
import { useGenerative as useGenerativeJs } from "./GenerativeContext";
import {
  noneText,
  optionLabel,
  type ParamSchema,
} from "../../utils/paramDisplay";

export type SessionId = number;

export interface SchemaProperty {
  type?: string | string[];
  title?: string;
  description?: string;
  placeholder?: unknown;
  [key: string]: unknown;
}

export interface GenerativeComponent {
  name: string;
  display_name?: string | null;
  description?: string | null;
  type?: string;
  downloaded?: boolean;
  task_name?: string;
  task_display_name?: string;
  metadata?: Record<string, unknown> & {
    requires_download?: boolean;
    icon?: string;
    inputs?: Record<string, number>;
  };
  schema?: { properties?: Record<string, SchemaProperty> };
}

export interface GenerativeSession {
  id: SessionId;
  name: string;
  description?: string | null;
  task_name: string;
  model_name?: string | null;
  workflow_name?: string | null;
  parameters?: Record<string, unknown>;
  created?: string;
  last_modified?: string;
}

export interface HistoryChange {
  parameter: string;
  oldValue: unknown;
  newValue: unknown;
}

export interface HistoryEvent {
  id: number;
  timestamp: string;
  description?: string;
  changes: HistoryChange[];
}

type OpenMap = Record<string, boolean>;

export interface GenerativeContextValue {
  selectedSessionId: SessionId | null;
  selectedTaskName: string;
  selectedWorkflowName: string | null;
  tasks: GenerativeComponent[];
  workflows: GenerativeComponent[];
  models: GenerativeComponent[];
  modelLabel: (name?: string | null) => string;
  sessions: GenerativeSession[];
  setSessions: Dispatch<SetStateAction<GenerativeSession[]>>;
  paramsVersion: number;
  setParamsVersion: Dispatch<SetStateAction<number>>;
  fetchSessions: () => Promise<unknown>;
  openSections: OpenMap;
  setOpenSections: Dispatch<SetStateAction<OpenMap>>;
  deleteSessionById: (id: SessionId) => Promise<boolean>;
  deleteSessionsByIds: (ids: SessionId[]) => Promise<boolean>;
  editSession: (id: SessionId, name: string) => Promise<unknown>;
}

export const useGenerativeSlice = () =>
  useGenerativeJs() as unknown as GenerativeContextValue;

export function propertyLabel(
  key: string,
  property?: SchemaProperty | null,
): string {
  const title =
    typeof property?.title === "string" ? property.title.trim() : "";
  if (title) return title;
  const spaced = key.replace(/_/g, " ").trim();
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

export function formatParamValue(
  value: unknown,
  t: TFunction,
  property?: SchemaProperty | null,
): string {
  const schema = property as ParamSchema | null | undefined;
  const named = optionLabel(schema, value);
  if (named !== undefined) return named;
  if (value === null || value === undefined || value === "")
    return noneText(schema, t);
  if (typeof value === "boolean") return t(value ? "common:on" : "common:off");
  if (Array.isArray(value)) return value.map(String).join(", ");
  if (typeof value === "object") {
    const component = (value as { component?: unknown }).component;
    if (typeof component === "string") return component;
    try {
      return JSON.stringify(value);
    } catch {
      return String(value);
    }
  }
  return String(value);
}

export const DEVICE_KEY = "device";

const GPU_DEVICE =
  /^GPU\s*\d+\s*:\s*(.+?)(?:\s+-\s+Compute Capability\s+[\d.]+)?$/i;

export function deviceLabel(
  value: unknown,
  property?: SchemaProperty | null,
): string {
  const raw = String(value);
  // The card's name first: a GPU option is its own label, so the declared name
  // still carries the slot and the compute capability.
  const match = GPU_DEVICE.exec(raw.trim());
  if (match) return match[1].trim();
  return optionLabel(property as ParamSchema | null | undefined, raw) ?? raw;
}
