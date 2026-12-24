import { useEffect, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import ModelsTaskSelection from "./ModelsTaskSelection";
import { useTourContext as useTourContextJs } from "../tour/TourProvider";
import {
  datasetFitsTask,
  useDatasetColumnTypes,
  useModelsSlice,
  type ModelTask,
} from "./modelsTypes";

interface TourSlice {
  run?: boolean;
  stepIndex?: number;
  nextStep?: () => void;
}

const useTourContext = useTourContextJs as unknown as () => TourSlice | null;

const TASK_TOUR_STEP = 4;

export default function ModelsRoot() {
  const navigate = useNavigate();
  const tourContext = useTourContext();
  const { t } = useTranslation(["models", "common"]);
  const {
    tasks,
    loadingTasks,
    fetchTasks,
    sessions,
    datasets,
    datasetsLoaded,
    selectedDatasetId,
    focusedTaskName,
    setFocusedTaskName,
  } = useModelsSlice();

  const preselected =
    datasets.find((dataset) => dataset.id === selectedDatasetId) ?? null;
  const preselectedList = useMemo(
    () => (preselected ? [preselected] : []),
    [preselected],
  );
  const { typesById } = useDatasetColumnTypes(preselectedList);

  const sessionCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    sessions.forEach((session) => {
      if (session.task_name)
        counts[session.task_name] = (counts[session.task_name] ?? 0) + 1;
    });
    return counts;
  }, [sessions]);

  useEffect(() => {
    if (
      focusedTaskName &&
      tasks.length > 0 &&
      !tasks.some((task) => task.name === focusedTaskName)
    )
      setFocusedTaskName(null);
  }, [tasks, focusedTaskName, setFocusedTaskName]);

  const startSession = (taskName: string) => {
    navigate(`/app/models/sessions/new/${taskName}`);
    if (tourContext?.run && tourContext.stepIndex === TASK_TOUR_STEP) {
      const waitForElement = () => {
        const element = document.querySelector(
          '[data-tour="models-dataset-selection"]',
        );
        if (element) tourContext.nextStep?.();
        else setTimeout(waitForElement, 100);
      };
      setTimeout(waitForElement, 100);
    }
  };

  const backToDataset = () => {
    if (selectedDatasetId)
      navigate(`/app/models/datasets/${selectedDatasetId}`);
    else navigate("/app/models");
  };

  const fitsPreselected = (task: ModelTask) => {
    if (!preselected) return null;
    const types = typesById[preselected.id];
    return types ? datasetFitsTask(types, task) : null;
  };

  return (
    <ModelsTaskSelection
      title={
        preselected
          ? t("models:label.selectTaskForSession")
          : t("models:label.modelsModule")
      }
      subtitle={
        preselected
          ? t("models:label.chooseTaskForSessionWithDataset", {
              datasetName: preselected.name,
            })
          : t("models:label.configureTasksTrainCompareModels")
      }
      tasks={tasks}
      loading={loadingTasks}
      sessionCounts={sessionCounts}
      focusedTaskName={focusedTaskName}
      onFocusTask={setFocusedTaskName}
      onStart={startSession}
      onRetry={() => void fetchTasks()}
      crumb={
        preselected
          ? {
              onBack: backToDataset,
              items: [
                {
                  label: t("common:models"),
                  onClick: () => navigate("/app/models"),
                },
                { label: preselected.name, onClick: backToDataset },
              ],
            }
          : null
      }
      showNoDatasets={
        !selectedDatasetId && datasetsLoaded && datasets.length === 0
      }
      onGoToDatasets={() => navigate("/app/data?action=upload")}
      preselectedDataset={preselected}
      fitsPreselected={fitsPreselected}
    />
  );
}
