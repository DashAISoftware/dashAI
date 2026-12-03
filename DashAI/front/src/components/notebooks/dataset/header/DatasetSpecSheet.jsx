import PropTypes from "prop-types";
import { Box, Paper, Tooltip, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import { formatDate } from "../../../../pages/results/constants/formatDate";

const TASK_KEYS = {
  "Tabular Classification": "tabularClassification",
  "Image Classification": "imageClassification",
  "Text Classification": "textClassification",
  Translation: "translation",
  Regression: "regression",
  EDA: "eda",
};

const qualityColor = (score) => {
  if (score == null) return "text.primary";
  if (score >= 80) return "success.main";
  if (score >= 50) return "warning.main";
  return "error.main";
};

function SpecCell({ label, value, mono, wide, color, tooltip }) {
  const content = (
    <Typography
      variant="body2"
      fontWeight={600}
      color={color ?? "text.primary"}
      sx={{
        fontFamily: mono ? "monospace" : undefined,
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
        py: 3,
        minWidth: 0,
        gridColumn: wide ? "1 / -1" : "auto",
        borderTop: 1,
        borderColor: "divider",
      }}
    >
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      {tooltip ? (
        <Tooltip title={tooltip} arrow placement="bottom-start">
          {content}
        </Tooltip>
      ) : (
        content
      )}
    </Box>
  );
}

SpecCell.propTypes = {
  label: PropTypes.string.isRequired,
  value: PropTypes.node,
  mono: PropTypes.bool,
  wide: PropTypes.bool,
  color: PropTypes.string,
  tooltip: PropTypes.string,
};

export default function DatasetSpecSheet({
  dataset,
  datasetInfo,
  folders,
  actions,
}) {
  const { t, i18n } = useTranslation(["datasets", "common"]);
  const numberFormat = new Intl.NumberFormat(i18n.language);
  const score = datasetInfo?.quality_info?.data_quality_score;
  const memory = datasetInfo?.general_info?.memory_usage_mb;
  const folderName = (folders ?? []).find(
    (folder) => folder.id === dataset.folder_id,
  )?.name;
  const taskKey = dataset.task ? TASK_KEYS[dataset.task] : null;

  const cells = [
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
      color: qualityColor(score),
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
    <Paper variant="outlined" sx={{ overflow: "hidden" }}>
      <Box
        sx={{
          px: 4,
          py: 3,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 3,
        }}
      >
        <Typography variant="h5" component="h1" sx={{ minWidth: 0 }} noWrap>
          {dataset.name}
        </Typography>
        {actions && (
          <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
            {actions}
          </Box>
        )}
      </Box>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))",
        }}
      >
        {cells.map(({ key, ...cell }) => (
          <SpecCell key={key} {...cell} />
        ))}
      </Box>
    </Paper>
  );
}

DatasetSpecSheet.propTypes = {
  dataset: PropTypes.object.isRequired,
  datasetInfo: PropTypes.object,
  folders: PropTypes.array,
  actions: PropTypes.node,
};
