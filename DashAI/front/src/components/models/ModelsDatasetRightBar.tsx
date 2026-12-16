import type { ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import ColumnInsightsView from "../notebooks/dataset/ColumnInsights";
import LoadingText from "../shared/LoadingText";
import RightBarEmpty from "../threeSectionLayout/panelContainers/RightBarEmpty";

const ColumnInsights = ColumnInsightsView as unknown as ComponentType<{
  numericStats?: unknown;
  textStats?: unknown;
  onNavigateTab?: (tab: number) => void;
}>;

interface ModelsDatasetRightBarProps {
  datasetInfo?: { numeric_stats?: unknown; text_stats?: unknown } | null;
  missing?: boolean;
  onNavigateTab?: (tab: number) => void;
}

export default function ModelsDatasetRightBar({
  datasetInfo,
  missing = false,
  onNavigateTab,
}: ModelsDatasetRightBarProps) {
  const { t } = useTranslation(["models", "common"]);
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
        <RightBarHeader
          title={t("models:guide.datasetTitle")}
          Icon={InsightsOutlinedIcon}
        />
        {datasetInfo ? (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
            <ColumnInsights
              numericStats={datasetInfo.numeric_stats}
              textStats={datasetInfo.text_stats}
              onNavigateTab={onNavigateTab}
            />
          </Box>
        ) : missing ? (
          <RightBarEmpty>{t("common:datasetNotFound")}</RightBarEmpty>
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
            <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
              <LoadingText>{t("common:loading")}</LoadingText>
            </Typography>
          </Box>
        )}
      </Box>
    </SideBar>
  );
}
