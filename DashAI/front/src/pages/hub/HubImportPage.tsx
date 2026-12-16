import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import { useMatch, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useSnackbar, type SnackbarKey } from "notistack";
import { Box, Typography } from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import ModuleContainer from "../../components/layout/ModuleContainer";
import LeftPanel from "../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../components/threeSectionLayout/panels/RightPanel";
import { ThreePanelLayoutContext } from "../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import type { ThreePanelLayoutValue } from "../../components/threeSectionLayout/panels/layoutValue";
import { useThreePanelLayout as useThreePanelLayoutJs } from "../../hooks/useThreePanelsLayout";
import DatasetsNotebooksLeftBar from "../../components/notebooks/DatasetNotebookLeftBar";
import HubImportSteps, {
  CONFIGURE_STEP,
  FILE_STEP,
  LOADER_STEP,
} from "../../components/hub/HubImportSteps";
import HubDatafileRightBar from "../../components/hub/HubDatafileRightBar";
import HubCrumb from "../../components/hub/HubCrumb";
import { HUB_ROOT, hubSourcePath } from "../../components/hub/hubUtils";
import ComponentDetailsPanel from "../../components/custom/ComponentDetailsPanel";
import type { PickableComponent } from "../../components/custom/componentTypes";
import DataloaderConfigBar from "../../components/notebooks/datasetCreation/DataloaderConfigBar";
import DocumentLoaderConfigBar from "../../components/notebooks/documentCreation/DocumentLoaderConfigBar";
import type { FormikHandle } from "../../components/notebooks/datasetCreation/formParts";
import { getComponents } from "../../api/component";
import { createDatafile, getDatafile, type Datafile } from "../../api/hub";
import { enqueueDatafileJob } from "../../api/job";
import { useDatasetsAndNotebooks } from "../../components/custom/contexts/DatasetsAndNotebooksContext";
import useDatasetSources from "../../hooks/datasets/useDatasetSources";
import { loadsDataKind } from "../../utils/dataKinds";
import { getApiDetail } from "../../utils/apiError";
import { TourProvider } from "../../components/tour/TourProvider";
import { TOUR_KEYS } from "../../constants/tours";
import LoadingText from "../../components/shared/LoadingText";
import DashButton from "../../components/shared/DashButton";
import OperationState from "../../components/models/runResults/OperationState";
import ExpandableDetail from "../../components/shared/ExpandableDetail";

const useThreePanelLayout = useThreePanelLayoutJs as unknown as (options: {
  storageKey: string;
}) => ThreePanelLayoutValue;

const LayoutProvider =
  ThreePanelLayoutContext.Provider as unknown as ComponentType<{
    value: unknown;
    children: ReactNode;
  }>;

const ImportTourProvider = TourProvider as unknown as ComponentType<{
  tourKey: string;
  children: ReactNode;
}>;

interface CreatedItem {
  id: number;
  name: string;
}

interface ImportContext {
  addDatasetOptimistically: (dataset: CreatedItem) => void;
  startDatasetPolling: (
    dataset: CreatedItem,
    job: { id: string },
    noticeKey?: SnackbarKey,
  ) => void;
  addDocumentOptimistically: (document: CreatedItem) => void;
  startDocumentPolling: (
    document: CreatedItem,
    job: { id: string },
    noticeKey?: SnackbarKey,
  ) => void;
  downloads: Datafile[];
  updateDownload: (download: Datafile) => void;
  addDownload: (download: Datafile) => void;
}

const BASE_PATH = `${HUB_ROOT}/import`;

export default function HubImportPage() {
  const { datafileId: datafileParam } = useParams();
  const datafileId = Number(datafileParam);
  const navigate = useNavigate();
  const { t } = useTranslation(["hub", "common"]);
  const threePanelLayout = useThreePanelLayout({ storageKey: "datasets" });
  const {
    addDatasetOptimistically,
    startDatasetPolling,
    addDocumentOptimistically,
    startDocumentPolling,
    downloads,
    updateDownload,
    addDownload,
  } = useDatasetsAndNotebooks() as unknown as ImportContext;
  const { enqueueSnackbar } = useSnackbar();
  const { labelOf } = useDatasetSources();

  const previewMatch = useMatch(
    `${BASE_PATH}/:datafileId/loader/:loaderName/preview`,
  );
  const loaderWithNameMatch = useMatch(
    `${BASE_PATH}/:datafileId/loader/:loaderName`,
  );
  const loaderMatch = useMatch(`${BASE_PATH}/:datafileId/loader`);

  const loaderName =
    previewMatch?.params.loaderName ??
    loaderWithNameMatch?.params.loaderName ??
    null;
  const step = previewMatch
    ? CONFIGURE_STEP
    : loaderWithNameMatch || loaderMatch
      ? LOADER_STEP
      : FILE_STEP;

  const [datafile, setDatafile] = useState<Datafile | null>(null);
  const [datafileLoading, setDatafileLoading] = useState(true);
  const [datafileError, setDatafileError] = useState<
    "notFound" | "failed" | null
  >(null);
  const [datafileAttempt, setDatafileAttempt] = useState(0);
  const [dataloaders, setDataloaders] = useState<PickableComponent[]>([]);
  const [dataloadersLoading, setDataloadersLoading] = useState(false);
  const [dataloadersError, setDataloadersError] = useState<string | null>(null);
  const [dataloadersAttempt, setDataloadersAttempt] = useState(0);
  const [formValues, setFormValues] = useState<Record<string, unknown>>({});
  const [formHasErrors, setFormHasErrors] = useState(false);
  const [computeMetadata, setComputeMetadata] = useState(true);
  const [retrying, setRetrying] = useState(false);
  const formSubmitRef = useRef<FormikHandle | null>(null);

  useEffect(() => {
    if (!Number.isFinite(datafileId)) {
      setDatafileLoading(false);
      setDatafileError("notFound");
      return undefined;
    }
    let active = true;
    setDatafileLoading(true);
    setDatafileError(null);
    getDatafile(datafileId)
      .then((data) => {
        if (active) setDatafile(data);
      })
      .catch((err: unknown) => {
        if (!active) return;
        const status = (err as { response?: { status?: number } })?.response
          ?.status;
        setDatafileError(status === 404 ? "notFound" : "failed");
      })
      .finally(() => {
        if (active) setDatafileLoading(false);
      });
    return () => {
      active = false;
    };
  }, [datafileId, datafileAttempt]);

  const needsLoaders = step >= LOADER_STEP;

  useEffect(() => {
    if (!needsLoaders) return undefined;
    let active = true;
    setDataloadersLoading(true);
    setDataloadersError(null);
    getComponents({ selectTypes: ["DataLoader"] })
      .then((infos) => {
        if (active) setDataloaders(infos as unknown as PickableComponent[]);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setDataloaders([]);
        setDataloadersError(getApiDetail(err, "") as string);
      })
      .finally(() => {
        if (active) setDataloadersLoading(false);
      });
    return () => {
      active = false;
    };
  }, [needsLoaders, dataloadersAttempt]);

  useEffect(() => {
    if (!datafile || datafile.status === "ready") return;
    const updated = downloads.find((item) => item.id === datafile.id);
    if (updated && updated.status !== datafile.status) setDatafile(updated);
  }, [downloads, datafile]);

  useEffect(() => {
    setFormValues({});
    setFormHasErrors(false);
  }, [loaderName]);

  const selectedLoader = loaderName
    ? (dataloaders.find((item) => item.name === loaderName) ?? null)
    : null;
  const isDocumentLoader = loadsDataKind(selectedLoader, "document");
  const sourceName = datafile?.source_name ?? null;
  const sourceLabel = sourceName ? labelOf(sourceName) : "";
  const base = `${BASE_PATH}/${datafileParam}`;

  const handleStepChange = useCallback(
    (next: number) => {
      if (next === FILE_STEP) navigate(base);
      else if (next === LOADER_STEP)
        navigate(
          loaderName ? `${base}/loader/${loaderName}` : `${base}/loader`,
        );
      else if (next === CONFIGURE_STEP && loaderName)
        navigate(`${base}/loader/${loaderName}/preview`);
    },
    [base, loaderName, navigate],
  );

  const handleLoaderChange = useCallback(
    (loader: PickableComponent | null) => {
      navigate(loader ? `${base}/loader/${loader.name}` : `${base}/loader`, {
        replace: true,
      });
    },
    [base, navigate],
  );

  const backToSource = () =>
    navigate(sourceName ? hubSourcePath(sourceName) : HUB_ROOT);

  const handleRetryDownload = async () => {
    if (!datafile) return;
    setRetrying(true);
    try {
      const row = await createDatafile(
        datafile.source_name,
        datafile.dataset_id,
        datafile.name,
        datafile.description ?? "",
        datafile.tags ?? [],
        datafile.source_url ?? "",
      );
      const job = await enqueueDatafileJob(
        row.id,
        row.source_name,
        row.dataset_id,
      );
      const next = { ...row, job_id: job.id };
      if (downloads.some((item) => item.id === row.id)) updateDownload(next);
      else addDownload(next);
      setDatafile(next);
      if (row.id !== datafileId)
        navigate(`${BASE_PATH}/${row.id}`, { replace: true });
    } catch (error) {
      enqueueSnackbar(
        getApiDetail(error, t("hub:downloadStartError")) as string,
        { variant: "error" },
      );
    } finally {
      setRetrying(false);
    }
  };

  const handleImported = (
    dataset: CreatedItem,
    result: { job_id?: string },
    noticeKey?: SnackbarKey,
  ) => {
    addDatasetOptimistically(dataset);
    if (result?.job_id)
      startDatasetPolling(dataset, { id: result.job_id }, noticeKey);
    navigate(`/app/data/datasets/${dataset.id}`);
  };

  const handleDocumentImported = (
    document: CreatedItem,
    job: { id: string },
    noticeKey?: SnackbarKey,
  ) => {
    addDocumentOptimistically(document);
    startDocumentPolling(document, job, noticeKey);
    navigate(`/app/data/documents/${document.id}`);
  };

  const handleDownloadDelete = (id: number) => {
    if (id === datafileId) backToSource();
  };

  const renderRightPanel = () => {
    if (step === FILE_STEP)
      return (
        <HubDatafileRightBar datafile={datafile} sourceLabel={sourceLabel} />
      );
    if (step === LOADER_STEP)
      return (
        <ComponentDetailsPanel
          component={selectedLoader}
          categoryKey="category"
        />
      );
    if (!loaderName)
      return <ComponentDetailsPanel component={null} categoryKey="category" />;
    if (isDocumentLoader)
      return (
        <DocumentLoaderConfigBar
          loaderName={loaderName}
          formSubmitRef={formSubmitRef}
          setError={setFormHasErrors}
        />
      );
    return (
      <DataloaderConfigBar
        selectedDataloader={loaderName}
        formSubmitRef={formSubmitRef}
        setError={setFormHasErrors}
        onValuesChange={setFormValues}
        computeMetadata={computeMetadata}
        onComputeMetadataChange={setComputeMetadata}
      />
    );
  };

  const stateFrame = (content: ReactNode) => (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        minHeight: 0,
        px: 5,
        pt: 3,
        pb: 4,
      }}
    >
      <HubCrumb
        sourceName={sourceName}
        sourceLabel={sourceLabel}
        items={datafile ? [{ label: datafile.name }] : []}
        onBack={backToSource}
      />
      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 3,
          maxWidth: 640,
          width: "100%",
          mx: "auto",
        }}
      >
        {content}
      </Box>
    </Box>
  );

  const retryActions = (
    <Box
      sx={{
        display: "flex",
        justifyContent: "center",
        flexWrap: "wrap",
        gap: 2,
      }}
    >
      <DashButton
        tone="secondary"
        startIcon={<ArrowBackRoundedIcon />}
        onClick={backToSource}
      >
        {sourceName
          ? t("hub:backToSource", { source: sourceLabel })
          : t("hub:backToHub")}
      </DashButton>
      <DashButton
        startIcon={<ReplayRoundedIcon />}
        onClick={handleRetryDownload}
        disabled={retrying}
      >
        {t("hub:retry")}
      </DashButton>
    </Box>
  );

  const renderCenter = () => {
    if (datafileLoading) {
      return stateFrame(
        <OperationState kind="loading" minHeight={220}>
          <LoadingText>{t("hub:loadingDatafile")}</LoadingText>
        </OperationState>,
      );
    }
    if (datafileError !== null || !datafile) {
      return stateFrame(
        <>
          <OperationState kind="failed" minHeight={220}>
            {datafileError === "failed"
              ? t("hub:datafileLoadError")
              : t("hub:datafileNotFound")}
          </OperationState>
          <Box sx={{ display: "flex", justifyContent: "center", gap: 2 }}>
            <DashButton
              tone="secondary"
              startIcon={<ArrowBackRoundedIcon />}
              onClick={() => navigate(HUB_ROOT)}
            >
              {t("hub:backToHub")}
            </DashButton>
            {datafileError === "failed" && Number.isFinite(datafileId) && (
              <DashButton
                startIcon={<ReplayRoundedIcon />}
                onClick={() => setDatafileAttempt((value) => value + 1)}
              >
                {t("hub:retry")}
              </DashButton>
            )}
          </Box>
        </>,
      );
    }
    if (datafile.status === "downloading") {
      return stateFrame(
        <>
          <OperationState kind="running" minHeight={220}>
            <LoadingText live>{t("hub:downloading")}</LoadingText>
          </OperationState>
          <Typography
            variant="subtitle2"
            sx={{ color: "text.secondary", textAlign: "center" }}
          >
            {t("hub:downloadingWait")}
          </Typography>
        </>,
      );
    }
    if (datafile.status === "error") {
      return stateFrame(
        <>
          <OperationState
            kind="failed"
            minHeight={220}
            detail={
              datafile.error_message ? (
                <ExpandableDetail
                  text={datafile.error_message}
                  align="center"
                />
              ) : undefined
            }
          >
            {t("hub:downloadError")}
          </OperationState>
          {retryActions}
        </>,
      );
    }
    if (datafile.status === "cancelled") {
      return stateFrame(
        <>
          <OperationState kind="cancelled" minHeight={220}>
            {t("hub:downloadCancelled")}
          </OperationState>
          {retryActions}
        </>,
      );
    }
    return (
      <ImportTourProvider tourKey={TOUR_KEYS.HUB_IMPORT}>
        <HubImportSteps
          key={datafile.id}
          datafile={datafile}
          sourceLabel={sourceLabel}
          step={step}
          onStepChange={handleStepChange}
          dataloaders={dataloaders}
          loadingDataloaders={dataloadersLoading}
          dataloadersError={dataloadersError}
          onRetryDataloaders={() => setDataloadersAttempt((value) => value + 1)}
          selectedLoader={selectedLoader}
          onSelectedLoaderChange={handleLoaderChange}
          formValues={formValues}
          formSubmitRef={formSubmitRef}
          formHasErrors={formHasErrors}
          onCancel={backToSource}
          onImported={handleImported}
          onDocumentImported={handleDocumentImported}
          computeMetadata={computeMetadata}
        />
      </ImportTourProvider>
    );
  };

  return (
    <LayoutProvider value={threePanelLayout}>
      <ModuleContainer>
        <LeftPanel>
          <DatasetsNotebooksLeftBar onDownloadDelete={handleDownloadDelete} />
        </LeftPanel>
        <CenterPanel>{renderCenter()}</CenterPanel>
        <RightPanel toggleButtonTop="50%">
          {datafile && !datafileLoading ? (
            renderRightPanel()
          ) : (
            <HubDatafileRightBar
              datafile={null}
              sourceLabel={sourceLabel}
              loading={datafileLoading}
            />
          )}
        </RightPanel>
      </ModuleContainer>
    </LayoutProvider>
  );
}
