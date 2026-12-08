import React, { useEffect } from "react";
import { Box } from "@mui/material";
import FormSchemaWithSelectedModel from "../../shared/FormSchemaWithSelectedModel";
import FormSchemaContainer from "../../shared/FormSchemaContainer";
import { useTourContext } from "../../tour/TourProvider";
import { useTranslation } from "react-i18next";
import { InfoHeading } from "../../models/session/InfoSheet";

export default function ParameterStepExplorer({
  explorer,
  initialParams,
  handleSaveExplorer,
  setStep,
  hideButtons = false,
}) {
  const tourContext = useTourContext();
  const { t } = useTranslation(["datasets"]);

  const handleSave = async (params) => {
    await handleSaveExplorer(params);
    if (tourContext && tourContext.run) {
      setTimeout(() => {
        tourContext.nextStep();
      }, 500);
    }
  };

  useEffect(() => {
    if (tourContext?.run) {
      // Advance tour once this component is mounted and visible
      const timeout = setTimeout(() => {
        tourContext.nextStep();
        const button = document.querySelector(
          '[data-tour="create-explorer-button"]',
        );
        if (button) {
          button.scrollIntoView({
            behavior: "smooth",
            block: "center",
            inline: "nearest",
          });
        }
      }, 300);

      return () => clearTimeout(timeout);
    }
  }, []);

  return (
    <Box
      sx={{
        flex: 1,
        minHeight: 0,
        display: "flex",
        flexDirection: "column",
      }}
      data-tour="explorer-parameters"
    >
      <InfoHeading>{t("datasets:label.configureParameters")}</InfoHeading>
      <FormSchemaContainer>
        <FormSchemaWithSelectedModel
          onFormSubmit={handleSave}
          modelToConfigure={explorer}
          initialValues={initialParams}
          onCancel={() => setStep(0)}
          saveButtonText={t("datasets:button.createExplorer")}
          hideButtons={hideButtons}
          columns={2}
        />
      </FormSchemaContainer>
    </Box>
  );
}
