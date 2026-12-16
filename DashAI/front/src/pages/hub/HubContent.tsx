import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import ModuleContainer from "../../components/layout/ModuleContainer";
import LeftPanel from "../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../components/threeSectionLayout/panels/RightPanel";
import { ThreePanelLayoutContext } from "../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import type { ThreePanelLayoutValue } from "../../components/threeSectionLayout/panels/layoutValue";
import { useThreePanelLayout as useThreePanelLayoutJs } from "../../hooks/useThreePanelsLayout";
import ComponentDetailsPanel from "../../components/custom/ComponentDetailsPanel";
import type { PickableComponent } from "../../components/custom/componentTypes";
import DatasetsNotebooksLeftBar from "../../components/notebooks/DatasetNotebookLeftBar";
import HubSources from "../../components/hub/HubSources";
import HubBrowser from "../../components/hub/HubBrowser";
import HubDatasetRightBar from "../../components/hub/HubDatasetRightBar";
import HubRowAction from "../../components/hub/HubRowAction";
import HubDatasetDetailView from "../../components/hub/HubDatasetDetailView";
import HubCrumb from "../../components/hub/HubCrumb";
import useHubDatasetInfo from "../../components/hub/useHubDatasetInfo";
import Callout from "../../components/shared/Callout";
import DashButton from "../../components/shared/DashButton";
import LoadingText from "../../components/shared/LoadingText";
import {
  hubDatasetPath,
  hubImportPath,
  hubSourcePath,
  openedDatasetId,
} from "../../components/hub/hubUtils";
import {
  createDatafile,
  getDatafile,
  type Datafile,
  type DatasetEntry,
} from "../../api/hub";
import { enqueueDatafileJob } from "../../api/job";
import { startJobPolling } from "../../hooks/useJobPolling";
import useDatasetSources from "../../hooks/datasets/useDatasetSources";
import { useDatasetsAndNotebooks } from "../../components/custom/contexts/DatasetsAndNotebooksContext";
import { getApiErrorMessage } from "../../utils/apiError";
import {
  TourProvider,
  useTourContext,
} from "../../components/tour/TourProvider";
import {
  goToTourTarget,
  isTourAtTarget,
  useTourStageSync,
} from "../../components/tour/tourUtils";
import { TOUR_KEYS } from "../../constants/tours";

const TOUR_SOURCE = "HuggingFaceDatasetSource";

const useThreePanelLayout = useThreePanelLayoutJs as unknown as (options: {
  storageKey: string;
}) => ThreePanelLayoutValue;

const LayoutProvider =
  ThreePanelLayoutContext.Provider as unknown as ComponentType<{
    value: unknown;
    children: ReactNode;
  }>;

const HubTourProvider = TourProvider as unknown as ComponentType<{
  tourKey: string;
  children: ReactNode;
}>;

interface HubContext {
  addDownload: (download: Datafile) => void;
  updateDownload: (download: Datafile) => void;
  cancelDownload: (download: Datafile) => Promise<boolean>;
  downloads: Datafile[];
}

interface HubTour {
  run?: boolean;
  nextStep: () => void;
  markTourAsCompleted: () => void;
  stopTour: () => void;
}

interface JobResult {
  status?: string;
}

export default function HubContent() {
  return (
    <HubTourProvider tourKey={TOUR_KEYS.HUB}>
      <HubContentInner />
    </HubTourProvider>
  );
}

function HubContentInner() {
  const { t } = useTranslation(["hub", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const navigate = useNavigate();
  const {
    addDownload,
    updateDownload,
    cancelDownload,
    downloads: contextDownloads,
  } = useDatasetsAndNotebooks() as unknown as HubContext;
  const [cancelling, setCancelling] = useState(false);
  const [tagRequest, setTagRequest] = useState<{
    tag: string;
    id: number;
  } | null>(null);
  const [browseTags, setBrowseTags] = useState<string[]>([]);
  const theme = useTheme();
  const params = useParams();
  const sourceNameParam = params.sourceName;
  const openedId = openedDatasetId(params["*"]);
  const threePanelLayout = useThreePanelLayout({ storageKey: "datasets" });
  const tourContext = useTourContext() as unknown as HubTour | null;
  useTourStageSync(tourContext, sourceNameParam ? "grid" : "source");

  const {
    sources,
    loading: sourcesLoading,
    error: sourcesError,
    reload: reloadSources,
  } = useDatasetSources();
  const [pendingSource, setPendingSource] = useState<PickableComponent | null>(
    null,
  );
  const [selectedDataset, setSelectedDataset] = useState<DatasetEntry | null>(
    null,
  );
  const [starting, setStarting] = useState<Record<string, boolean>>({});
  const [listReady, setListReady] = useState(false);
  const { info, loading: infoLoading } = useHubDatasetInfo(
    sourceNameParam,
    selectedDataset,
  );
  const openedDataset =
    openedId && selectedDataset?.id === openedId ? selectedDataset : null;
  const watchedJobsRef = useRef(new Set<string>());

  const selectedSource =
    sources.find((source) => source.name === sourceNameParam) ?? null;
  const sourceLabel =
    selectedSource?.display_name ||
    selectedSource?.name ||
    sourceNameParam ||
    "";

  useEffect(() => {
    setSelectedDataset(null);
    setListReady(false);
  }, [sourceNameParam]);

  useEffect(() => {
    if (!pendingSource) return;
    const fresh = sources.find((source) => source.name === pendingSource.name);
    if (fresh && fresh !== pendingSource) setPendingSource(fresh);
  }, [sources]);

  const downloads = useMemo(() => {
    const map: Record<string, Datafile> = {};
    for (const record of contextDownloads) {
      map[`${record.source_name}::${record.dataset_id}`] = record;
    }
    return map;
  }, [contextDownloads]);

  useEffect(() => {
    const downloading = Object.values(downloads).filter(
      (download) => download.status === "downloading" && download.job_id,
    );

    for (const download of downloading) {
      const jobId = download.job_id as string;
      if (watchedJobsRef.current.has(jobId)) continue;
      watchedJobsRef.current.add(jobId);

      const onDone = async (isError: boolean, job?: JobResult) => {
        try {
          const updated = await getDatafile(download.id);
          updateDownload(updated);
          if (job?.status === "cancelled") {
            enqueueSnackbar(t("common:jobQueue.jobCancelled"), {
              variant: "info",
            });
          } else if (isError) {
            enqueueSnackbar(
              t("hub:downloadFailedCheckQueue", { name: download.name }),
              { variant: "error" },
            );
          } else {
            enqueueSnackbar(t("hub:downloaded") + `: ${download.name}`, {
              variant: "success",
            });
          }
        } catch {
          return;
        } finally {
          watchedJobsRef.current.delete(jobId);
        }
      };

      startJobPolling(
        jobId,
        () => onDone(false),
        (job: JobResult) => onDone(true, job),
      );
    }
  }, [downloads]);

  const downloadFor = useCallback(
    (dataset: DatasetEntry | null) => {
      if (!dataset || !sourceNameParam) return null;
      return downloads[`${sourceNameParam}::${dataset.id}`] ?? null;
    },
    [downloads, sourceNameParam],
  );

  const handleStartDownload = async (dataset: DatasetEntry | null) => {
    if (!dataset || !sourceNameParam || starting[dataset.id]) return;
    setStarting((prev) => ({ ...prev, [dataset.id]: true }));
    try {
      const row = await createDatafile(
        sourceNameParam,
        dataset.id,
        dataset.name,
        dataset.description ?? "",
        dataset.tags ?? [],
        dataset.url ?? "",
      );
      const job = await enqueueDatafileJob(row.id, sourceNameParam, dataset.id);
      const next = { ...row, job_id: job.id };
      if (contextDownloads.some((item) => item.id === row.id))
        updateDownload(next);
      else addDownload(next);
      if (isTourAtTarget(tourContext, "hub-dataset-action")) {
        tourContext?.nextStep();
      }
    } catch (error) {
      enqueueSnackbar(
        getApiErrorMessage(error, t("hub:downloadStartError")) as string,
        { variant: "error" },
      );
    } finally {
      setStarting(({ [dataset.id]: _done, ...rest }) => rest);
    }
  };

  const handleCancelDownload = async () => {
    const download = downloadFor(selectedDataset);
    if (!download) return;
    setCancelling(true);
    await cancelDownload(download);
    setCancelling(false);
  };

  const handleStartImport = () => {
    const download = downloadFor(selectedDataset);
    if (!download) return;
    if (isTourAtTarget(tourContext, "hub-dataset-add")) {
      tourContext?.markTourAsCompleted();
      tourContext?.stopTour();
    }
    navigate(hubImportPath(download.id));
  };

  const handleSelectSource = (source: PickableComponent) => {
    setPendingSource(source);
    if (
      source?.name === TOUR_SOURCE &&
      isTourAtTarget(tourContext, "hub-source-example")
    ) {
      goToTourTarget(tourContext, "hub-source-details");
    }
  };

  const handleOpenDataset = (dataset: DatasetEntry) => {
    if (!sourceNameParam) return;
    setSelectedDataset(dataset);
    navigate(hubDatasetPath(sourceNameParam, dataset.id));
  };

  const handleBack = () => {
    if (sourceNameParam) navigate(hubSourcePath(sourceNameParam));
  };

  const renderMissing = () => (
    <Box sx={{ px: 5, pt: 3, pb: 8 }}>
      <HubCrumb
        sourceName={sourceNameParam}
        sourceLabel={sourceLabel}
        onBack={handleBack}
      />
      {!listReady ? (
        <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
          <LoadingText>{t("hub:loadingDatafile")}</LoadingText>
        </Typography>
      ) : (
        <Callout
          tone={theme.palette.warning.main}
          Icon={WarningAmberRoundedIcon}
          title={t("hub:datafileNotFound")}
        >
          <Typography sx={{ mt: 0.5, fontSize: 13, color: "text.secondary" }}>
            {t("hub:datafileNotFoundHelp")}
          </Typography>
          <DashButton tone="secondary" onClick={handleBack} sx={{ mt: 2.5 }}>
            {t("hub:backToSource", { source: sourceLabel })}
          </DashButton>
        </Callout>
      )}
    </Box>
  );

  const handleSelectDataset = (dataset: DatasetEntry) => {
    setSelectedDataset(dataset);
    if (!isTourAtTarget(tourContext, "hub-iris-card")) return;
    const download = downloadFor(dataset);
    const target =
      !download ||
      download.status === "error" ||
      download.status === "cancelled"
        ? "hub-dataset-action"
        : download.status === "ready"
          ? "hub-dataset-add"
          : "hub-datafiles-list";
    goToTourTarget(tourContext, target);
  };

  return (
    <LayoutProvider value={threePanelLayout}>
      <ModuleContainer sheets>
        <LeftPanel>
          <DatasetsNotebooksLeftBar
            onToggle={threePanelLayout.handleToggleLeft}
          />
        </LeftPanel>

        <CenterPanel>
          {sourceNameParam ? (
            <>
              {openedId &&
                (openedDataset ? (
                  <HubDatasetDetailView
                    key={openedDataset.id}
                    dataset={openedDataset}
                    sourceName={sourceNameParam}
                    sourceLabel={sourceLabel}
                    info={info}
                    infoLoading={infoLoading}
                    download={downloadFor(openedDataset)}
                    starting={Boolean(starting[openedDataset.id])}
                    cancelling={cancelling}
                    onStartDownload={() => handleStartDownload(openedDataset)}
                    onCancelDownload={handleCancelDownload}
                    onStartImport={handleStartImport}
                    onBack={handleBack}
                  />
                ) : (
                  renderMissing()
                ))}
              <Box
                sx={{
                  display: openedId ? "none" : "flex",
                  flexDirection: "column",
                  height: "100%",
                  minHeight: 0,
                }}
              >
                <HubBrowser
                  sourceName={sourceNameParam}
                  sourceLabel={sourceLabel}
                  selectedId={selectedDataset?.id ?? null}
                  onSelect={handleSelectDataset}
                  onOpen={handleOpenDataset}
                  onDatasetsLoaded={(list) => {
                    setListReady(true);
                    if (!openedId || selectedDataset?.id === openedId) return;
                    const match = list.find(
                      (dataset) => dataset.id === openedId,
                    );
                    if (match) setSelectedDataset(match);
                  }}
                  renderAction={(dataset) => (
                    <HubRowAction
                      name={dataset.name}
                      download={downloadFor(dataset)}
                      starting={Boolean(starting[dataset.id])}
                      onDownload={() => handleStartDownload(dataset)}
                      onShow={() => handleSelectDataset(dataset)}
                    />
                  )}
                  tagRequest={tagRequest}
                  onTagsChange={setBrowseTags}
                />
              </Box>
            </>
          ) : (
            <HubSources
              sources={sources}
              loading={sourcesLoading}
              error={sourcesError}
              onRetry={reloadSources}
              selected={pendingSource}
              onSelect={handleSelectSource}
              onBack={() => navigate("/app/data")}
              onOpen={() =>
                pendingSource && navigate(hubSourcePath(pendingSource.name))
              }
              tourRunning={Boolean(tourContext?.run)}
              tourSource={TOUR_SOURCE}
            />
          )}
        </CenterPanel>

        <RightPanel toggleButtonTop="50%">
          {!sourceNameParam ? (
            <ComponentDetailsPanel
              component={pendingSource}
              categoryKey="category"
              dataTour="hub-source-details"
            />
          ) : (
            <HubDatasetRightBar
              dataset={openedId ? openedDataset : selectedDataset}
              sourceLabel={sourceLabel}
              info={info}
              infoLoading={infoLoading}
              download={downloadFor(selectedDataset)}
              downloadLoading={Boolean(
                selectedDataset && starting[selectedDataset.id],
              )}
              onStartDownload={() => handleStartDownload(selectedDataset)}
              onCancelDownload={handleCancelDownload}
              cancelling={cancelling}
              activeTags={browseTags}
              onTagClick={(tag) => setTagRequest({ tag, id: Date.now() })}
              onStartImport={handleStartImport}
              onOpen={
                selectedDataset && !openedId
                  ? () => handleOpenDataset(selectedDataset)
                  : undefined
              }
              pageOpen={Boolean(openedId)}
            />
          )}
        </RightPanel>
      </ModuleContainer>
    </LayoutProvider>
  );
}
