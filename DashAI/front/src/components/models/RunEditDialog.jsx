import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";
import { Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useTranslation } from "react-i18next";
import RetrainConfirmDialog from "./RetrainConfirmDialog";
import RunEditForm from "./RunEditForm";
import useRunEditForm from "../../hooks/useRunEditForm";
import { useModels } from "./ModelsContext";
import Callout from "../shared/Callout";
import ModelFormDialog from "./session/ModelFormDialog";

/**
 * Editable-parameters dialog for a run — the same form used to configure it
 * before training, pre-filled with its current values. Shared by RunCard's
 * "Editar" button and the compact model card's quick-edit action so both
 * entry points open the exact same modal.
 *
 * Same two-step Stepper pattern as AddModelDialog: a second "Configure
 * Optimizer" step only appears once a parameter is marked for optimization.
 */
export default function RunEditDialog({
  run,
  session,
  existingRuns = [],
  onRefresh,
  open,
  onClose,
}) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common"]);
  const [activeStep, setActiveStep] = useState(0);
  const modelsContext = useModels();
  const modelComponent = (modelsContext?.allModels ?? []).find(
    (component) => component.name === run?.model_name,
  );
  const modelTitle = modelComponent?.display_name || run?.model_name;

  const formProps = useRunEditForm({
    run,
    session,
    existingRuns,
    onRefresh,
    onSaved: onClose,
    enabled: open,
  });

  const {
    canSave,
    hasOptimizableParams,
    validateBasics,
    operationsCount,
    isSaving,
    saveConfirmOpen,
    setSaveConfirmOpen,
    doSave,
    handleSaveEdit,
  } = formProps;

  // Always start on the first step when the dialog (re)opens.
  useEffect(() => {
    if (open) setActiveStep(0);
  }, [open]);

  const steps = hasOptimizableParams
    ? [t("models:label.configureModel"), t("models:label.configureOptimizer")]
    : [t("models:label.configureModel")];
  const isLastStep = activeStep === steps.length - 1;

  const handleNext = () => {
    if (!validateBasics()) return;
    formProps.seedOptimizerForm();
    setActiveStep(1);
  };

  const handleBack = () => {
    if (activeStep > 0) {
      formProps.seedModelForm();
      setActiveStep(activeStep - 1);
    }
  };

  const handlePrimaryAction = () => {
    if (isLastStep) {
      handleSaveEdit();
    } else {
      handleNext();
    }
  };

  return (
    <>
      <ModelFormDialog
        open={open}
        onClose={onClose}
        busy={isSaving}
        title={modelTitle || t("models:label.editRun")}
        subtitle={t("models:label.editRun")}
        context={run?.name}
        model={modelComponent}
        steps={steps}
        activeStep={activeStep}
        notice={
          <Callout
            tone={theme.palette.warning.main}
            Icon={WarningAmberRoundedIcon}
            title={t("models:session.editResets")}
          >
            <Typography
              variant="subtitle2"
              sx={{ mt: 0.5, color: "text.secondary" }}
            >
              {t("models:message.editingParametersWarning")}
            </Typography>
          </Callout>
        }
        onBack={activeStep > 0 ? handleBack : undefined}
        primaryLabel={isLastStep ? t("common:save") : t("common:next")}
        showNextArrow={!isLastStep}
        onPrimary={handlePrimaryAction}
        primaryDisabled={
          (activeStep === 0 && formProps.modelParametersError) ||
          (activeStep === 1 && formProps.optimizerParametersError) ||
          (isLastStep ? !canSave : !formProps.editedName.trim())
        }
      >
        <RunEditForm run={run} activeStep={activeStep} {...formProps} />
      </ModelFormDialog>

      <RetrainConfirmDialog
        mode="save"
        open={saveConfirmOpen}
        onClose={() => setSaveConfirmOpen(false)}
        onConfirm={doSave}
        run={run}
        operationsCount={operationsCount}
      />
    </>
  );
}

RunEditDialog.propTypes = {
  run: PropTypes.shape({
    id: PropTypes.number,
    name: PropTypes.string,
    model_name: PropTypes.string,
    parameters: PropTypes.object,
    optimizer_name: PropTypes.string,
    optimizer_parameters: PropTypes.object,
    goal_metric: PropTypes.string,
  }).isRequired,
  session: PropTypes.shape({
    task_name: PropTypes.string,
  }),
  existingRuns: PropTypes.array,
  onRefresh: PropTypes.func,
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
};
