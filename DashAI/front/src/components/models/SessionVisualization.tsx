import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ComponentType,
  type DragEvent,
  type ReactNode,
} from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import IosShareRoundedIcon from "@mui/icons-material/IosShareRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import {
  useStrategyKind as useStrategyKindJs,
  useStrategyMetadata as useStrategyMetadataJs,
} from "../../hooks/useStrategyKind";
import {
  hasValidationPartition as hasValidationPartitionJs,
  STRATEGY_KINDS,
} from "../../utils/splitsPayload";
import StatisticalTestTableView from "./StatisticalTestTable";
import EmptyStateMark from "../shared/logo/EmptyStateMark";
import { logoPatternSx } from "../shared/logo/logoPatternSx";
import ModelDetailViewView from "./ModelDetailView";
import RetrainConfirmDialogView from "./RetrainConfirmDialog";
import InfoSessionModalView from "./InfoSessionModal";
import ExportSessionDialogView from "./ExportSessionDialog";
import ResultsGraphsView from "../../pages/results/components/ResultsGraphs";
import { getComponentDownloadState as getDownloadStateJs } from "./model/ComponentDownloadControl";
import ModelsBreadcrumbs from "./ModelsBreadcrumbs";
import usePreprocessingJobError from "./session/usePreprocessingJobError";
import redactPaths from "../../utils/redactPaths";
import SegmentedControl from "../shared/SegmentedControl";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import RouteFallback from "../shell/RouteFallback";
import { dashButtonSx } from "../../styles/dashButton";
import {
  createAndRunReport as createAndRunReportJs,
  hasConfigurableParameters as hasConfigurableParametersJs,
} from "../reports/createAndRunReport";
import { useModels } from "./ModelsContext";
import { useTourContext } from "../tour/TourProvider";
import useComponentDisplayName from "../../hooks/useComponentDisplayName";
import RunCard from "./session/RunCard";
import SessionSection from "./session/SessionSection";
import FactLine from "./session/FactLine";
import HeaderAction from "./session/HeaderAction";
import {
  getComponentCredentialState,
  useCredentialStatuses,
  type SessionModel,
  type SessionRun,
  type SessionShape,
} from "./session/runTypes";
import type { ModelTask, ModelsDataset } from "./modelsTypes";
import { safeSessionStorage } from "../../utils/storage";

type Split = "train" | "validation" | "test" | "full";
type NamedItem = { name: string; [key: string]: unknown };

interface SessionContext {
  selectedSession: SessionShape | null;
  allModels: SessionModel[];
  allMetrics: NamedItem[];
  runs: SessionRun[];
  datasets: ModelsDataset[];
  tasks: ModelTask[];
  onTrainRun: (
    run: SessionRun,
    options?: { quiet?: boolean },
  ) => Promise<boolean | undefined> | void;
  onDeleteRun: (run: SessionRun) => Promise<void> | void;
  fetchRuns: () => void;
  retrainDialogOpen: boolean;
  runToRetrain: SessionRun | null;
  operationsCount: unknown;
  handleCancelRetrain: () => void;
  handleConfirmRetrain: (...args: unknown[]) => void;
  lastAddedRunId: number | null;
  clearLastAddedRunId: () => void;
  selectModel: (model: NamedItem) => void;
  openExplainerCreator: (explainer: NamedItem) => void;
  openReportCreator: (report: NamedItem) => void;
  triggerReportRefresh: () => void;
  explainerRefreshTrigger: number;
  triggerExplainerRefresh: () => void;
  openStatisticalTest: (test: NamedItem) => void;
}

interface TourContextShape {
  startTour: () => void;
  nextStep: () => void;
  run?: boolean;
  stepIndex?: number;
}

const useStrategyKind = useStrategyKindJs as unknown as (
  strategy?: string | null,
) => string | null;
const hasValidationPartition = hasValidationPartitionJs as unknown as (
  session: unknown,
) => boolean;
const useStrategyMetadata = useStrategyMetadataJs as unknown as (
  strategy?: string | null,
) => { result_views?: string[] } | null;
const getComponentDownloadState = getDownloadStateJs as unknown as (
  name: string,
) => { downloaded?: boolean; downloading?: boolean } | undefined;
const createAndRunReport = createAndRunReportJs as unknown as (args: {
  runId: number;
  reportName: string;
  t: unknown;
  enqueueSnackbar: unknown;
  onCreated: () => void;
}) => Promise<void>;
const hasConfigurableParameters = hasConfigurableParametersJs as unknown as (
  report: NamedItem,
) => boolean;

const ModelComparisonTable = lazy(
  () =>
    import("./ModelComparisonTable") as unknown as Promise<{
      default: ComponentType<{
        runs: SessionRun[];
        onTrain: (run: SessionRun) => void;
        onViewDetails: (run: SessionRun) => void;
        onDelete: (run: SessionRun) => void;
        onRowClick: (runId: number) => void;
        metricSplit: Split;
      }>;
    }>,
);
const StatisticalTestTable =
  StatisticalTestTableView as unknown as ComponentType<{
    session: SessionShape;
  }>;
const ResultsGraphs = ResultsGraphsView as unknown as ComponentType<{
  runs: SessionRun[];
  selectedSplit: Split;
  onSplitChange: (split: Split) => void;
  metrics: NamedItem[];
}>;
const ModelDetailView = ModelDetailViewView as unknown as ComponentType<{
  run: SessionRun;
  models: SessionModel[];
  session: SessionShape;
  onTrain: (run: SessionRun) => void;
  onDelete: (run: SessionRun) => void;
  explainerRefreshTrigger: number;
  onOperationsRefresh: () => void;
  existingRuns: SessionRun[];
  onRefresh: () => void;
}>;
const RetrainConfirmDialog =
  RetrainConfirmDialogView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    onConfirm: (...args: unknown[]) => void;
    run: SessionRun | null;
    operationsCount: unknown;
  }>;
const InfoSessionModal = InfoSessionModalView as unknown as ComponentType<{
  sessionData: SessionShape;
  datasets: ModelsDataset[];
  tasks: ModelTask[];
  open: boolean;
  onClose: () => void;
}>;
const ExportSessionDialog =
  ExportSessionDialogView as unknown as ComponentType<{
    open: boolean;
    sessionId: number | null;
    onClose: () => void;
  }>;

const DRAG_TYPES = [
  "application/x-dashai-model",
  "application/x-dashai-explainer",
  "application/x-dashai-report",
  "application/x-dashai-statistical-test",
];

function CenterState({ children }: { children: ReactNode }) {
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 2,
        height: "100%",
        p: 8,
        textAlign: "center",
      }}
    >
      {children}
    </Box>
  );
}

export default function SessionVisualization() {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const tour = useTourContext() as TourContextShape | null;
  const params = useParams();
  const navigate = useNavigate();
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [highlightedRunId, setHighlightedRunId] = useState<number | null>(null);
  const [metricSplit, setMetricSplit] = useState<Split>("train");
  const [view, setView] = useState<"graphs" | "tests">("graphs");
  const [isDragOver, setIsDragOver] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [infoOpen, setInfoOpen] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);

  const {
    selectedSession: session,
    allModels: models,
    allMetrics,
    runs,
    datasets,
    tasks,
    onTrainRun: onTrain,
    onDeleteRun,
    fetchRuns,
    retrainDialogOpen,
    runToRetrain,
    operationsCount,
    handleCancelRetrain,
    handleConfirmRetrain,
    lastAddedRunId,
    clearLastAddedRunId,
    selectModel,
    openExplainerCreator,
    openReportCreator,
    triggerReportRefresh,
    explainerRefreshTrigger,
    triggerExplainerRefresh,
    openStatisticalTest,
  } = useModels() as unknown as SessionContext;

  const strategyKind = useStrategyKind(session?.evaluation_strategy);
  const comparesFolds = (
    useStrategyMetadata(session?.evaluation_strategy)?.result_views ?? []
  ).includes("fold_metrics");
  const usesFullMetrics = strategyKind === STRATEGY_KINDS.FULL;
  const strategyLabel = useComponentDisplayName(session?.evaluation_strategy);

  useEffect(() => {
    setMetricSplit("train");
  }, [session?.id]);

  useEffect(() => {
    const onStart = (event: globalThis.DragEvent) => {
      const types = Array.from(event.dataTransfer?.types ?? []);
      if (DRAG_TYPES.some((type) => types.includes(type))) {
        setIsDragging(true);
      }
    };
    const onEnd = () => {
      setIsDragging(false);
      setIsDragOver(false);
    };
    window.addEventListener("dragstart", onStart);
    window.addEventListener("dragend", onEnd);
    return () => {
      window.removeEventListener("dragstart", onStart);
      window.removeEventListener("dragend", onEnd);
    };
  }, []);

  useEffect(() => {
    const shouldStart = safeSessionStorage.getItem("startModelsSessionTour");
    if (shouldStart === "true" && tour) {
      safeSessionStorage.removeItem("startModelsSessionTour");
      setTimeout(() => tour.startTour(), 1000);
    }
  }, [tour]);

  useEffect(() => {
    if (!comparesFolds) setView("graphs");
  }, [comparesFolds, session?.id]);

  useEffect(() => {
    if (!lastAddedRunId) return undefined;
    const timer = setTimeout(() => {
      document
        .getElementById(`run-card-${lastAddedRunId}`)
        ?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      setHighlightedRunId(lastAddedRunId);
      clearLastAddedRunId();
    }, 100);
    return () => clearTimeout(timer);
  }, [lastAddedRunId, clearLastAddedRunId]);

  useEffect(() => {
    if (!highlightedRunId) return undefined;
    const timer = setTimeout(() => setHighlightedRunId(null), 1000);
    return () => clearTimeout(timer);
  }, [highlightedRunId]);

  const handleRowClick = useCallback((runId: number) => {
    setSelectedRunId(runId);
    document
      .getElementById(`run-card-${runId}`)
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => setSelectedRunId(null), 2000);
  }, []);

  const openRun = useCallback(
    (run: SessionRun) => {
      if (!run?.id || !session) return;
      navigate(`/app/models/sessions/${session.id}/model/${run.id}`);
    },
    [navigate, session],
  );

  const sortedRuns = useMemo(
    () =>
      [...runs].sort(
        (a, b) =>
          new Date(a.created ?? 0).getTime() -
          new Date(b.created ?? 0).getTime(),
      ),
    [runs],
  );

  const activeRun = useMemo(
    () =>
      params.runId
        ? (runs.find((run) => String(run.id) === params.runId) ?? null)
        : null,
    [runs, params.runId],
  );

  const datasetName = useMemo(
    () => datasets.find((dataset) => dataset.id === session?.dataset_id)?.name,
    [datasets, session?.dataset_id],
  );

  const taskName = useMemo(() => {
    const task = tasks.find((item) => item.name === session?.task_name);
    return task?.display_name || session?.task_name || null;
  }, [tasks, session?.task_name]);

  useEffect(() => {
    if (usesFullMetrics) setMetricSplit("full");
    else if (metricSplit === "full") setMetricSplit("test");
  }, [usesFullMetrics, metricSplit, session?.id]);

  const availableSplits = useMemo(() => {
    const hasMetrics = (split: string) =>
      runs.some((run) =>
        [run[`${split}_metrics`], run[`${split}_metrics_unavailable`]].some(
          (values) =>
            values != null && Object.keys(values as object).length > 0,
        ),
      );
    return (["train", "validation", "test"] as const).filter(
      (split) =>
        hasMetrics(split) &&
        (split !== "validation" || hasValidationPartition(session)),
    );
  }, [runs, session]);

  const effectiveSplit: Split =
    availableSplits.length === 0 ||
    (availableSplits as readonly string[]).includes(metricSplit)
      ? metricSplit
      : availableSplits[0];

  const handleTrainWithTour = (run: SessionRun) => {
    onTrain(run);
    if (tour?.run && tour.stepIndex === 5) {
      setTimeout(() => tour.nextStep(), 500);
    }
  };

  const handleDeleteRun = async (run: SessionRun) => {
    await onDeleteRun(run);
    if (params.runId && String(run.id) === params.runId && session) {
      navigate(`/app/models/sessions/${session.id}`);
    }
  };

  const isRunModelReady = useCallback(
    (run: SessionRun) => {
      const model = models.find((item) => item.name === run.model_name);
      if (!model?.metadata?.requires_download) return true;
      const cached = getComponentDownloadState(run.model_name);
      const downloaded = cached?.downloaded ?? Boolean(model.downloaded);
      return downloaded && !cached?.downloading;
    },
    [models],
  );

  const { statuses, loaded } = useCredentialStatuses();
  const preprocessingJobError = usePreprocessingJobError(
    session?.id,
    session?.preprocessing_job_id,
    session?.preprocessing_status === "failed" && !session?.preprocessing_error,
  );
  const isRunModelLocked = useCallback(
    (run: SessionRun) => {
      const model = models.find((item) => item.name === run.model_name);
      return getComponentCredentialState(model ?? {}, statuses, loaded).locked;
    },
    [models, statuses, loaded],
  );

  const handleRunAll = async () => {
    const notStarted = runs.filter((run) => run.status === 0);
    const ready = notStarted.filter(
      (run) => isRunModelReady(run) && !isRunModelLocked(run),
    );
    const skipped = ready.length < notStarted.length;
    const results = await Promise.all(
      ready.map((run) => onTrain(run, { quiet: true })),
    );
    const started = results.filter(Boolean).length;
    if (started > 0) {
      enqueueSnackbar(
        t(
          skipped
            ? "models:message.runsStartedSomeSkipped"
            : "models:message.runsStarted",
          { count: started },
        ),
        { variant: skipped ? "warning" : "success" },
      );
    } else if (skipped) {
      enqueueSnackbar(t("models:message.skippedUnavailableRuns"), {
        variant: "warning",
      });
    }
  };

  if (!session) {
    return (
      <CenterState>
        <Typography variant="h5" component="p">
          {t("models:label.noSessionSelected")}
        </Typography>
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          {t("models:label.selectSessionToViewModels")}
        </Typography>
      </CenterState>
    );
  }

  const hasPreprocessing = (session.preprocessing?.steps ?? []).length > 0;
  if (hasPreprocessing && session.preprocessing_status === "failed") {
    return (
      <Box sx={{ px: 4, pt: 4 }}>
        <ModelsBreadcrumbs />
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineRoundedIcon}
          title={t("models:label.preprocessingFailed")}
        >
          {redactPaths(
            session.preprocessing_error || preprocessingJobError || "",
          )}
        </Callout>
      </Box>
    );
  }
  if (hasPreprocessing && session.preprocessing_status === "cancelled") {
    return (
      <Box sx={{ px: 4, pt: 4 }}>
        <ModelsBreadcrumbs />
        <Callout
          tone={theme.palette.cancelled.text}
          Icon={DoNotDisturbOnOutlinedIcon}
          title={t("models:label.preprocessingCancelled")}
        >
          <Typography
            variant="subtitle2"
            sx={{ mt: 1, color: "text.secondary" }}
          >
            {t("models:message.preprocessingCancelledHint")}
          </Typography>
        </Callout>
      </Box>
    );
  }
  if (hasPreprocessing && session.preprocessing_status === "pending") {
    return (
      <Box
        sx={{
          px: 4,
          pt: 4,
          height: "100%",
          display: "flex",
          flexDirection: "column",
        }}
      >
        <ModelsBreadcrumbs />
        <Box
          role="status"
          sx={{
            flex: 1,
            minHeight: 220,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 3,
            mb: 4,
            border: `1px dashed ${theme.palette.ui.borderMed}`,
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
          }}
        >
          <CircularProgress size={28} />
          <Typography variant="body1" sx={{ fontWeight: 600 }}>
            <LoadingText>
              {t("models:label.preprocessingInProgress")}
            </LoadingText>
          </Typography>
        </Box>
      </Box>
    );
  }

  const acceptsDrag = (event: DragEvent<HTMLDivElement>) => {
    const types = Array.from(event.dataTransfer.types);
    if (types.includes("Files")) event.preventDefault();
    return DRAG_TYPES.some((type) => types.includes(type));
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    const types = Array.from(event.dataTransfer.types);
    const isModel = types.includes("application/x-dashai-model");
    const isExplainer = types.includes("application/x-dashai-explainer");
    const isTest = types.includes("application/x-dashai-statistical-test");
    const isReport = types.includes("application/x-dashai-report");
    if (!isModel && !isExplainer && !isTest && !isReport) return;
    event.preventDefault();
    setIsDragOver(false);
    try {
      if (isExplainer) {
        const explainer = JSON.parse(
          event.dataTransfer.getData("application/x-dashai-explainer"),
        );
        if (explainer?.name) openExplainerCreator(explainer);
      } else if (isTest) {
        const test = JSON.parse(
          event.dataTransfer.getData("application/x-dashai-statistical-test"),
        );
        if (test?.name) openStatisticalTest(test);
      } else if (isReport) {
        const report = JSON.parse(
          event.dataTransfer.getData("application/x-dashai-report"),
        );
        if (report?.name) {
          if (hasConfigurableParameters(report) || !activeRun) {
            openReportCreator(report);
          } else {
            createAndRunReport({
              runId: activeRun.id,
              reportName: report.name,
              t,
              enqueueSnackbar,
              onCreated: triggerReportRefresh,
            }).catch((error) => {
              console.error("Error creating report:", error);
              enqueueSnackbar(t("reports:error.create"), { variant: "error" });
            });
          }
        }
      } else {
        const model = JSON.parse(
          event.dataTransfer.getData("application/x-dashai-model"),
        );
        if (model?.name) selectModel(model);
      }
    } catch {
      return;
    }
  };

  const facts = [
    t("models:label.modelCount", { count: sortedRuns.length }),
    datasetName ? `${t("common:dataset")} ${datasetName}` : null,
    taskName,
    strategyLabel,
  ].filter((item): item is string => Boolean(item));

  const splitOptions = availableSplits.map((split) => ({
    value: split,
    label: t(`common:${split}`),
  }));

  return (
    <>
      <Box
        data-session-viz
        onDragOver={(event) => {
          if (!acceptsDrag(event)) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
        }}
        onDragEnter={(event) => {
          if (!acceptsDrag(event)) return;
          event.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={(event) => {
          const related = event.relatedTarget as Node | null;
          if (!related || !event.currentTarget.contains(related)) {
            setIsDragOver(false);
          }
        }}
        onDrop={handleDrop}
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          overflow: "auto",
          position: "relative",
          outline: isDragOver
            ? `2px dashed ${theme.palette.primary.main}`
            : isDragging
              ? `2px dashed ${theme.palette.ui.borderDark}`
              : "none",
          outlineOffset: -6,
          borderRadius: `${theme.layout.radius.sheet}px`,
          transition: "outline-color 0.15s",
        }}
      >
        {isDragging && (
          <Box
            sx={{
              position: "absolute",
              inset: 0,
              zIndex: 10,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              bgcolor: isDragOver
                ? alpha(theme.palette.primary.main, 0.08)
                : alpha(theme.palette.text.primary, 0.03),
              pointerEvents: "none",
              transition: "background-color 0.15s",
            }}
          >
            <Typography
              variant="h5"
              component="p"
              sx={{ color: isDragOver ? "primary.main" : "text.secondary" }}
            >
              {t("models:label.dropModelHere")}
            </Typography>
          </Box>
        )}
        {params.runId ? (
          activeRun ? (
            <ModelDetailView
              run={activeRun}
              models={models}
              session={session}
              onTrain={handleTrainWithTour}
              onDelete={handleDeleteRun}
              explainerRefreshTrigger={explainerRefreshTrigger}
              onOperationsRefresh={triggerExplainerRefresh}
              existingRuns={runs}
              onRefresh={fetchRuns}
            />
          ) : (
            <Box sx={{ px: 4, pt: 4 }}>
              <ModelsBreadcrumbs />
              <CenterState>
                <Typography
                  variant="subtitle1"
                  sx={{ color: "text.secondary" }}
                >
                  {t("models:label.runNotFound")}
                </Typography>
              </CenterState>
            </Box>
          )
        ) : (
          <Box
            sx={{
              px: 4,
              pt: 4,
              pb: 6,
              display: "flex",
              flexDirection: "column",
              gap: 5,
            }}
          >
            <Box>
              <ModelsBreadcrumbs />
              <Box
                sx={{
                  display: "flex",
                  alignItems: "flex-start",
                  justifyContent: "space-between",
                  flexWrap: "wrap",
                  gap: 3,
                }}
              >
                <Box sx={{ minWidth: 0, flex: "1 1 260px" }}>
                  <Typography
                    component="h1"
                    variant="h2"
                    sx={{ mb: 0.75, overflowWrap: "anywhere" }}
                  >
                    {session.name}
                  </Typography>
                  <FactLine items={facts} />
                </Box>
                <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
                  <HeaderAction
                    label={t("common:sessionInformation")}
                    onClick={() => setInfoOpen(true)}
                  >
                    <InfoOutlinedIcon />
                  </HeaderAction>
                  <HeaderAction
                    label={t("models:button.exportSession")}
                    onClick={() => setExportOpen(true)}
                  >
                    <IosShareRoundedIcon />
                  </HeaderAction>
                  {runs.length > 0 && (
                    <Box
                      component="button"
                      type="button"
                      disabled={!runs.some((run) => run.status === 0)}
                      onClick={handleRunAll}
                      sx={dashButtonSx(theme, "primary")}
                    >
                      <PlayArrowRoundedIcon />
                      {t("models:button.runAll")}
                    </Box>
                  )}
                </Box>
              </Box>
            </Box>

            <SessionSection
              label={t("models:session.runs")}
              count={sortedRuns.length}
              dataTour="run-cards-section"
            >
              {runs.length === 0 ? (
                <Box
                  sx={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: 1.5,
                    minHeight: 220,
                    px: 6,
                    textAlign: "center",
                    border: `1px dashed ${theme.palette.ui.borderMed}`,
                    borderRadius: `${theme.layout.radius.surface}px`,
                    ...logoPatternSx(theme),
                  }}
                >
                  <EmptyStateMark sx={{ mb: 0.5 }} />
                  <Typography variant="h5" component="p">
                    {t("models:label.noRunsYet")}
                  </Typography>
                  <Typography
                    variant="subtitle2"
                    sx={{ color: "text.secondary", maxWidth: 360 }}
                  >
                    {t("models:session.emptyHint")}
                  </Typography>
                </Box>
              ) : (
                <Box
                  sx={{
                    display: "grid",
                    gap: 3,
                    gridTemplateColumns:
                      "repeat(auto-fill, minmax(360px, 1fr))",
                  }}
                >
                  {sortedRuns.map((run, index) => {
                    const isLast = index === sortedRuns.length - 1;
                    return (
                      <Box
                        key={run.id}
                        id={`run-card-${run.id}`}
                        data-tour={isLast ? "first-run-card" : undefined}
                        sx={{
                          scrollMarginTop: "20px",
                          scrollMarginBottom: "20px",
                          transition: `transform ${theme.layout.motion.slow} ${theme.layout.motion.easing}`,
                          ...(selectedRunId === run.id && {
                            transform: "scale(1.02)",
                          }),
                        }}
                      >
                        <RunCard
                          run={run}
                          models={models}
                          session={session}
                          existingRuns={runs}
                          onTrain={handleTrainWithTour}
                          onDelete={handleDeleteRun}
                          onRefresh={fetchRuns}
                          onOpen={() => openRun(run)}
                          highlighted={highlightedRunId === run.id}
                          trainTour={isLast}
                        />
                      </Box>
                    );
                  })}
                </Box>
              )}
            </SessionSection>

            {runs.length > 0 && (
              <SessionSection
                label={t("models:label.modelComparison")}
                dataTour="model-comparison-panel"
                actions={
                  !usesFullMetrics && splitOptions.length > 0 ? (
                    <Box sx={{ width: splitOptions.length * 100 }}>
                      <SegmentedControl
                        ariaLabel={t("models:session.metricSplit")}
                        options={splitOptions}
                        value={effectiveSplit}
                        onChange={(value) => setMetricSplit(value as Split)}
                      />
                    </Box>
                  ) : null
                }
              >
                <Suspense fallback={<RouteFallback />}>
                  <ModelComparisonTable
                    runs={runs}
                    onTrain={onTrain}
                    onViewDetails={openRun}
                    onDelete={onDeleteRun}
                    onRowClick={handleRowClick}
                    metricSplit={effectiveSplit}
                  />
                </Suspense>
              </SessionSection>
            )}

            {runs.length > 0 && (
              <SessionSection
                label={
                  view === "tests"
                    ? t("models:label.savedTests")
                    : t("common:graphs")
                }
                actions={
                  comparesFolds ? (
                    <Box sx={{ width: 240 }}>
                      <SegmentedControl
                        ariaLabel={t("models:session.comparisonView")}
                        options={[
                          { value: "graphs", label: t("common:graphs") },
                          {
                            value: "tests",
                            label: t("models:label.savedTests"),
                          },
                        ]}
                        value={view}
                        onChange={(value) =>
                          setView(value as "graphs" | "tests")
                        }
                      />
                    </Box>
                  ) : null
                }
              >
                {view === "graphs" ? (
                  <Box
                    sx={{
                      border: `1px solid ${theme.palette.ui.border}`,
                      borderRadius: `${theme.layout.radius.surface}px`,
                      overflow: "hidden",
                    }}
                  >
                    <ResultsGraphs
                      runs={runs}
                      selectedSplit={effectiveSplit}
                      onSplitChange={setMetricSplit}
                      metrics={allMetrics}
                    />
                  </Box>
                ) : (
                  <StatisticalTestTable session={session} />
                )}
              </SessionSection>
            )}
          </Box>
        )}
      </Box>

      <RetrainConfirmDialog
        open={retrainDialogOpen}
        onClose={handleCancelRetrain}
        onConfirm={handleConfirmRetrain}
        run={runToRetrain}
        operationsCount={operationsCount}
      />
      {infoOpen && (
        <InfoSessionModal
          sessionData={session}
          datasets={datasets}
          tasks={tasks}
          open
          onClose={() => setInfoOpen(false)}
        />
      )}
      <ExportSessionDialog
        open={exportOpen}
        sessionId={exportOpen ? session.id : null}
        onClose={() => setExportOpen(false)}
      />
    </>
  );
}
