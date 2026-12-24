import { useCallback, useMemo, type ComponentType } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import ShowChartIcon from "@mui/icons-material/ShowChart";
import ScatterPlotOutlinedIcon from "@mui/icons-material/ScatterPlotOutlined";
import CategoryOutlinedIcon from "@mui/icons-material/CategoryOutlined";
import LightbulbOutlinedIcon from "@mui/icons-material/LightbulbOutlined";
import { useTranslation } from "react-i18next";
import SectionHeader from "../../threeSectionLayout/SectionHeader";
import { iconTileSx } from "../../../styles/surfaces";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";

const TAB_NUMERIC = 1;
const TAB_TEXT = 3;

type InsightKind = "distribution" | "outliers" | "type";

interface NumericColumnStats {
  skew?: number;
  outliers_count?: number;
}

interface TextColumnStats {
  unique_ratio?: number;
}

interface Insight {
  column: string;
  tab: number;
  kind: InsightKind;
  tag: string;
  message: string;
}

interface InsightsContext {
  setDatasetTab?: (tab: number) => void;
  setScrollToColumn?: (column: string | null) => void;
}

interface ColumnInsightsProps {
  numericStats?: Record<string, unknown> | null;
  textStats?: Record<string, unknown> | null;
  onNavigateTab?: (tab: number) => void;
}

const KIND_ICONS: Record<InsightKind, ComponentType<SvgIconProps>> = {
  distribution: ShowChartIcon,
  outliers: ScatterPlotOutlinedIcon,
  type: CategoryOutlinedIcon,
};

export default function ColumnInsights({
  numericStats,
  textStats,
  onNavigateTab,
}: ColumnInsightsProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const context =
    useDatasetsAndNotebooks() as unknown as InsightsContext | null;
  const setDatasetTab = onNavigateTab ?? context?.setDatasetTab ?? (() => {});
  const setScrollToColumn = context?.setScrollToColumn ?? (() => {});
  const tone = theme.palette.warning.main;

  const insights = useMemo(() => {
    const items: Insight[] = [];
    Object.entries(
      (numericStats ?? {}) as Record<string, NumericColumnStats>,
    ).forEach(([column, stats]) => {
      if ((stats.skew ?? 0) > 1) {
        items.push({
          column,
          tab: TAB_NUMERIC,
          kind: "distribution",
          tag: t("datasets:label.insightTagDistribution"),
          message: t("datasets:label.insightSkewed", {
            value: (stats.skew ?? 0).toFixed(2),
          }),
        });
      }
      if ((stats.outliers_count ?? 0) > 0) {
        items.push({
          column,
          tab: TAB_NUMERIC,
          kind: "outliers",
          tag: t("datasets:label.insightTagOutliers"),
          message: t("datasets:label.insightOutliers", {
            count: stats.outliers_count,
          }),
        });
      }
    });
    Object.entries(
      (textStats ?? {}) as Record<string, TextColumnStats>,
    ).forEach(([column, stats]) => {
      if (stats.unique_ratio && stats.unique_ratio * 100 <= 30) {
        items.push({
          column,
          tab: TAB_TEXT,
          kind: "type",
          tag: t("datasets:label.insightTagTypeSuggestion"),
          message: t("datasets:label.insightLowUniqueness", {
            value: (stats.unique_ratio * 100).toFixed(1),
          }),
        });
      }
    });
    return items;
  }, [numericStats, textStats, t]);

  const handleOpen = useCallback(
    (insight: Insight) => {
      const card = document.querySelector<HTMLElement>(
        `[data-column-card="${insight.column}"]`,
      );
      setDatasetTab(insight.tab);
      if (!card) {
        setScrollToColumn(insight.column);
        return;
      }
      card.scrollIntoView({ behavior: "smooth", block: "center" });
      card.style.transition = "box-shadow 0.3s";
      card.style.boxShadow = `0 0 0 2px ${tone}`;
      setTimeout(() => {
        card.style.boxShadow = "";
      }, 2000);
    },
    [setDatasetTab, setScrollToColumn, tone],
  );

  return (
    <Box component="section" sx={{ pt: 3.5, pb: 4 }}>
      <SectionHeader
        label={t("datasets:label.columnInsights")}
        count={insights.length}
        tone={tone}
      />
      {insights.length === 0 ? (
        <Box
          role="status"
          sx={{
            mx: 4,
            mt: 2,
            px: 4,
            py: 5,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 2,
            textAlign: "center",
            border: `1px dashed ${theme.palette.ui.borderMed}`,
            borderRadius: `${theme.layout.radius.surface}px`,
          }}
        >
          <Box sx={iconTileSx(theme, theme.palette.success.main, 32)}>
            <LightbulbOutlinedIcon sx={{ fontSize: 17 }} />
          </Box>
          <Typography
            variant="subtitle2"
            sx={{ color: "text.secondary", lineHeight: 1.5 }}
          >
            {t("datasets:label.insightEmptyMessage")}
          </Typography>
        </Box>
      ) : (
        <Box
          component="ul"
          sx={{
            listStyle: "none",
            m: 0,
            px: 4,
            pt: 2,
            display: "flex",
            flexDirection: "column",
            gap: 2,
          }}
        >
          {insights.map((insight) => {
            const Icon = KIND_ICONS[insight.kind];
            return (
              <Box component="li" key={`${insight.column}-${insight.kind}`}>
                <ButtonBase
                  focusRipple
                  onClick={() => handleOpen(insight)}
                  sx={{
                    width: "100%",
                    display: "flex",
                    alignItems: "flex-start",
                    gap: 2.5,
                    p: 3,
                    textAlign: "left",
                    borderRadius: `${theme.layout.radius.surface}px`,
                    border: `1px solid ${theme.palette.ui.borderMed}`,
                    bgcolor: "background.paper",
                    transition: `border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}, background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
                    "&:hover": {
                      borderColor: alpha(tone, 0.6),
                      bgcolor: alpha(tone, 0.04),
                    },
                    "&.Mui-focusVisible": {
                      outline: `2px solid ${theme.palette.primary.main}`,
                      outlineOffset: 2,
                    },
                  }}
                >
                  <Box sx={iconTileSx(theme, tone, 28)}>
                    <Icon sx={{ fontSize: 16 }} />
                  </Box>
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Box
                      sx={{
                        display: "flex",
                        alignItems: "center",
                        gap: 1.5,
                        flexWrap: "wrap",
                      }}
                    >
                      <Typography
                        variant="subtitle2"
                        noWrap
                        sx={{
                          fontWeight: 600,
                          minWidth: 0,
                          maxWidth: "100%",
                        }}
                      >
                        {insight.column}
                      </Typography>
                      <Box
                        component="span"
                        sx={{
                          display: "inline-flex",
                          alignItems: "center",
                          height: 20,
                          px: 2,
                          borderRadius: `${theme.layout.radius.pill}px`,
                          fontSize: "body2.fontSize",
                          fontWeight: 600,
                          color: tone,
                          bgcolor: alpha(tone, 0.12),
                        }}
                      >
                        {insight.tag}
                      </Box>
                    </Box>
                    <Typography
                      variant="subtitle2"
                      sx={{
                        mt: 1,
                        lineHeight: 1.5,
                        color: "text.secondary",
                      }}
                    >
                      {insight.message}
                    </Typography>
                  </Box>
                </ButtonBase>
              </Box>
            );
          })}
        </Box>
      )}
    </Box>
  );
}
