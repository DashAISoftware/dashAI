import type { ReactNode } from "react";
import { useTheme } from "@mui/material/styles";
import TableChartOutlinedIcon from "@mui/icons-material/TableChartOutlined";
import { useTranslation } from "react-i18next";
import { formatDate } from "../../../../pages/results/constants/formatDate";
import SpecSheet, { type SpecCellData } from "../../../shared/SpecSheet";
import {
  TASK_KEYS,
  type DataDataset,
  type DataFolder,
} from "../../dataTypes/dataModule";

export interface DatasetInfoSummary {
  total_rows?: number;
  total_columns?: number;
  general_info?: { memory_usage_mb?: number } | null;
  quality_info?: { data_quality_score?: number | null } | null;
}

interface DatasetSpecSheetProps {
  dataset: DataDataset;
  datasetInfo?: DatasetInfoSummary | null;
  folders?: DataFolder[];
  actions?: ReactNode;
  status?: ReactNode;
}

export default function DatasetSpecSheet({
  dataset,
  datasetInfo,
  folders,
  actions,
  status,
}: DatasetSpecSheetProps) {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["datasets", "common"]);
  const numberFormat = new Intl.NumberFormat(i18n.language);
  const score = datasetInfo?.quality_info?.data_quality_score;
  const memory = datasetInfo?.general_info?.memory_usage_mb;
  const folderName = (folders ?? []).find(
    (folder) => folder.id === dataset.folder_id,
  )?.name;
  const taskKey = dataset.task ? TASK_KEYS[dataset.task] : null;
  const qualityColor =
    score == null
      ? "text.primary"
      : score >= 80
        ? "success.main"
        : score >= 50
          ? "warning.main"
          : "error.main";

  const cells: SpecCellData[] = [
    {
      key: "rows",
      label: t("datasets:spec.rows"),
      value:
        datasetInfo?.total_rows != null
          ? numberFormat.format(datasetInfo.total_rows)
          : null,
      mono: true,
    },
    {
      key: "columns",
      label: t("datasets:spec.columns"),
      value:
        datasetInfo?.total_columns != null
          ? numberFormat.format(datasetInfo.total_columns)
          : null,
      mono: true,
    },
    {
      key: "memory",
      label: t("datasets:spec.memory"),
      value: memory != null ? `${memory.toFixed(2)} MB` : null,
      mono: true,
    },
    {
      key: "quality",
      label: t("datasets:spec.quality"),
      value: score != null ? `${score.toFixed(1)} %` : null,
      mono: true,
      color: qualityColor,
      tooltip: t("datasets:label.dataQualityScoreTooltip"),
    },
    {
      key: "task",
      label: t("datasets:spec.task"),
      value: dataset.task
        ? taskKey
          ? t(`datasets:task.${taskKey}`)
          : dataset.task
        : null,
    },
    {
      key: "folder",
      label: t("datasets:spec.folder"),
      value: folderName ?? t("datasets:label.noFolder"),
    },
    {
      key: "created",
      label: t("datasets:spec.created"),
      value: dataset.created ? formatDate(dataset.created) : null,
    },
    {
      key: "modified",
      label: t("datasets:spec.modified"),
      value: dataset.last_modified ? formatDate(dataset.last_modified) : null,
    },
    {
      key: "id",
      label: t("datasets:spec.id"),
      value: `#${dataset.id}`,
      mono: true,
    },
    {
      key: "file",
      label: t("datasets:spec.file"),
      value: dataset.file_path || null,
      mono: true,
      wide: true,
    },
  ];

  return (
    <SpecSheet
      title={dataset.name}
      Icon={TableChartOutlinedIcon}
      iconColor={theme.palette.accent.amber}
      cells={cells}
      status={status}
      actions={actions}
    />
  );
}
