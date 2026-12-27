import { useCallback, useEffect } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { Box } from "@mui/material";
import NotebookVisualization from "../notebook/NotebookVisualization";
import UploadDataSteps from "../dataCreation/UploadDataSteps";
import UploadNotebookSteps from "../notebookCreation/UploadNotebookSteps";
import DatasetVisualization from "../../DatasetVisualization";
import DocumentView from "../../documents/DocumentView";
import DataModuleRoot from "./DataModuleRoot";
import DataBreadcrumbs from "../DataBreadcrumbs";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";
import { useTourContext } from "../../tour/TourProvider";
import { useTranslation } from "react-i18next";
import {
  CloudUpload as UploadDataIcon,
  AutoStories as NotebookIcon,
  Hub as HubIcon,
} from "@mui/icons-material";

export default function DatasetsCenterContent() {
  const {
    datasets,
    notebooks,
    selectedDatasetId,
    selectedNotebookId,
    setRightBarContent,
    step,
    addNotebookOptimistically,
    selectedOption,
    documents,
    selectedDocumentId,
  } = useDatasetsAndNotebooks();

  const tourContext = useTourContext();
  const { t } = useTranslation(["datasets", "common"]);
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const preselectedDatasetIdFromState =
    location.state?.preselectedDatasetId ?? null;
  const preselectedDocumentIdFromState =
    location.state?.preselectedDocumentId ?? null;

  useEffect(() => {
    if (searchParams.get("action") === "upload") {
      searchParams.delete("action");
      setSearchParams(searchParams, { replace: true });
      navigate("/app/data/new");
    }
  }, [searchParams]);

  const selectedDataset = datasets.find((n) => n.id === selectedDatasetId);
  const selectedNotebook = notebooks.find((n) => n.id === selectedNotebookId);
  const selectedDocument = documents.find((d) => d.id === selectedDocumentId);

  const goToNextStep = useCallback(
    (option) => {
      if (option === "data") {
        navigate("/app/data/new");
        const currentTarget =
          tourContext?.steps?.[tourContext?.stepIndex]?.target;
        if (
          tourContext?.run &&
          currentTarget === '[data-tour="dataset-option"]'
        ) {
          setTimeout(() => {
            tourContext.nextStep();
          }, 600);
        }
        return;
      }

      if (option === "hub") {
        navigate("/app/data/hub");
        return;
      }

      navigate("/app/data/notebooks/new");
    },
    [tourContext, navigate],
  );

  const handleNotebookCreated = (createdNotebook) => {
    addNotebookOptimistically(createdNotebook);
    navigate(`/app/data/notebooks/${createdNotebook.id}`);
  };

  const handleNewNotebookFromDataset = () => {
    navigate("/app/data/notebooks/new", {
      state: { preselectedDatasetId: selectedDatasetId },
    });
  };

  const handleNewNotebookFromDocument = () => {
    navigate("/app/data/notebooks/new", {
      state: { preselectedDocumentId: selectedDocumentId },
    });
  };

  if (selectedNotebookId && selectedOption === "notebook") {
    return (
      <NotebookVisualization
        key={selectedNotebookId}
        notebook={selectedNotebook}
        notebookId={selectedNotebookId}
        existingDatasets={datasets}
      />
    );
  }

  if (selectedDatasetId && selectedOption === "dataset") {
    return (
      <DatasetVisualization
        dataset={selectedDataset}
        onNewItem={handleNewNotebookFromDataset}
        newItemButtonText={t("datasets:button.newNotebook")}
        tourContextType="datasets"
      />
    );
  }

  if (selectedDocumentId && selectedOption === "document") {
    return (
      <DocumentView
        key={selectedDocumentId}
        dataDocument={selectedDocument}
        documentId={selectedDocumentId}
        onNewNotebook={handleNewNotebookFromDocument}
      />
    );
  }

  if (step === 1 && selectedOption === "data") {
    return (
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          width: "100%",
          height: "100%",
          overflow: "auto",
          px: 5,
          pt: 3,
        }}
      >
        <DataBreadcrumbs />
        <UploadDataSteps
          backHome={() => {
            setRightBarContent(null);
            navigate("/app/data");
          }}
        />
      </Box>
    );
  }

  if (step === 1 && selectedOption === "notebook") {
    return (
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          width: "100%",
          height: "100%",
          overflow: "auto",
          px: 5,
          pt: 3,
        }}
      >
        <DataBreadcrumbs />
        <UploadNotebookSteps
          backHome={() => {
            navigate("/app/data");
          }}
          datasets={datasets}
          documents={documents}
          handleNotebookCreated={handleNotebookCreated}
          existingNotebooks={notebooks}
          preselectedDatasetId={preselectedDatasetIdFromState}
          preselectedDocumentId={preselectedDocumentIdFromState}
        />
      </Box>
    );
  }
  if (step === 0) {
    return (
      <DataModuleRoot
        title={t("datasets:label.datasetModule")}
        subtitle={t("datasets:label.datasetModuleSubtitle")}
        options={[
          {
            name: "data",
            displayName: t("datasets:label.uploadData"),
            description: t("datasets:label.uploadDataDescription"),
            Icon: UploadDataIcon,
            dataTour: "dataset-option",
          },
          {
            name: "notebook",
            displayName: t("datasets:label.createNewNotebook"),
            description: t("datasets:label.createNewNotebookDescription"),
            Icon: NotebookIcon,
            dataTour: "notebook-option",
          },
          {
            name: "hub",
            displayName: t("datasets:label.importFromHub"),
            description: t("datasets:label.importFromHubDescription"),
            Icon: HubIcon,
          },
        ]}
        onSelect={goToNextStep}
      />
    );
  }
  return null;
}
