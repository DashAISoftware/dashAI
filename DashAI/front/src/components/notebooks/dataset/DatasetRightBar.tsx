import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import { useTranslation } from "react-i18next";
import SideBar from "../../threeSectionLayout/panelContainers/SideBar";
import RightBarEmpty from "../../threeSectionLayout/panelContainers/RightBarEmpty";
import RightBarHeader from "../../threeSectionLayout/panelContainers/RightBarHeader";
import ColumnInsights from "./ColumnInsights";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";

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
        <RightBarHeader
          title={t("datasets:label.analysisTools")}
          Icon={InsightsOutlinedIcon}
        />
        {datasetInfo ? (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
            <ColumnInsights
              numericStats={datasetInfo.numeric_stats}
              textStats={datasetInfo.text_stats}
            />
          </Box>
        ) : (
          <RightBarEmpty>
            {t("datasets:label.selectNotebookToAccessAnalysisTools")}
          </RightBarEmpty>
        )}
      </Box>
    </SideBar>
  );
}
