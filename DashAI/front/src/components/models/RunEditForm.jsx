import React, { useMemo } from "react";
import { useStrategyKind } from "../../hooks/useStrategyKind";
import { STRATEGY_KINDS } from "../../utils/splitsPayload";
import PropTypes from "prop-types";
import { Box, TextField } from "@mui/material";
import { useTranslation } from "react-i18next";
import FormSchemaWithSelectedModel from "../shared/FormSchemaWithSelectedModel";
import FormSchemaContainer from "../shared/FormSchemaContainer";
import NestedCVSelector from "./modelSession/NestedCVSelector";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import OptimizerStep from "./session/OptimizerStep";
import { InfoHeading } from "./session/InfoSheet";
import { useModels } from "./ModelsContext";

/**
 * The actual "edit a run's parameters" form body, split into the same two
 * steps as AddModelDialog: step 0 is the run name and model parameters,
 * step 1 (only reachable when a parameter is marked for optimization) is
 * the goal metric, optimizer, and its parameters. Rendered inside the
 * "Edit Run" dialog (RunEditDialog), which owns the step/Stepper and the
 * Back/Next/Save actions.
 */
export default function RunEditForm({
  run,
  activeStep,
  taskName,
  editedName,
  setEditedName,
  formInitialParameters,
  formKey,
  setModelParametersError,
  handleParametersChange,
  editedOptimizer,
  formInitialOptimizerParams,
  setOptimizerParametersError,
  setEditedOptimizerParams,
  handleOptimizerParamsChange,
  handleOptimizerSelected,
  editedGoalMetric,
  setEditedGoalMetric,
  editedUseNestedCV,
  setEditedUseNestedCV,
  editedInnerConfig,
  setEditedInnerConfig,
}) {
  const { t } = useTranslation(["models", "common"]);
  const { selectedSession: session, datasetRowCount } = useModels();

  // Nested cross-validation only applies to a folded strategy, which the
  // backend reports rather than the strategy name implying it.
  const isCrossValidation =
    useStrategyKind(session?.evaluation_strategy) === STRATEGY_KINDS.CV;

  const outerSplit = useMemo(() => {
    return session?.splits ? JSON.parse(session.splits) : null;
  }, [session?.splits]);

  // The outer folds are built over the rows left after the carve, so an
  // inner fold cannot draw from the reserved ones.
  const maxInnerFolds = Math.floor(
    (datasetRowCount * (1 - (Number(outerSplit?.test_size) || 0))) /
      outerSplit?.n_splits,
  );

  if (activeStep === 1) {
    return (
      <OptimizerStep
        taskName={taskName}
        goalMetric={editedGoalMetric}
        onGoalMetricChange={setEditedGoalMetric}
        optimizer={editedOptimizer}
        onOptimizerChange={handleOptimizerSelected}
        nested={
          isCrossValidation ? (
            <NestedCVSelector
              useNestedCV={editedUseNestedCV}
              onChange={setEditedUseNestedCV}
              innerConfig={editedInnerConfig}
              onInnerConfigChange={setEditedInnerConfig}
              outerSplit={outerSplit}
              maxInnerFolds={maxInnerFolds}
            />
          ) : null
        }
        paramsForm={
          editedOptimizer ? (
            <FormSchemaContainer key={`${editedOptimizer}-${formKey}`}>
              <FormSchemaWithSelectedModel
                modelToConfigure={editedOptimizer}
                initialValues={formInitialOptimizerParams}
                onFormSubmit={(values) => setEditedOptimizerParams(values)}
                onValuesChange={handleOptimizerParamsChange}
                onErrorChange={setOptimizerParametersError}
                onCancel={() => {}}
                hideButtons
                columns={2}
              />
            </FormSchemaContainer>
          ) : null
        }
      />
    );
  }

  return (
    <>
      <FormSchemaFieldCard label={`${t("models:label.runName")} *`}>
        <TextField
          value={editedName}
          onChange={(e) => setEditedName(e.target.value)}
          fullWidth
          required
          size="small"
          slotProps={{ htmlInput: { "aria-label": t("models:label.runName") } }}
        />
      </FormSchemaFieldCard>

      {run.model_name && (
        <Box component="section" sx={{ mt: 2 }}>
          <InfoHeading>{t("common:modelParameters")}</InfoHeading>
          <FormSchemaContainer key={formKey}>
            <FormSchemaWithSelectedModel
              modelToConfigure={run.model_name}
              initialValues={formInitialParameters}
              onFormSubmit={handleParametersChange}
              onValuesChange={handleParametersChange}
              onErrorChange={setModelParametersError}
              onCancel={() => {}}
              hideButtons
              columns={2}
            />
          </FormSchemaContainer>
        </Box>
      )}
    </>
  );
}

RunEditForm.propTypes = {
  run: PropTypes.shape({
    model_name: PropTypes.string,
  }).isRequired,
  activeStep: PropTypes.number.isRequired,
  taskName: PropTypes.string,
  editedName: PropTypes.string.isRequired,
  setEditedName: PropTypes.func.isRequired,
  formInitialParameters: PropTypes.object.isRequired,
  formKey: PropTypes.number.isRequired,
  setModelParametersError: PropTypes.func.isRequired,
  handleParametersChange: PropTypes.func.isRequired,
  editedOptimizer: PropTypes.string.isRequired,
  formInitialOptimizerParams: PropTypes.object.isRequired,
  setOptimizerParametersError: PropTypes.func.isRequired,
  setEditedOptimizerParams: PropTypes.func.isRequired,
  handleOptimizerParamsChange: PropTypes.func.isRequired,
  handleOptimizerSelected: PropTypes.func.isRequired,
  editedGoalMetric: PropTypes.string.isRequired,
  setEditedGoalMetric: PropTypes.func.isRequired,
};
