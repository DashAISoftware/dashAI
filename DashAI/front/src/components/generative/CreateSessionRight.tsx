import { Box, Typography } from "@mui/material";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import { useTranslation } from "react-i18next";
import type { FormikProps } from "formik";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import ComponentDetailsPanel from "../custom/ComponentDetailsPanel";
import ParamsFields from "./ParamsFields";
import { useCreateSession } from "./CreateSessionCenter";

export default function CreateSessionRight() {
  const { t } = useTranslation(["generative", "common"]);
  const { step, selectedModel, formik, processedProperties } =
    useCreateSession();

  if (step === 0) {
    return (
      <Box
        data-tour="component-details-panel"
        sx={{
          height: "100%",
          display: "flex",
          flexDirection: "column",
          "& a": { overflowWrap: "anywhere" },
        }}
      >
        <ComponentDetailsPanel
          component={selectedModel}
          categoryKey="task_display_name"
        />
      </Box>
    );
  }

  const empty = Object.keys(processedProperties).length === 0;

  return (
    <SideBar data-tour="model-parameters">
      <RightBarHeader
        title={t("common:modelParameters")}
        Icon={TuneRoundedIcon}
      />
      {empty ? (
        <Box
          sx={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            p: 6,
          }}
        >
          <Typography variant="body2" color="text.secondary" textAlign="center">
            {t("generative:label.modelHasNoParameters")}
          </Typography>
        </Box>
      ) : (
        <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", pb: 6 }}>
          <ParamsFields
            properties={processedProperties}
            formik={formik as unknown as FormikProps<Record<string, unknown>>}
          />
        </Box>
      )}
    </SideBar>
  );
}
