import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type Dispatch,
  type SetStateAction,
} from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import {
  createGlobalExplainer as createGlobalExplainerJs,
  createLocalExplainer as createLocalExplainerJs,
} from "../../api/explainer";
import { enqueueExplainerJob as enqueueExplainerJobJs } from "../../api/job";
import { startJobPolling as startJobPollingJs } from "../../utils/jobPoller";
import { TIMESTAMP_KEYS } from "../../constants/timestamp";
import { useTimestamp as useTimestampJs } from "../../hooks/useTimestamp";
import ConfigureExplainerStepView from "./ConfigureExplainerStep";
import SelectDatasetStepView from "./SelectDatasetStep";
import SetNameAndExplainerStepView from "./SetNameAndExplainerStep";
import ModelFormDialog from "../models/session/ModelFormDialog";
import type { SessionModel } from "../models/session/runTypes";
import redactPaths from "../../utils/redactPaths";

type Scope = "global" | "local";

interface ExplainerDraft {
  run_id: number | string | undefined;
  explainer_name: string | null;
  name?: string;
  scope?: {
    mode: string;
    split?: string;
    percentage?: number;
    shuffle?: boolean;
  };
  dataset_id?: number | null;
  parameters: Record<string, unknown> | null;
  fit_parameters?: Record<string, unknown> | null;
  manual_input?: unknown;
}

interface StepProps {
  newExpl: ExplainerDraft;
  setNewExpl: Dispatch<SetStateAction<ExplainerDraft>>;
  setNextEnabled: (enabled: boolean) => void;
  [key: string]: unknown;
}

interface JobResult {
  status?: string;
  error_msg?: string;
  error?: string;
}

const ConfigureExplainerStep =
  ConfigureExplainerStepView as unknown as ComponentType<StepProps>;
const SelectDatasetStep =
  SelectDatasetStepView as unknown as ComponentType<StepProps>;
const SetNameAndExplainerStep =
  SetNameAndExplainerStepView as unknown as ComponentType<StepProps>;

const createGlobalExplainer = createGlobalExplainerJs as unknown as (
  runId: ExplainerDraft["run_id"],
  explainerName: string | null,
  parameters: ExplainerDraft["parameters"],
) => Promise<{ id: number }>;
const createLocalExplainer = createLocalExplainerJs as unknown as (
  runId: ExplainerDraft["run_id"],
  explainerName: string | null,
  datasetId: ExplainerDraft["dataset_id"],
  parameters: ExplainerDraft["parameters"],
  fitParameters: ExplainerDraft["fit_parameters"],
  scope: ExplainerDraft["scope"],
) => Promise<{ id: number }>;
const enqueueExplainerJob = enqueueExplainerJobJs as unknown as (
  explainerId: number,
  scope: Scope,
  manualInput?: unknown,
) => Promise<{ id?: string } | undefined>;
const startJobPolling = startJobPollingJs as unknown as (
  jobId: string,
  onSuccess: () => void,
  onFailure: (result: JobResult) => void,
) => void;
const useTimestamp = useTimestampJs as unknown as (options: {
  eventName: string | null;
}) => { handleClick: () => void };

const SNACKBAR_AUTO_HIDE_MS = 5000;

interface InlineExplainerCreatorProps {
  open: boolean;
  scope: Scope;
  explainerConfig: {
    runId?: number | string;
    runName?: string;
    taskName?: string;
    modelName?: string;
  };
  preselectedExplainer?: string | null;
  explainerComponent?: SessionModel | null;
  onCreated?: () => void;
  onCancel: () => void;
}

export default function InlineExplainerCreator({
  open,
  scope,
  explainerConfig,
  preselectedExplainer = null,
  explainerComponent = null,
  onCreated,
  onCancel,
}: InlineExplainerCreatorProps) {
  const { enqueueSnackbar, closeSnackbar } = useSnackbar();
  const { t } = useTranslation(["explainers", "common"]);
  const formSubmitRef = useRef(null);

  const { runId, runName, taskName, modelName } = explainerConfig;
  const isLocal = scope === "local";
  const hasPreselected = Boolean(preselectedExplainer);

  const defaultNewExplainer = useMemo<ExplainerDraft>(
    () =>
      isLocal
        ? {
            run_id: runId,
            explainer_name: preselectedExplainer ?? null,
            scope: {
              mode: "split",
              split: "test",
              percentage: 20,
              shuffle: false,
            },
            dataset_id: null,
            parameters: null,
            fit_parameters: null,
            manual_input: null,
          }
        : {
            run_id: runId,
            explainer_name: preselectedExplainer ?? null,
            parameters: null,
          },
    [isLocal, runId, preselectedExplainer],
  );

  const steps = useMemo(() => {
    const labels: string[] = [];
    if (!hasPreselected) labels.push(t("explainers:label.selectExplainer"));
    if (isLocal) labels.push(t("explainers:label.selectDataset"));
    labels.push(t("explainers:label.configureExplainerParameters"));
    return labels;
  }, [isLocal, hasPreselected, t]);

  const datasetStepIndex = hasPreselected ? 0 : 1;
  const configureStepIndex = (hasPreselected ? 0 : 1) + (isLocal ? 1 : 0);

  const [activeStep, setActiveStep] = useState(0);
  const [nextEnabled, setNextEnabled] = useState(false);
  const [newExpl, setNewExpl] = useState<ExplainerDraft>(defaultNewExplainer);
  const [isLoading, setIsLoading] = useState(false);
  const isLastStep = activeStep === steps.length - 1;

  const { handleClick: recordSubmit } = useTimestamp({
    eventName: isLocal
      ? TIMESTAMP_KEYS.explainer.submitLocal
      : TIMESTAMP_KEYS.explainer.submitGlobal,
  });

  const resetState = () => {
    setActiveStep(0);
    setNewExpl(defaultNewExplainer);
    setNextEnabled(false);
  };

  useEffect(() => {
    if (!open) resetState();
  }, [open]);

  const runExplainerJob = async (explainerId: number) => {
    try {
      const manualInput =
        isLocal && newExpl.scope?.mode === "manual"
          ? newExpl.manual_input
          : undefined;
      const response = await enqueueExplainerJob(
        explainerId,
        scope,
        manualInput,
      );
      const queuedKey = enqueueSnackbar(
        t(
          isLocal
            ? "explainers:message.localExplainerJobCreated"
            : "explainers:message.globalExplainerJobCreated",
        ),
        { variant: "success", autoHideDuration: SNACKBAR_AUTO_HIDE_MS },
      );

      if (response?.id) {
        startJobPolling(
          response.id,
          () => {
            closeSnackbar(queuedKey);
            enqueueSnackbar(
              t("explainers:message.explainerJobCompleted", {
                name:
                  newExpl.name ||
                  explainerComponent?.display_name ||
                  newExpl.explainer_name ||
                  preselectedExplainer,
              }),
              { variant: "success", autoHideDuration: SNACKBAR_AUTO_HIDE_MS },
            );
            onCreated?.();
          },
          (result) => {
            closeSnackbar(queuedKey);
            if (result?.status === "cancelled") {
              enqueueSnackbar(t("common:jobQueue.jobCancelled"), {
                variant: "info",
                autoHideDuration: SNACKBAR_AUTO_HIDE_MS,
              });
            } else {
              console.error(`${scope} explainer job failed:`, result);
              enqueueSnackbar(
                t(
                  isLocal
                    ? "explainers:error.localExplainerJobFailed"
                    : "explainers:error.globalExplainerJobFailed",
                  {
                    error:
                      redactPaths(result?.error_msg || result?.error || "") ||
                      t("common:unknownError"),
                  },
                ),
                { variant: "error" },
              );
            }
            onCreated?.();
          },
        );
      }
      return response;
    } catch (error) {
      enqueueSnackbar(
        t(
          isLocal
            ? "explainers:error.localExplainerJobEnqueueError"
            : "explainers:error.globalExplainerJobEnqueueError",
        ),
        { variant: "error" },
      );
      console.error("Error details:", error);
      throw error;
    }
  };

  const uploadNewExplainer = async () => {
    let created = false;
    try {
      setIsLoading(true);
      const response = isLocal
        ? await createLocalExplainer(
            newExpl.run_id,
            newExpl.explainer_name,
            newExpl.dataset_id,
            newExpl.parameters,
            newExpl.fit_parameters,
            newExpl.scope,
          )
        : await createGlobalExplainer(
            newExpl.run_id,
            newExpl.explainer_name,
            newExpl.parameters,
          );
      created = true;
      await runExplainerJob(response.id);
      onCreated?.();
      return true;
    } catch (error) {
      if (!created)
        enqueueSnackbar(
          t(
            isLocal
              ? "explainers:error.localExplainerCreationError"
              : "explainers:error.globalExplainerCreationError",
          ),
          { variant: "error" },
        );
      console.error("Error details:", error);
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  const handleBack = () => {
    setActiveStep((prev) => prev - 1);
    setNextEnabled(true);
  };

  const handleNext = async () => {
    if (!isLastStep) {
      setActiveStep((prev) => prev + 1);
      setNextEnabled(false);
      return;
    }
    recordSubmit();
    const isSuccess = await uploadNewExplainer();
    if (isSuccess) {
      resetState();
      onCancel();
    }
  };

  const scopeTitle = t(
    isLocal
      ? "explainers:label.newLocalExplainer"
      : "explainers:label.newGlobalExplainer",
  );
  const explainerLabel =
    explainerComponent?.display_name || preselectedExplainer || null;

  return (
    <ModelFormDialog
      open={open}
      onClose={onCancel}
      busy={isLoading}
      maxWidth="lg"
      title={explainerLabel ?? scopeTitle}
      subtitle={scopeTitle}
      context={runName}
      model={explainerComponent}
      steps={steps}
      activeStep={activeStep}
      onBack={activeStep > 0 ? handleBack : undefined}
      primaryLabel={isLastStep ? t("common:save") : t("common:next")}
      showNextArrow={!isLastStep}
      onPrimary={handleNext}
      primaryDisabled={!nextEnabled}
    >
      {!hasPreselected && activeStep === 0 && (
        <SetNameAndExplainerStep
          newExpl={newExpl}
          setNewExpl={setNewExpl}
          setNextEnabled={setNextEnabled}
          scope={isLocal ? "Local" : "Global"}
          taskName={taskName}
          modelName={modelName}
        />
      )}
      {isLocal && activeStep === datasetStepIndex && (
        <SelectDatasetStep
          newExpl={newExpl}
          setNewExpl={setNewExpl}
          setNextEnabled={setNextEnabled}
        />
      )}
      {activeStep === configureStepIndex && (
        <ConfigureExplainerStep
          newExpl={newExpl}
          setNewExpl={setNewExpl}
          setNextEnabled={setNextEnabled}
          formSubmitRef={formSubmitRef}
          scope={isLocal ? "Local" : "global"}
        />
      )}
    </ModelFormDialog>
  );
}
