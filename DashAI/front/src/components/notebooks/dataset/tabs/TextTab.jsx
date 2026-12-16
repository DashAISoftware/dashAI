import React, { useState, useRef, useLayoutEffect } from "react";
import {
  Box,
  Typography,
  CardContent,
  Chip,
  Alert,
  Tooltip,
  Button,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TextFieldsIcon from "@mui/icons-material/TextFields";
import {
  ResponsiveContainer,
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip as RechartsTooltip,
  Bar,
  Cell,
} from "recharts";
import { StatBox } from "../StatBox";
import { MetricRow } from "../MetricRow";
import ExportableCard from "../ExportableCard";
import { useTranslation } from "react-i18next";
import {
  getChartPalette,
  getRechartsStyles,
} from "../../../../styles/chartPalette";

const BATCH_SIZE = 10;

export const TextTab = ({ textStats, scrollToColumn, setScrollToColumn }) => {
  const theme = useTheme();
  const chartColors = getChartPalette(theme);
  const chartStyles = getRechartsStyles(theme);
  const { t } = useTranslation(["datasets", "common"]);
  const [activeIndices, setActiveIndices] = useState({});
  const entries = Object.entries(textStats ?? {});
  const [visibleCount, setVisibleCount] = useState(BATCH_SIZE);
  const visibleEntries = entries.slice(0, visibleCount);
  const remaining = entries.length - visibleCount;
  const pendingScrollRef = useRef(null);

  useLayoutEffect(() => {
    if (!scrollToColumn) {
      if (!pendingScrollRef.current) return;
      const col = pendingScrollRef.current;
      const card = document.querySelector(`[data-column-card="${col}"]`);
      if (!card) return;
      pendingScrollRef.current = null;
      card.scrollIntoView({ behavior: "smooth", block: "center" });
      card.style.transition = "box-shadow 0.3s";
      card.style.boxShadow = `0 0 0 2px ${theme.palette.warning.main}`;
      setTimeout(() => {
        card.style.boxShadow = "";
      }, 2000);
      return;
    }
    const idx = entries.findIndex(([col]) => col === scrollToColumn);
    if (idx === -1) return;
    if (idx >= visibleCount) {
      pendingScrollRef.current = scrollToColumn;
      setVisibleCount(idx + 1);
    } else {
      const card = document.querySelector(
        `[data-column-card="${scrollToColumn}"]`,
      );
      if (card) {
        card.scrollIntoView({ behavior: "smooth", block: "center" });
        card.style.transition = "box-shadow 0.3s";
        card.style.boxShadow = `0 0 0 2px ${theme.palette.warning.main}`;
        setTimeout(() => {
          card.style.boxShadow = "";
        }, 2000);
      }
    }
    setScrollToColumn(null);
  }, [scrollToColumn, visibleCount]);

  return (
    <Box display="flex" flexDirection="column" gap={8}>
      {visibleEntries.map(([column, stats]) => {
        const lengthData = [
          {
            label: t("datasets:label.min"),
            value: stats.min_length,
          },
          {
            label: t("datasets:label.median"),
            value: stats.median_length,
          },
          {
            label: t("datasets:label.avg"),
            value: stats.avg_length,
          },
          {
            label: t("datasets:label.max"),
            value: stats.max_length,
          },
        ];

        const uniquePercentage = stats.unique_ratio
          ? (stats.unique_ratio * 100).toFixed(1)
          : null;

        return (
          <ExportableCard
            key={column}
            filename={`text_${column}`}
            exportData={{ column, ...stats }}
            data-column-card={column}
          >
            <CardContent>
              {/* Title */}
              <Box display="flex" alignItems="center" mb={4}>
                <TextFieldsIcon sx={{ color: "primary.main", mr: 2 }} />
                <Typography variant="h6" fontWeight="bold">
                  {column}
                </Typography>

                {uniquePercentage && (
                  <Tooltip title={t("datasets:label.uniquenessFormula")} arrow>
                    <Chip
                      label={t("datasets:label.uniquePercentage", {
                        percentage: uniquePercentage,
                      })}
                      size="small"
                      sx={{
                        ml: 4,
                        bgcolor:
                          uniquePercentage > 90
                            ? theme.palette.success.main
                            : uniquePercentage > 30
                              ? theme.palette.warning.main
                              : theme.palette.error.main,
                        color: "white",
                        cursor: "default",
                      }}
                    />
                  </Tooltip>
                )}
              </Box>

              {parseFloat(uniquePercentage) <= 30 && (
                <Alert severity="warning" sx={{ mb: 6 }}>
                  {t("datasets:label.lowUniquenessWarning")}
                </Alert>
              )}

              {/* Summary Stats (StatBoxes) */}
              <Box display="flex" flexWrap="wrap" gap={4} mb={6}>
                <Box flex="1 1 200px" minWidth="150px">
                  <StatBox
                    label={t("datasets:label.avgLength")}
                    value={Math.round(stats.avg_length)}
                  />
                </Box>

                <Box flex="1 1 200px" minWidth="150px">
                  <StatBox
                    label={t("datasets:label.medianLength")}
                    value={stats.median_length}
                  />
                </Box>

                {stats.avg_word_count && (
                  <Box flex="1 1 200px" minWidth="150px">
                    <StatBox
                      label={t("datasets:label.avgWordCount")}
                      value={Math.round(stats.avg_word_count)}
                    />
                  </Box>
                )}

                <Box flex="1 1 200px" minWidth="150px">
                  <StatBox
                    label={t("datasets:label.uniqueValues")}
                    value={stats.unique_count}
                  />
                </Box>
              </Box>

              {/* Two-column metric grouping */}
              <Box display="flex" flexWrap="wrap" gap={8}>
                <Box flex="1 1 300px" minWidth="250px">
                  <Typography
                    variant="body1"
                    fontWeight="bold"
                    color="text.primary"
                    gutterBottom
                    sx={{
                      textTransform: "uppercase",
                      fontFamily: '"Geist Mono", monospace',
                      fontSize: 11,
                      letterSpacing: "0.12em",
                      fontWeight: 600,
                      color: "text.secondary",
                    }}
                  >
                    {t("datasets:label.lengthMetrics")}
                  </Typography>

                  <Box display="flex" gap={8}>
                    {/* Column 1 */}
                    <Box display="flex" flexDirection="column" gap={2} flex="1">
                      <MetricRow
                        label={t("datasets:label.minLength")}
                        value={stats.min_length}
                      />
                      <MetricRow
                        label={t("datasets:label.medianLength")}
                        value={stats.median_length}
                      />
                      <MetricRow
                        label={t("datasets:label.mean")}
                        value={stats.avg_length?.toFixed(1)}
                      />
                    </Box>

                    {/* Column 2 */}
                    <Box display="flex" flexDirection="column" gap={2} flex="1">
                      <MetricRow
                        label={t("datasets:label.maxLength")}
                        value={stats.max_length}
                      />
                      <MetricRow
                        label={t("datasets:label.range")}
                        value={stats.max_length - stats.min_length}
                      />
                    </Box>
                  </Box>
                </Box>
              </Box>

              {/* Plot: Length Distribution */}
              <Box mt={8}>
                <Typography
                  variant="subtitle2"
                  color="text.secondary"
                  gutterBottom
                >
                  {t("datasets:label.lengthDistribution")}
                </Typography>
                <Box sx={{ width: "100%", height: 250 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={lengthData}>
                      <CartesianGrid {...chartStyles.grid} />
                      <XAxis dataKey="label" {...chartStyles.axis} />
                      <YAxis {...chartStyles.axis} />
                      <RechartsTooltip
                        cursor={false}
                        {...chartStyles.tooltip}
                      />
                      <Bar
                        dataKey="value"
                        fill={chartColors.series}
                        name={t("common:value")}
                        activeBar={false}
                        onMouseEnter={(_, index) =>
                          setActiveIndices((prev) => ({
                            ...prev,
                            [column]: index,
                          }))
                        }
                        onMouseLeave={() =>
                          setActiveIndices((prev) => ({
                            ...prev,
                            [column]: null,
                          }))
                        }
                      >
                        {lengthData.map((entry, index) => {
                          const activeIndex = activeIndices[column] ?? null;
                          return (
                            <Cell
                              key={index}
                              fill={chartColors.series}
                              fillOpacity={
                                activeIndex === null || index === activeIndex
                                  ? 1
                                  : 0.5
                              }
                            />
                          );
                        })}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </Box>
              </Box>
            </CardContent>
          </ExportableCard>
        );
      })}
      {remaining > 0 && (
        <Box display="flex" justifyContent="center" mt={1} mb={2}>
          <Button
            variant="outlined"
            onClick={() => setVisibleCount((c) => c + BATCH_SIZE)}
          >
            {t("datasets:label.showMore", { count: remaining })}
          </Button>
        </Box>
      )}
    </Box>
  );
};
