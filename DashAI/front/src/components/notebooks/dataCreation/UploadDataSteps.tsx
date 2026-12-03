import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import SelectDataloaderStep from "../datasetCreation/SelectDataloaderStep";
import ConfigureAndUploadDatasetStep from "../datasetCreation/ConfigureAndUploadDatasetStep";
import DataloaderConfigBar from "../datasetCreation/DataloaderConfigBar";
import ConfigureAndUploadDocumentStep from "../documentCreation/ConfigureAndUploadDocumentStep";
import DocumentLoaderConfigBar from "../documentCreation/DocumentLoaderConfigBar";
import ComponentDetailsPanel from "../../custom/ComponentDetailsPanel";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";
import { useTourContext } from "../../tour/TourProvider";
import { getComponents } from "../../../api/component";
import { loadsDataKind } from "../../../utils/dataKinds";
import type { PickableComponent } from "../../custom/componentTypes";
import type { FormikHandle } from "../datasetCreation/formParts";

const UPLOAD_BASE_PATH = "/app/data/new";

type DataKind = "dataset" | "document";

interface UploadContext {
  datasets: { name: string }[];
  documents: { name: string }[];
  addDatasetOptimistically: (dataset: unknown) => void;
  startDatasetPolling: (dataset: unknown, job: unknown) => void;
  addDocumentOptimistically: (document: unknown) => void;
  startDocumentPolling: (document: unknown, job: unknown) => void;
  setRightBarContent: (content: React.ReactNode) => void;
  setUploadDataloader: (loader: PickableComponent | null) => void;
}

interface UploadTour {
  run?: boolean;
  completeTour?: () => void;
}

interface UploadDataStepsProps {
  backHome: () => void;
}

const loaderDataKind = (loader: PickableComponent): DataKind =>
  loadsDataKind(loader, "document") ? "document" : "dataset";

function StepChip({
  index,
  label,
  active,
  done,
}: {
  index: number;
  label: string;
  active: boolean;
  done: boolean;
}) {
  const theme = useTheme();
  return (
    <Box
      component="li"
      aria-current={active ? "step" : undefined}
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1.5,
        height: 28,
        pl: 1,
        pr: 3,
        borderRadius: 999,
        bgcolor: active
          ? alpha(theme.palette.primary.main, 0.1)
          : "transparent",
        color: active ? "primary.main" : "text.secondary",
        fontSize: 12.5,
        fontWeight: active ? 600 : 500,
      }}
    >
      <Box
        component="span"
        sx={{
          width: 20,
          height: 20,
          borderRadius: "50%",
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 11,
          fontWeight: 600,
          bgcolor: active || done ? "primary.main" : "transparent",
          color: active || done ? "primary.contrastText" : "text.secondary",
          border:
            active || done
              ? "none"
              : `1px solid ${theme.palette.ui.borderDark}`,
        }}
      >
        {index}
      </Box>
      {label}
    </Box>
  );
}

export default function UploadDataSteps({ backHome }: UploadDataStepsProps) {
  const ctx = useDatasetsAndNotebooks() as unknown as UploadContext;
  const {
    datasets,
    documents,
    addDatasetOptimistically,
    startDatasetPolling,
    addDocumentOptimistically,
    startDocumentPolling,
    setRightBarContent,
    setUploadDataloader,
  } = ctx;
  const navigate = useNavigate();
  const { dataloaderName } = useParams();
  const step = dataloaderName ? 1 : 0;
  const { t } = useTranslation(["datasets"]);
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext() as unknown as UploadTour | null;

  const [selectedLoader, setSelectedLoader] = useState<
    PickableComponent | undefined
  >();
  const [loaders, setLoaders] = useState<PickableComponent[]>([]);
  const [loadingLoaders, setLoadingLoaders] = useState(true);
  const [formValues, setFormValues] = useState<Record<string, unknown>>({});
  const [formHasErrors, setFormHasErrors] = useState(false);
  const [computeMetadata, setComputeMetadata] = useState(true);
  const formSubmitRef = useRef<FormikHandle | null>(null);

  const dataKind = useMemo<DataKind | null>(
    () => (selectedLoader ? loaderDataKind(selectedLoader) : null),
    [selectedLoader],
  );

  useEffect(() => {
    let cancelled = false;
    setLoadingLoaders(true);
    getComponents({ selectTypes: ["DataLoader"] } as never)
      .then((list: unknown) => {
        if (!cancelled) setLoaders(list as PickableComponent[]);
      })
      .catch(() => {
        if (!cancelled) {
          enqueueSnackbar(t("datasets:error.fetchingDataloaders"), {
            variant: "error",
          });
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingLoaders(false);
      });
    return () => {
      cancelled = true;
    };
  }, [t, enqueueSnackbar]);

  useEffect(() => {
    if (!dataloaderName || loadingLoaders || loaders.length === 0) return;
    const match = loaders.find((loader) => loader.name === dataloaderName);
    if (match) setSelectedLoader(match);
    else navigate(UPLOAD_BASE_PATH, { replace: true });
  }, [dataloaderName, loadingLoaders, loaders, navigate]);

  useEffect(() => {
    setUploadDataloader(selectedLoader?.name ? selectedLoader : null);
  }, [selectedLoader, setUploadDataloader]);

  useEffect(
    () => () => {
      setRightBarContent(null);
      setUploadDataloader(null);
    },
    [setRightBarContent, setUploadDataloader],
  );

  useEffect(() => {
    if (step === 0) {
      setRightBarContent(<ComponentDetailsPanel component={selectedLoader} />);
      return;
    }
    if (!selectedLoader?.name) {
      setRightBarContent(null);
      return;
    }
    if (dataKind === "document") {
      setRightBarContent(
        <DocumentLoaderConfigBar
          loaderName={selectedLoader.name}
          formSubmitRef={formSubmitRef}
          setError={setFormHasErrors}
        />,
      );
      return;
    }
    setRightBarContent(
      <DataloaderConfigBar
        selectedDataloader={selectedLoader.name}
        formSubmitRef={formSubmitRef}
        setError={setFormHasErrors}
        onValuesChange={setFormValues}
        computeMetadata={computeMetadata}
        onComputeMetadataChange={setComputeMetadata}
      />,
    );
  }, [step, selectedLoader, dataKind, setRightBarContent, computeMetadata]);

  const handleLoaderDownloadChange = useCallback(
    (loader: PickableComponent, isDownloaded: boolean) => {
      const mark = (item?: PickableComponent) =>
        item?.name === loader.name
          ? { ...item, downloaded: isDownloaded }
          : item;
      setLoaders((prev) => prev.map((item) => mark(item) as PickableComponent));
      setSelectedLoader((prev) => mark(prev));
    },
    [],
  );

  const goToPrevStep = () => {
    if (step === 0) {
      backHome();
      return;
    }
    navigate(UPLOAD_BASE_PATH);
  };

  const title =
    step === 0
      ? t("datasets:label.selectDataloader")
      : dataKind === "document"
        ? t("datasets:document.uploadDocumentTitle")
        : t("datasets:label.uploadDataset");
  const subtitle =
    step === 0
      ? t("datasets:label.selectUploadMethod")
      : dataKind === "document"
        ? t("datasets:document.uploadAndConfigure")
        : t("datasets:label.uploadAndConfigure");

  const handleDatasetCreated = (newDataset: { id: number }, job: unknown) => {
    addDatasetOptimistically(newDataset);
    setRightBarContent(null);
    startDatasetPolling(newDataset, job);
    navigate(`/app/data/datasets/${newDataset.id}`);
    if (tourContext?.run) {
      tourContext.completeTour?.();
      sessionStorage.setItem("startDatasetViewTour", "true");
    }
  };

  const handleDocumentCreated = (created: { id: number }, job: unknown) => {
    addDocumentOptimistically(created);
    setRightBarContent(null);
    startDocumentPolling(created, job);
    navigate(`/app/data/documents/${created.id}`);
  };

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
        minHeight: 0,
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          gap: 4,
          flexWrap: "wrap",
          mb: 4,
        }}
      >
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography
            component="h1"
            sx={{ fontSize: 20, fontWeight: 700, letterSpacing: "-0.01em" }}
          >
            {title}
          </Typography>
          <Typography sx={{ fontSize: 13.5, color: "text.secondary", mt: 0.5 }}>
            {subtitle}
          </Typography>
        </Box>
        <Box
          component="ol"
          aria-label={t("datasets:upload.steps")}
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1,
            listStyle: "none",
            m: 0,
            p: 0,
          }}
        >
          <StepChip
            index={1}
            label={t("datasets:upload.stepChoose")}
            active={step === 0}
            done={step > 0}
          />
          <StepChip
            index={2}
            label={t("datasets:upload.stepConfigure")}
            active={step === 1}
            done={false}
          />
        </Box>
      </Box>

      {step === 0 && (
        <SelectDataloaderStep
          goToNextStep={() =>
            selectedLoader &&
            navigate(`${UPLOAD_BASE_PATH}/${selectedLoader.name}`)
          }
          goToPrevStep={goToPrevStep}
          selectedDataloader={selectedLoader}
          setSelectedDataloader={setSelectedLoader}
          dataloaders={loaders}
          loadingDataloaders={loadingLoaders}
          onDownloadChange={handleLoaderDownloadChange}
        />
      )}

      {step === 1 && selectedLoader?.name && dataKind === "dataset" && (
        <ConfigureAndUploadDatasetStep
          goToPrevStep={goToPrevStep}
          selectedDataloader={selectedLoader}
          backHome={backHome}
          handleDatasetCreated={handleDatasetCreated}
          formSubmitRef={formSubmitRef}
          formValues={formValues}
          formHasErrors={formHasErrors}
          existingDatasets={datasets}
          computeMetadata={computeMetadata}
        />
      )}

      {step === 1 && selectedLoader?.name && dataKind === "document" && (
        <ConfigureAndUploadDocumentStep
          selectedLoader={selectedLoader}
          goToPrevStep={goToPrevStep}
          backHome={backHome}
          formSubmitRef={formSubmitRef}
          formHasErrors={formHasErrors}
          existingDocuments={documents}
          onDocumentCreated={handleDocumentCreated}
        />
      )}
    </Box>
  );
}
