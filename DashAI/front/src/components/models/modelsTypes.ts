import { useEffect, useMemo, useState } from "react";
import { getDatasetTypes } from "../../api/datasets";
import { useModels as useModelsJs } from "./ModelsContext";

export interface ColumnRole {
  name: string;
  label?: string;
  types?: string[];
  min?: number | string;
  max?: number | string;
  required?: boolean;
  transformable?: boolean;
}

export interface ModelTask {
  name: string;
  display_name?: string;
  description?: string;
  metadata?: {
    icon?: string;
    short_description?: string;
    requires_target?: boolean;
    column_roles?: ColumnRole[];
    io_roles?: { inputs?: string[]; outputs?: string[] };
  };
}

export interface ModelSession {
  id: number;
  name: string;
  task_name?: string | null;
  dataset_id?: number | null;
  description?: string | null;
  created?: string;
  last_modified?: string;
}

export interface ModelsDataset {
  id: number;
  name: string;
  task?: string | null;
  status?: number;
  total_rows?: number | null;
  total_columns?: number | null;
  folder_id?: number | null;
  last_modified?: string;
}

export interface ModelComponent {
  name: string;
  display_name?: string;
  metadata?: { requires_download?: boolean; [key: string]: unknown };
  required_credentials?: string[];
  optional_credentials?: string[];
  credentials_satisfied?: boolean;
}

export interface ModelsContextSlice {
  tasks: ModelTask[];
  loadingTasks: boolean;
  fetchTasks: () => Promise<void>;
  sessions: ModelSession[];
  datasets: ModelsDataset[];
  datasetsLoaded: boolean;
  selectedDatasetId: number | null;
  selectedSessionId: number | null;
  getModelsForTask: (taskName: string) => Promise<ModelComponent[]>;
  focusedTaskName: string | null;
  setFocusedTaskName: (name: string | null) => void;
  step: number;
}

export const useModelsSlice = () =>
  useModelsJs() as unknown as ModelsContextSlice;

export const FINISHED_DATASET = 3;

export const taskDisplayName = (task?: ModelTask | null, fallback = "") =>
  task?.display_name || task?.name || fallback;

export const isUnsupervised = (task?: ModelTask | null) =>
  task?.metadata?.requires_target === false;

const roleMinimum = (role: ColumnRole) => {
  const min = Number(role.min);
  return Number.isFinite(min) && min > 0 ? min : 1;
};

export const datasetFitsTask = (
  columnTypes: Record<string, string> | undefined,
  task: ModelTask,
) => {
  if (!columnTypes) return false;
  const roles = task.metadata?.column_roles ?? [];
  const inputs = task.metadata?.io_roles?.inputs ?? [];
  const hasRequiredInput = roles.some(
    (role) => role.required && inputs.includes(role.name),
  );
  let optionalInputCounted = false;
  const needs = roles
    .map((role) => {
      let count = 0;
      if (role.required) count = roleMinimum(role);
      else if (
        !hasRequiredInput &&
        !optionalInputCounted &&
        inputs.includes(role.name)
      ) {
        optionalInputCounted = true;
        count = 1;
      }
      return { types: role.types ?? [], count };
    })
    .filter((need) => need.count > 0)
    .sort((a, b) => a.types.length - b.types.length);
  const pool = Object.values(columnTypes);
  return needs.every((need) => {
    for (let index = 0; index < need.count; index += 1) {
      const found = pool.findIndex((type) => need.types.includes(type));
      if (found === -1) return false;
      pool.splice(found, 1);
    }
    return true;
  });
};

type TypesResponse = Record<string, { type?: string } | string>;

const typesCache = new Map<string, Promise<Record<string, string> | null>>();

const TYPE_REQUEST_LIMIT = 4;

const loadTypes = (dataset: ModelsDataset) => {
  const key = `${dataset.id}:${dataset.last_modified ?? ""}`;
  let entry = typesCache.get(key);
  if (!entry) {
    entry = (getDatasetTypes(dataset.id) as Promise<TypesResponse>)
      .then((response) =>
        Object.fromEntries(
          Object.entries(response ?? {}).map(([column, info]) => [
            column,
            typeof info === "string" ? info : (info?.type ?? ""),
          ]),
        ),
      )
      .catch(() => {
        typesCache.delete(key);
        return null;
      });
    typesCache.set(key, entry);
  }
  return entry;
};

export function useDatasetColumnTypes(datasets: ModelsDataset[]) {
  const ready = useMemo(
    () => datasets.filter((dataset) => dataset.status === FINISHED_DATASET),
    [datasets],
  );
  const key = ready
    .map((dataset) => `${dataset.id}:${dataset.last_modified ?? ""}`)
    .join("|");
  const [loaded, setLoaded] = useState<{
    key: string;
    typesById: Record<number, Record<string, string>>;
  }>({ key: "", typesById: {} });

  useEffect(() => {
    if (ready.length === 0) {
      setLoaded({ key, typesById: {} });
      return undefined;
    }
    let cancelled = false;
    let next = 0;
    const found: Record<number, Record<string, string>> = {};
    const worker = async () => {
      while (!cancelled && next < ready.length) {
        const dataset = ready[next];
        next += 1;
        const types = await loadTypes(dataset);
        if (types) found[dataset.id] = types;
      }
    };
    Promise.all(
      Array.from(
        { length: Math.min(TYPE_REQUEST_LIMIT, ready.length) },
        worker,
      ),
    ).then(() => {
      if (!cancelled) setLoaded({ key, typesById: found });
    });
    return () => {
      cancelled = true;
    };
  }, [key]);

  return { typesById: loaded.typesById, loading: loaded.key !== key };
}
