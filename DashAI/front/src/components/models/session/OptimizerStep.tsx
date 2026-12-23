import type { ComponentType, ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import ModelsTableSelectMetricView from "../modelSession/ModelsTableSelectMetric";
import OptimizationTableSelectOptimizerView from "../modelSession/OptimizationTableSelectOptimizer";
import { InfoHeading } from "./InfoSheet";

const ModelsTableSelectMetric =
  ModelsTableSelectMetricView as unknown as ComponentType<{
    taskName?: string;
    metricName: string;
    handleSelectedMetric: (value: string) => void;
    required?: boolean;
    autoSelectDefault?: boolean;
  }>;

const OptimizationTableSelectOptimizer =
  OptimizationTableSelectOptimizerView as unknown as ComponentType<{
    taskName?: string;
    optimizerName: string;
    handleSelectedOptimizer: (value: string) => void;
    required?: boolean;
  }>;

interface OptimizerStepProps {
  taskName?: string;
  goalMetric: string;
  onGoalMetricChange: (value: string) => void;
  optimizer: string;
  onOptimizerChange: (value: string) => void;
  optimizerRequired?: boolean;
  nested?: ReactNode;
  paramsForm?: ReactNode;
}

export default function OptimizerStep({
  taskName,
  goalMetric,
  onGoalMetricChange,
  optimizer,
  onOptimizerChange,
  optimizerRequired = false,
  nested,
  paramsForm,
}: OptimizerStepProps) {
  const { t } = useTranslation(["models"]);
  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
      <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
        {t("models:label.optimizerConfiguration")}
      </Typography>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "minmax(0, 1fr)",
            sm: "repeat(2, minmax(0, 1fr))",
          },
          gap: 3,
        }}
      >
        <FormSchemaFieldCard label={`${t("models:label.goalMetric")} *`}>
          <ModelsTableSelectMetric
            taskName={taskName}
            metricName={goalMetric}
            handleSelectedMetric={onGoalMetricChange}
            required
            autoSelectDefault
          />
        </FormSchemaFieldCard>
        <FormSchemaFieldCard label={`${t("models:label.optimizer")} *`}>
          <OptimizationTableSelectOptimizer
            taskName={taskName}
            optimizerName={optimizer}
            handleSelectedOptimizer={onOptimizerChange}
            required={optimizerRequired}
          />
        </FormSchemaFieldCard>
      </Box>
      {nested}
      {paramsForm && (
        <Box component="section" sx={{ mt: 2 }}>
          <InfoHeading>{t("models:label.optimizerParameters")}</InfoHeading>
          {paramsForm}
        </Box>
      )}
    </Box>
  );
}
