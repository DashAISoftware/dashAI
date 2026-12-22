import { useState, useMemo, useEffect, useRef } from "react";
import PropTypes from "prop-types";
import { Box, Typography, CircularProgress } from "@mui/material";
import { useSnackbar } from "notistack";
import { useFormik } from "formik";
import { useTourContext } from "../tour/TourProvider";
import SetNameAndDatasetStep from "./SetNameAndDatasetStep";
import PrepareDatasetStep from "./modelSession/PrepareDatasetStep";
import BaseColumnsStep from "./modelSession/BaseColumnsStep";
import PreprocessingStep from "./modelSession/PreprocessingStep";
import SelectColumnsStep from "./modelSession/SelectColumnsStep";
import DatasetAutocomplete from "../notebooks/notebookCreation/DatasetAutocomplete";
import { createModelSession } from "../../api/modelSession";
import { forceRefreshNow } from "../../utils/jobPoller";
import { getComponents } from "../../api/component";
import {
  getDatasetInfo as getDatasetInfoRequest,
  getDatasetTypes as getDatasetTypesRequest,
} from "../../api/datasets";
import {
  generateSequentialName,
  getNextAvailableName,
} from "../../utils/nameGenerator";
import { useTranslation } from "react-i18next";
import { useModels } from "./ModelsContext";
import StepperNavigationFooter from "../shared/StepperNavigationFooter";
import { metricsByPartition } from "../../utils/splitsPayload";
import { safeSessionStorage } from "../../utils/storage";

const STEP_PREPARE_DATASET = "prepareDataset";
const STEP_BASE_COLUMNS = "baseColumns";
const STEP_PREPROCESSING = "preprocessing";
const STEP_SELECT_COLUMNS = "selectColumns";

function CreateSessionSteps({
  backHome,
  selectedTask,
  datasets,
  handleSessionCreated,
  existingSessions = [],
  preselectedDatasetId = null,
}) {
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["models", "common"]);
  const tourContext = useTourContext();
  const hasAdvancedTourRef = useRef(false);
  const { setSessionRightContent } = useModels();

  const [selectedDataset, setSelectedDataset] = useState(
    preselectedDatasetId
      ? datasets.find((d) => d.id === preselectedDatasetId) || null
      : null,
  );

  // Which evaluation strategy the session uses. Left empty until the task's
  // strategies load, since which ones exist depends on the task.
  const [evaluationStrategy, setEvaluationStrategy] = useState(null);

  const [newExp, setNewExp] = useState({
    name: "",
    dataset: null,
    task_name: selectedTask?.name || "",
    train_metrics: [],
    validation_metrics: [],
    test_metrics: [],
    evaluation_strategy: "",
    // The options of the strategy, as its form reported them; null until
    // the form is touched, which leaves the strategy's defaults.
    strategy_params: null,
    splits: {},
    runs: [],
    applyPreprocessing: false,
    // Role name to the original columns given to it (see BaseColumnsStep);
    // only used when applyPreprocessing is on.
    column_roles_stage1: {},
    preprocessing: [],
    // Role name to the column refs of its final columns (see
    // SelectColumnsStep): what the session is created with.
    column_roles: {},
  });

  const [nextEnabled, setNextEnabled] = useState(false);
  const [currentStep, setCurrentStep] = useState(STEP_PREPARE_DATASET);

  const [datasetInfo, setDatasetInfo] = useState({});
  const [datasetTypes, setDatasetTypes] = useState({});
  const [infoLoading, setInfoLoading] = useState(false);

  useEffect(() => {
    if (!selectedDataset?.id) {
      setDatasetInfo({});
      setDatasetTypes({});
      return;
    }
    let cancelled = false;
    setInfoLoading(true);
    (async () => {
      try {
        const [fetchedInfo, fetchedTypes] = await Promise.all([
          getDatasetInfoRequest(selectedDataset.id),
          getDatasetTypesRequest(selectedDataset.id),
        ]);
        if (cancelled) return;
        setDatasetInfo(fetchedInfo);
        setDatasetTypes(fetchedTypes);
      } catch (error) {
        if (!cancelled) {
          enqueueSnackbar(t("experiments:error.errorFetchingDatasetInfo"));
          console.error("Error fetching dataset info:", error);
        }
      } finally {
        if (!cancelled) setInfoLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selectedDataset?.id]);

  const steps = useMemo(
    () => [
      STEP_PREPARE_DATASET,
      // With preprocessing, the output and candidate columns come first, so
      // the chain is built knowing what it is for and never touches the
      // output.
      ...(newExp.applyPreprocessing
        ? [STEP_BASE_COLUMNS, STEP_PREPROCESSING]
        : []),
      STEP_SELECT_COLUMNS,
    ],
    [newExp.applyPreprocessing],
  );
  const currentStepIndex = Math.max(0, steps.indexOf(currentStep));
  const isFirstStep = currentStepIndex === 0;
  const isLastStep = currentStepIndex === steps.length - 1;

  const handleDatasetChange = (newDataset) => {
    setSelectedDataset(newDataset);
    setNextEnabled(false);
    setNewExp((prev) => ({
      ...prev,
      dataset: newDataset,
      column_roles_stage1: {},
      column_roles: {},
      splits: {},
    }));
  };

  useEffect(() => {
    if (
      !tourContext?.run ||
      tourContext.stepIndex !== 5 ||
      !selectedDataset ||
      hasAdvancedTourRef.current
    ) {
      return;
    }
    hasAdvancedTourRef.current = true;
    const waitForElement = () => {
      const element = document.querySelector(
        '[data-tour="models-validation-alert"]',
      );
      if (element) {
        tourContext.nextStep();
      } else {
        setTimeout(waitForElement, 100);
      }
    };
    setTimeout(waitForElement, 200);
  }, [tourContext?.run, tourContext?.stepIndex, selectedDataset]);

  const { defaultName } = useMemo(() => {
    if (!selectedTask) {
      return { defaultName: "" };
    }

    const taskDisplayName =
      selectedTask.display_name ||
      selectedTask.metadata?.display_name ||
      selectedTask.name
        .replace("Task", "")
        .replace(/([A-Z])/g, " $1")
        .trim();

    return generateSequentialName({
      base: `${t("common:session")}_${taskDisplayName}`,
      items: existingSessions,
      filter: (session) => session.task_name === selectedTask.name,
    });
  }, [selectedTask, existingSessions, t]);

  const formik = useFormik({
    initialValues: {
      name: "",
    },
    enableReinitialize: true,
    onSubmit: async (values) => {
      await createSession(values.name.trim());
    },
  });

  useEffect(() => {
    if (selectedTask && defaultName && !formik.values.name.trim()) {
      formik.setFieldValue("name", defaultName);
    }
  }, [selectedTask, defaultName, formik]);

  useEffect(() => {
    if (selectedDataset) return;
    setSessionRightContent(
      <Box
        sx={{
          display: "flex",
          height: "100%",
          justifyContent: "center",
          alignItems: "center",
          p: 4,
        }}
      >
        <Typography variant="body2" color="text.secondary" textAlign="center">
          {t("models:label.selectDatasetFirst")}
        </Typography>
      </Box>,
    );
    return () => setSessionRightContent(null);
  }, [selectedDataset]);

  const isNextEnabled = isFirstStep
    ? formik.values.name.trim().length >= 4 &&
      selectedDataset !== null &&
      nextEnabled
    : nextEnabled;

  const goToStep = (step) => {
    setNextEnabled(false);
    setCurrentStep(step);
  };

  const handleFooterBack = () => {
    if (isFirstStep) {
      backHome();
      return;
    }
    goToStep(steps[currentStepIndex - 1]);
  };

  const handleFooterNext = () => {
    if (isLastStep) {
      formik.handleSubmit();
      return;
    }
    goToStep(steps[currentStepIndex + 1]);
  };

  const createSession = async (sessionName) => {
    try {
      setNextEnabled(false);

      let allMetricNames = [];
      try {
        const metricsData = await getComponents({
          selectTypes: ["Metric"],
          relatedComponent: newExp.task_name,
        });
        allMetricNames = metricsData.map((metric) => metric.name);
      } catch (error) {
        console.warn("Could not fetch metrics:", error);
      }

      // The partitions that receive rows, as the splitter's preview said.
      const metrics = metricsByPartition(
        newExp.splitPartitions,
        allMetricNames,
      );

      // Steps added while the switch was on and then abandoned by turning
      // it off must not be sent: the session would still preprocess.
      const preprocessing = newExp.applyPreprocessing
        ? newExp.preprocessing
        : [];

      // The session is created with its columns by role, as the column
      // step left them.
      const columnRoles = newExp.column_roles;

      let effectiveName = sessionName;
      let response;
      try {
        response = await createModelSession(
          selectedDataset.id,
          selectedTask?.name || newExp.task_name,
          effectiveName,
          columnRoles,
          metrics.train,
          metrics.validation,
          metrics.test,
          newExp.evaluation_strategy,
          JSON.stringify(newExp.splits),
          preprocessing,
          newExp.strategy_params ?? null,
        );
      } catch (createError) {
        if (createError?.response?.status === 409) {
          effectiveName = getNextAvailableName(effectiveName, existingSessions);
          formik.setFieldValue("name", effectiveName);
          response = await createModelSession(
            selectedDataset.id,
            selectedTask?.name || newExp.task_name,
            effectiveName,
            columnRoles,
            metrics.train,
            metrics.validation,
            metrics.test,
            newExp.evaluation_strategy,
            JSON.stringify(newExp.splits),
            preprocessing,
            newExp.strategy_params ?? null,
          );
        } else {
          throw createError;
        }
      }

      // The session's PreprocessingJob (if any) is already enqueued by the
      // time this response comes back — force an immediate poll so the job
      // queue widget picks it up right away instead of waiting for its next
      // 1s tick, which the job can easily finish before (see
      // ConfigureAndUploadDatasetStep.jsx for the same pattern).
      forceRefreshNow();

      enqueueSnackbar(t("models:message.sessionCreatedSuccess"), {
        variant: "success",
      });

      formik.resetForm();

      if (tourContext?.run) {
        tourContext.completeTour();
        safeSessionStorage.setItem("startModelsSessionTour", "true");
      }

      if (handleSessionCreated) {
        handleSessionCreated(response);
      }
    } catch (error) {
      enqueueSnackbar(t("models:error.createSession"), {
        variant: "error",
      });
      console.error("Error creating session:", error);
    }
  };

  const stepTitle = {
    [STEP_PREPARE_DATASET]: t("models:label.prepareDataset"),
    [STEP_BASE_COLUMNS]: t("models:label.baseColumnsTitle"),
    [STEP_PREPROCESSING]: t("models:label.preprocessingOptional"),
    [STEP_SELECT_COLUMNS]: t("models:label.selectColumnsTitle"),
  }[currentStep];

  const stepSubtitle = {
    [STEP_PREPARE_DATASET]: t("models:label.selectDatasetAndPrepare"),
    [STEP_BASE_COLUMNS]: t("models:label.baseColumnsDescription"),
    [STEP_PREPROCESSING]: t("models:label.preprocessingOptionalDescription"),
    // With preprocessing the target was fixed two steps back, so only the
    // features are left to choose.
    [STEP_SELECT_COLUMNS]: newExp.applyPreprocessing
      ? t("models:label.selectColumnsAfterPreprocessingDescription")
      : t("models:label.selectColumnsDescription"),
  }[currentStep];

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
        minHeight: 0,
      }}
    >
      <Box sx={{ mb: 4 }}>
        <Typography variant="h5" component="h1">
          {stepTitle}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {stepSubtitle}
        </Typography>
      </Box>

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          pt: 2,
          display: "flex",
          flexDirection: "column",
          gap: 4,
        }}
      >
        {currentStep === STEP_PREPARE_DATASET && (
          <>
            <SetNameAndDatasetStep formik={formik} />
            <DatasetAutocomplete
              datasets={datasets}
              selectedDataset={selectedDataset}
              setSelectedDataset={handleDatasetChange}
            />
            {selectedDataset && (
              <PrepareDatasetStep
                key={selectedDataset.id}
                newExp={newExp}
                setNewExp={setNewExp}
                setNextEnabled={setNextEnabled}
                evaluationStrategy={evaluationStrategy}
                setEvaluationStrategy={setEvaluationStrategy}
                dataset={selectedDataset}
                datasetInfo={datasetInfo}
                infoLoading={infoLoading}
              />
            )}
          </>
        )}

        {currentStep === STEP_BASE_COLUMNS && selectedDataset && (
          <>
            {infoLoading ? (
              <Box sx={{ display: "flex", justifyContent: "center" }}>
                <CircularProgress />
              </Box>
            ) : (
              <BaseColumnsStep
                newExp={newExp}
                setNewExp={setNewExp}
                setNextEnabled={setNextEnabled}
                datasetInfo={datasetInfo}
                datasetTypes={datasetTypes}
                taskMetadata={selectedTask?.metadata}
              />
            )}
          </>
        )}

        {currentStep === STEP_PREPROCESSING && selectedDataset && (
          <PreprocessingStep
            newExp={newExp}
            setNewExp={setNewExp}
            setNextEnabled={setNextEnabled}
            dataset={selectedDataset}
          />
        )}

        {currentStep === STEP_SELECT_COLUMNS && selectedDataset && (
          <>
            {infoLoading ? (
              <Box sx={{ display: "flex", justifyContent: "center" }}>
                <CircularProgress />
              </Box>
            ) : (
              <SelectColumnsStep
                newExp={newExp}
                setNewExp={setNewExp}
                setNextEnabled={setNextEnabled}
                dataset={selectedDataset}
                datasetInfo={datasetInfo}
                datasetTypes={datasetTypes}
                taskMetadata={selectedTask?.metadata}
                taskDisplayName={selectedTask?.display_name}
              />
            )}
          </>
        )}
      </Box>

      <StepperNavigationFooter
        onBack={handleFooterBack}
        onNext={handleFooterNext}
        nextDisabled={!isNextEnabled}
        nextLabel={
          isLastStep ? t("models:button.createSession") : t("common:next")
        }
        nextDataTour={tourContext?.run ? "models-next-button" : undefined}
      />
    </Box>
  );
}

CreateSessionSteps.propTypes = {
  backHome: PropTypes.func.isRequired,
  selectedTask: PropTypes.object.isRequired,
  datasets: PropTypes.array.isRequired,
  handleSessionCreated: PropTypes.func,
  existingSessions: PropTypes.array,
  preselectedDatasetId: PropTypes.number,
};

export default CreateSessionSteps;
