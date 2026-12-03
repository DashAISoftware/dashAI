import { Box } from "@mui/material";
import { useTranslation } from "react-i18next";
import { StepChip } from "../../notebooks/tool/ConfigureToolModal";

interface SessionStepsProps {
  steps: { key: string; label: string }[];
  current: number;
}

export default function SessionSteps({ steps, current }: SessionStepsProps) {
  const { t } = useTranslation(["models"]);
  return (
    <Box
      component="ol"
      aria-label={t("models:sessionConfig.steps")}
      sx={{
        listStyle: "none",
        m: 0,
        p: 0,
        display: "flex",
        flexWrap: "wrap",
        alignItems: "center",
        gap: 1,
      }}
    >
      {steps.map((step, index) => (
        <StepChip
          key={step.key}
          index={index + 1}
          label={step.label}
          active={index === current}
          done={index < current}
        />
      ))}
    </Box>
  );
}
