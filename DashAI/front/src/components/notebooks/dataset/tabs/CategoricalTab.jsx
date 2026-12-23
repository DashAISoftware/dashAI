import React, { useMemo, useState } from "react";
import { Box, Typography, CardContent, Button } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TitleIcon from "@mui/icons-material/Title";
import {
  ResponsiveContainer,
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Bar,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { StatBox } from "../StatBox";
import ExportableCard from "../ExportableCard";
import { useTranslation } from "react-i18next";
import {
  getChartPalette,
  getRechartsStyles,
} from "../../../../styles/chartPalette";
import cellText, { categoryLabels } from "../../../../utils/cellText";

const BATCH_SIZE = 10;

export const CategoricalTab = ({ categoricalStats, columnTypes }) => {
  const { t } = useTranslation(["datasets", "common"]);
  const theme = useTheme();
  const chartColors = getChartPalette(theme);
  const chartStyles = getRechartsStyles(theme);
  const [activeIndices, setActiveIndices] = useState({});
  const entries = useMemo(() => {
    const labels = categoryLabels(columnTypes);
    return Object.entries(categoricalStats ?? {}).map(([column, stats]) => {
      const label = labels[column] ?? cellText;
      return {
        column,
        stats,
        mostFrequent: label(stats.most_frequent),
        topValues: stats.top_5.map((entry) => ({
          ...entry,
          value: label(entry.value),
        })),
      };
    });
  }, [categoricalStats, columnTypes]);
  const [visibleCount, setVisibleCount] = useState(BATCH_SIZE);
  const visibleEntries = entries.slice(0, visibleCount);
  const remaining = entries.length - visibleCount;

  return (
    <Box display="flex" flexDirection="column" gap={8}>
      {visibleEntries.map(({ column, stats, mostFrequent, topValues }) => (
        <ExportableCard
          key={column}
          filename={`categorical_${column}`}
          exportData={{ column, ...stats }}
        >
          <CardContent>
            {/* Header */}
            <Box display="flex" alignItems="center" mb={4}>
              <TitleIcon sx={{ color: "primary.main", mr: 2 }} />
              <Typography variant="h5">{column}</Typography>
            </Box>

            {/* Summary Stats */}
            <Box display="flex" flexWrap="wrap" gap={4} mb={8}>
              <Box flex="1 1 300px" minWidth="250px">
                <StatBox
                  label={t("datasets:label.uniqueValues")}
                  value={stats.n_unique}
                />
              </Box>
              <Box flex="1 1 300px" minWidth="250px">
                <StatBox
                  label={t("datasets:label.mostFrequent")}
                  value={mostFrequent}
                />
              </Box>
              <Box flex="1 1 300px" minWidth="250px">
                <StatBox
                  label={t("datasets:label.topValueCount")}
                  value={stats.most_frequent_count}
                />
              </Box>
            </Box>

            {/* Charts */}
            <Box display="flex" flexWrap="wrap" gap={8}>
              {/* Value Distribution */}
              <Box flex="1 1 400px" minWidth="300px">
                <Typography
                  variant="subtitle2"
                  color="text.secondary"
                  gutterBottom
                >
                  {t("datasets:label.valueDistribution")}
                </Typography>
                <Box sx={{ width: "100%", height: 250 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={topValues}>
                      <CartesianGrid {...chartStyles.grid} />
                      <XAxis
                        dataKey="value"
                        angle={-45}
                        textAnchor="end"
                        height={80}
                        {...chartStyles.axis}
                      />
                      <YAxis {...chartStyles.axis} />
                      <Tooltip cursor={false} {...chartStyles.tooltip} />
                      <Bar
                        dataKey="count"
                        fill={chartColors.series}
                        name={t("common:count")}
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
                        {topValues.map((_, index) => {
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

              {/* Proportion */}
              <Box flex="1 1 400px" minWidth="300px">
                <Typography
                  variant="subtitle2"
                  color="text.secondary"
                  gutterBottom
                >
                  {t("datasets:label.proportion")}
                </Typography>
                <Box sx={{ width: "100%", height: 250 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={topValues}
                        dataKey="count"
                        nameKey="value"
                        cx="50%"
                        cy="50%"
                        outerRadius={80}
                        stroke={chartColors.surface}
                        strokeWidth={2}
                        label={{ fill: chartColors.tick }}
                      >
                        {topValues.map((entry, index) => (
                          <Cell
                            key={index}
                            fill={chartColors.categorical[index]}
                          />
                        ))}
                      </Pie>
                      <Tooltip {...chartStyles.tooltip} />
                    </PieChart>
                  </ResponsiveContainer>
                </Box>
              </Box>
            </Box>
          </CardContent>
        </ExportableCard>
      ))}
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
