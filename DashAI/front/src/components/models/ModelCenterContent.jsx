import { lazy, Suspense } from "react";
import { useModels } from "./ModelsContext";
import { useTranslation } from "react-i18next";
import { Box } from "@mui/material";
import CreateSessionSteps from "./CreateSessionSteps";
import ModelsRoot from "./ModelsRoot";
import ModelsBreadcrumbs from "./ModelsBreadcrumbs";
import RouteFallback from "../shell/RouteFallback";
import { useNavigate } from "react-router-dom";

const DatasetVisualization = lazy(() => import("../DatasetVisualization"));

export default function ModelsCenterContent() {
  const { t } = useTranslation(["models", "datasets", "common"]);
  const navigate = useNavigate();
  const {
    sessions,
    setSessions,
    selectedTask,
    datasets,
    selectedDatasetId,
    step,
  } = useModels();

  const handleBackToTaskSelection = () => {
    navigate("/app/models");
  };

  const handleSessionCreated = (newSession) => {
    setSessions((prev) => [...prev, newSession]);
    navigate(`/app/models/sessions/${newSession.id}`);
  };

  const handleNewSessionFromDataset = () => {
    navigate("/app/models", {
      state: { preselectedDatasetId: selectedDatasetId },
    });
  };

  return (
    <>
      {step === 1 && selectedTask ? (
        <Box
          sx={{
            display: "flex",
            flexDirection: "column",
            width: "100%",
            height: "100%",
            overflow: "hidden",
            px: 4,
            pt: 4,
          }}
        >
          <ModelsBreadcrumbs />
          <CreateSessionSteps
            backHome={handleBackToTaskSelection}
            selectedTask={selectedTask}
            datasets={datasets}
            handleSessionCreated={handleSessionCreated}
            existingSessions={sessions}
            preselectedDatasetId={selectedDatasetId}
          />
        </Box>
      ) : step === 2 && selectedDatasetId ? (
        <Suspense fallback={<RouteFallback />}>
          <DatasetVisualization
            dataset={datasets.find((d) => d.id === selectedDatasetId)}
            onItemCreated={handleSessionCreated}
            onNewItem={handleNewSessionFromDataset}
            existingItems={sessions}
            newItemButtonText={t("models:button.createSession")}
            crumb={<ModelsBreadcrumbs />}
          />
        </Suspense>
      ) : step === 0 ? (
        <ModelsRoot />
      ) : null}
    </>
  );
}
