import type { ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import ColumnInsightsView from "../notebooks/dataset/ColumnInsights";
import LoadingText from "../shared/LoadingText";
import Callout from "../shared/Callout";
import RightBarEmpty from "../threeSectionLayout/panelContainers/RightBarEmpty";

const ColumnInsights = ColumnInsightsView as unknown as ComponentType<{
  numericStats?: unknown;
  textStats?: unknown;
  onNavigateTab?: (tab: number) => void;
}>;

export type ModelsDatasetBarState =
  "loading" | "processing" | "failed" | "cancelled" | "missing";

interface ModelsDatasetRightBarProps {
  datasetInfo?: { numeric_stats?: unknown; text_stats?: unknown } | null;
  state?: ModelsDatasetBarState;
  onNavigateTab?: (tab: number) => void;
}

export default function ModelsDatasetRightBar({
  datasetInfo,
  state = "loading",
  onNavigateTab,
}: ModelsDatasetRightBarProps) {
  const { t } = useTranslation(["models", "common", "datasets", "experiments"]);
  const theme = useTheme();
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
        ) : state === "missing" ? (
          <RightBarEmpty>{t("common:datasetNotFound")}</RightBarEmpty>
        ) : (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              p: state === "failed" || state === "cancelled" ? 3 : 6,
            }}
          >
            {state === "failed" ? (
              <Callout
                tone={theme.palette.error.main}
                Icon={ErrorOutlineRoundedIcon}
                title={t("experiments:error.errorFetchingDatasetInfo")}
                sx={{ width: "100%" }}
              />
            ) : state === "cancelled" ? (
              <Callout
                tone={theme.palette.cancelled.text}
                Icon={DoNotDisturbOnOutlinedIcon}
                title={t("common:jobQueue.jobCancelled")}
                sx={{ width: "100%" }}
              />
            ) : (
              <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
                <LoadingText>
                  {state === "processing"
                    ? t("datasets:label.processingTitle")
                    : t("common:loading")}
                </LoadingText>
              </Typography>
            )}
          </Box>
        )}
      </Box>
    </SideBar>
  );
}
