import type { Theme } from "@mui/material/styles";
import type { TFunction } from "i18next";
import type { DatafileStatus } from "../../api/hub";
import type { StatusMarkState } from "../shared/logo/StatusMark";

export const HUB_ROOT = "/app/data/hub";

export const hubSourcePath = (sourceName: string) =>
  `${HUB_ROOT}/${sourceName}`;

export const hubImportPath = (datafileId: number | string) =>
  `${HUB_ROOT}/import/${datafileId}`;

export function formatBytes(bytes?: number | null): string | null {
  if (!bytes) return null;
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
}

export function downloadStatusLabel(
  t: TFunction,
  status: DatafileStatus,
): string {
  switch (status) {
    case "downloading":
      return t("hub:downloading");
    case "error":
      return t("hub:downloadFailed");
    case "cancelled":
      return t("hub:downloadCancelled");
    default:
      return t("hub:downloaded");
  }
}

export function downloadStatusTone(
  theme: Theme,
  status: DatafileStatus,
): string {
  switch (status) {
    case "downloading":
      return theme.palette.primary.main;
    case "error":
      return theme.palette.error.main;
    case "cancelled":
      return theme.palette.cancelled.text;
    default:
      return theme.palette.success.main;
  }
}

export function downloadMarkState(status: DatafileStatus): StatusMarkState {
  if (status === "downloading") return "active";
  if (status === "cancelled") return "partial";
  return "done";
}

export function licenseFromTags(tags?: string[] | null): string | null {
  const tag = (tags ?? []).find((item) => /^license:./i.test(item));
  return tag ? tag.slice("license:".length) : null;
}

export const hubDatasetPath = (sourceName: string, datasetId: string) =>
  `${hubSourcePath(sourceName)}/details/${encodeURIComponent(datasetId)}`;

export function openedDatasetId(rest?: string): string | null {
  const prefix = "details/";
  if (!rest || !rest.startsWith(prefix)) return null;
  const raw = rest.slice(prefix.length);
  if (!raw) return null;
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}
