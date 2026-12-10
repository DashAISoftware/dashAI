import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TableChartOutlinedIcon from "@mui/icons-material/TableChartOutlined";
import { useTranslation } from "react-i18next";
import SpecSheet, { type SpecCellData } from "./SpecSheet";

const formatCreated = (value: string, locale: string) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(locale, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
};

export interface SheetDataset {
  id: number;
  name: string;
  task?: string | null;
  created?: string;
  total_rows?: number | null;
  total_columns?: number | null;
}

export default function DatasetSheet({
  dataset,
  missingColumns,
}: {
  dataset: SheetDataset;
  missingColumns?: number;
}) {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["models", "datasets", "common"]);
  const number = (value?: number | null) =>
    value == null ? "?" : value.toLocaleString(i18n.language);
  const cells: SpecCellData[] = [
    {
      key: "rows",
      label: t("models:sessionConfig.rows"),
      value: number(dataset.total_rows),
      mono: true,
    },
    {
      key: "columns",
      label: t("models:sessionConfig.columns"),
      value: number(dataset.total_columns),
      mono: true,
    },
    {
      key: "task",
      label: t("datasets:label.task"),
      value: dataset.task || t("models:sessionConfig.noTask"),
      truncate: true,
    },
    {
      key: "created",
      label: t("common:created"),
      value: dataset.created
        ? formatCreated(dataset.created, i18n.language)
        : "",
      truncate: true,
    },
  ];
  if (missingColumns != null) {
    cells.push({
      key: "missing",
      label: t("models:sessionConfig.columnsWithMissing"),
      value: number(missingColumns),
      mono: true,
      color: missingColumns > 0 ? theme.palette.warning.main : undefined,
    });
  }
  return (
    <Box sx={{ mt: 3 }}>
      <SpecSheet
        title={dataset.name}
        Icon={TableChartOutlinedIcon}
        iconColor={theme.palette.primary.main}
        cells={cells}
        minCellWidth={130}
      />
    </Box>
  );
}
