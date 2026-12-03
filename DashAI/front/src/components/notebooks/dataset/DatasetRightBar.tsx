import type { ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import { useTranslation } from "react-i18next";
import SideBar from "../../threeSectionLayout/panelContainers/SideBar";
import ColumnInsightsView from "./ColumnInsights";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";

interface InsightsProps {
  numericStats?: Record<string, unknown>;
  textStats?: Record<string, unknown>;
}

const ColumnInsights =
  ColumnInsightsView as unknown as ComponentType<InsightsProps>;

interface DataContextSlice {
  datasetInfo?: {
    numeric_stats?: Record<string, unknown>;
    text_stats?: Record<string, unknown>;
  } | null;
}

export default function DatasetRightBar() {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const { datasetInfo } = (useDatasetsAndNotebooks() ??
    {}) as unknown as DataContextSlice;

  return (
    <SideBar>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 2,
            px: 4.5,
            py: 4,
            flexShrink: 0,
            borderBottom: `1px solid ${theme.palette.divider}`,
          }}
        >
          <InsightsOutlinedIcon
            sx={{ fontSize: 19, color: "text.secondary" }}
          />
          <Typography component="h2" sx={{ fontSize: 15, fontWeight: 600 }}>
            {t("datasets:label.analysisTools")}
          </Typography>
        </Box>
        {datasetInfo ? (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
            <ColumnInsights
              numericStats={datasetInfo.numeric_stats}
              textStats={datasetInfo.text_stats}
            />
          </Box>
        ) : (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              p: 6,
            }}
          >
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ textAlign: "center" }}
            >
              {t("datasets:label.selectNotebookToAccessAnalysisTools")}
            </Typography>
          </Box>
        )}
      </Box>
    </SideBar>
  );
}
