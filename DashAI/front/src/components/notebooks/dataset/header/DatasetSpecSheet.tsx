import type { ReactNode } from "react";
import { Box, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TableChartOutlinedIcon from "@mui/icons-material/TableChartOutlined";
import { useTranslation } from "react-i18next";
import { formatDate } from "../../../../pages/results/constants/formatDate";
import { iconTileSx } from "../../../../styles/surfaces";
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

interface SpecCellData {
  key: string;
  label: string;
  value: ReactNode;
  mono?: boolean;
  wide?: boolean;
  color?: string;
  tooltip?: string;
}

interface DatasetSpecSheetProps {
  dataset: DataDataset;
  datasetInfo?: DatasetInfoSummary | null;
  folders?: DataFolder[];
  actions?: ReactNode;
  status?: ReactNode;
}

function SpecCell({
  label,
  value,
  mono,
  wide,
  color,
  tooltip,
}: Omit<SpecCellData, "key">) {
  const theme = useTheme();
  const content = (
    <Typography
      component="div"
      sx={{
        mt: 0.5,
        fontSize: 13.5,
        fontWeight: 600,
        lineHeight: 1.35,
        color: color ?? "text.primary",
        fontFamily: mono ? '"Geist Mono", monospace' : undefined,
        wordBreak: wide ? "break-all" : "normal",
      }}
    >
      {value}
    </Typography>
  );
  return (
    <Box
      sx={{
        px: 4,
        py: 2.5,
        minWidth: 0,
        gridColumn: wide ? "1 / -1" : "auto",
        borderTop: `1px solid ${theme.palette.divider}`,
      }}
    >
      <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
        {label}
      </Typography>
      {tooltip ? (
        <Tooltip title={tooltip} arrow placement="bottom-start">
          <Box component="span" sx={{ display: "inline-block" }}>
            {content}
          </Box>
        </Tooltip>
      ) : (
        content
      )}
    </Box>
  );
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
  ].filter((cell) => cell.value != null && cell.value !== "");

  return (
    <Box
      component="section"
      aria-label={dataset.name}
      sx={{
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.sheet - 2}px`,
        overflow: "hidden",
        bgcolor: "background.paper",
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 3,
          flexWrap: "wrap",
          px: 4,
          py: 3.5,
        }}
      >
        <Box sx={iconTileSx(theme, theme.palette.accent.amber, 40)}>
          <TableChartOutlinedIcon sx={{ fontSize: 21 }} />
        </Box>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography
            component="h1"
            noWrap
            sx={{ fontSize: 20, fontWeight: 700, letterSpacing: "-0.01em" }}
          >
            {dataset.name}
          </Typography>
          {status && <Box sx={{ mt: 0.5 }}>{status}</Box>}
        </Box>
        {actions && (
          <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
            {actions}
          </Box>
        )}
      </Box>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))",
        }}
      >
        {cells.map(({ key, ...cell }) => (
          <SpecCell key={key} {...cell} />
        ))}
      </Box>
    </Box>
  );
}
