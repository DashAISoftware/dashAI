import React, { useState } from "react";
import { Box, Typography, Card, CardContent, Chip } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import {
  ResponsiveContainer,
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Bar,
  Cell,
} from "recharts";
import DatasetTable from "../DatasetTable";
import ExportableCard from "../ExportableCard";
import { useTranslation } from "react-i18next";
import { getColorByColumnType } from "../../../../utils";
import { getColumnTypeLabel } from "../../../../utils/typesLists";
import { cardSurfaceSx } from "../../../../styles/surfaces";
import {
  getChartPalette,
  getRechartsStyles,
} from "../../../../styles/chartPalette";
import { tableOf } from "../../../../utils/tableSource";

const OverviewTab = ({
  dataset,
  dtypes,
  columnTypes,
  nan,
  total_rows,
  fetchDatasetPage,
  onEditColumnName,
}) => {
  const { t } = useTranslation(["datasets", "common"]);

  const theme = useTheme();
  const chartColors = getChartPalette(theme);
  const chartStyles = getRechartsStyles(theme);
  const [activeBarIndex, setActiveBarIndex] = useState(null);
  const missingData = Object.entries(nan).map(([col, count]) => ({
    column: col,
    missing: count,
    percentage: ((count / total_rows) * 100).toFixed(1),
  }));

  // Get all unique dtype values
  const dtypeValues = new Set(Object.values(dtypes ?? {}));

  // Count occurrences of each dtype
  const typeCounts = Array.from(dtypeValues).map((dtype) => [
    dtype,
    Object.values(dtypes).filter((v) => v === dtype).length,
  ]);

  return (
    <Box display="flex" flexDirection="column" gap={8}>
      {/* Data View */}
      <Card sx={cardSurfaceSx(theme)}>
        <CardContent>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              justifyContent: "space-between",
              mb: 2,
            }}
          >
            <Typography variant="h5">
              {t("datasets:label.datasetPreview")}
            </Typography>
            <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
              {typeCounts.map(([type, count]) => {
                const tone = getColorByColumnType(type, theme);
                return (
                  <Box
                    key={type}
                    component="span"
                    sx={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 1.5,
                      height: 24,
                      px: 2.5,
                      borderRadius: `${theme.layout.radius.pill}px`,
                      fontSize: "body2.fontSize",
                      fontWeight: 600,
                      color: "text.primary",
                      bgcolor: alpha(tone, 0.1),
                      border: `1px solid ${alpha(tone, 0.35)}`,
                    }}
                  >
                    <Box
                      component="span"
                      sx={{
                        width: 7,
                        height: 7,
                        borderRadius: "50%",
                        bgcolor: tone,
                      }}
                    />
                    <Box component="span" sx={{ fontFamily: "fontFamilyMono" }}>
                      {count}
                    </Box>
                    {getColumnTypeLabel(type, t)}
                  </Box>
                );
              })}
            </Box>
          </Box>
          <DatasetTable
            fetchPage={fetchDatasetPage}
            deps={[dataset.file_path]}
            initialPageSize={10}
            tableSource={tableOf("dataset", dataset.id)}
            datasetId={dataset.id}
            datasetName={dataset.name}
            onEditColumn={onEditColumnName}
            editableColumns={true}
            cleanCategories
            columnTypes={
              columnTypes && Object.keys(columnTypes).length > 0
                ? columnTypes
                : dtypes
            }
          />
        </CardContent>
      </Card>
      {/* Missing Values Overview — only shown when there are missing values */}
      {missingData.some((data) => data.missing > 0) && (
        <ExportableCard
          filename="missing_values_overview"
          exportData={missingData}
          data-section="missing-values-overview"
        >
          <CardContent>
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1,
                mb: 2,
              }}
            >
              <Typography variant="h5">
                {t("datasets:label.missingValuesOverview")}
              </Typography>
              <Chip
                label={t("datasets:notebook.missingTotal", {
                  total: Object.values(nan).reduce((sum, v) => sum + v, 0),
                })}
                size="small"
                variant="outlined"
                sx={{ fontWeight: "bold" }}
              />
            </Box>
            <Box sx={{ width: "100%", height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={missingData} margin={{ bottom: 120 }}>
                  <CartesianGrid {...chartStyles.grid} />
                  <XAxis
                    dataKey="column"
                    angle={-45}
                    textAnchor="end"
                    interval={0}
                    {...chartStyles.axis}
                    tick={{
                      ...chartStyles.axis.tick,
                      fontSize: theme.typography.body2.fontSize,
                    }}
                  />
                  <YAxis {...chartStyles.axis} />
                  <Tooltip cursor={false} {...chartStyles.tooltip} />
                  <Bar
                    dataKey="missing"
                    fill={chartColors.series}
                    name={t("common:missing")}
                    activeBar={false}
                    onMouseEnter={(_, index) => setActiveBarIndex(index)}
                    onMouseLeave={() => setActiveBarIndex(null)}
                  >
                    {missingData.map((_, index) => (
                      <Cell
                        key={index}
                        fill={chartColors.series}
                        fillOpacity={
                          activeBarIndex === null || index === activeBarIndex
                            ? 1
                            : 0.5
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Box>
          </CardContent>
        </ExportableCard>
      )}
    </Box>
  );
};

export default OverviewTab;
