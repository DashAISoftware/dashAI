import {
  memo,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type ReactNode,
  type RefObject,
} from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import AnalyticsOutlinedIcon from "@mui/icons-material/AnalyticsOutlined";
import TransformIcon from "@mui/icons-material/Transform";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import LoadingText from "../../shared/LoadingText";
import { describeItemScope as describeItemScopeJs } from "../documentNotebook/documentItems";
import { iconTileSx } from "../../../styles/surfaces";
import OperationCard, {
  OperationAction,
} from "../../models/runResults/OperationCard";
import OperationState from "../../models/runResults/OperationState";
import {
  InfoGrid,
  InfoHeading,
  ParamGrid,
  formatParamValue,
} from "../../models/session/InfoSheet";
import { fieldTitle as fieldTitleJs } from "../../../utils/schema";
import type { SpecCellData } from "../../shared/SpecSheet";
import { getJobDetails, getJobs } from "../../../api/job";
import ExplorerInfoModal from "../explorer/ExplorerInfoModal";
import { getComponentById } from "../../../api/component";
import {
  getExplorerById,
  resetExplorerResults,
  updateExplorerResults,
} from "../../../api/explorer";
import { getConverterById } from "../../../api/converter";
import { categoryLabels } from "../../../utils/cellText";
import relabelArtifact from "../../../utils/categoryArtifact";
import redactPaths from "../../../utils/redactPaths";
import plotlyStackedHeight from "../../../utils/plotlyStackedHeight";
import { usePlotReady } from "../../shared/LazyPlot";
import {
  ArtifactViewer,
  STEP_CANCELLED,
  STEP_FAILED,
  STEP_FINISHED,
  isActiveStatus,
  stepName,
  useExplorerResults,
  useStepsContext,
  type Artifact,
  type NotebookStep,
} from "./notebookTypes";
import {
  forgetCardHeight,
  readCardHeight,
  rememberCardHeight,
} from "./cardHeights";

const describeItemScope = describeItemScopeJs as unknown as (
  t: unknown,
  column: unknown,
) => string;

const fieldTitle = fieldTitleJs as unknown as (
  title: string | undefined,
  key: string,
) => string;

const MIN_PLOT_HEIGHT = 160;
export const EXPLORER_CARD_HEIGHT = 520;
const PLOT_MOUNT_MARGIN_PX = 100;
const PLOT_MOUNT_MARGIN = `${PLOT_MOUNT_MARGIN_PX}px 0px`;

function isInView(node: HTMLElement): boolean {
  const rect = node.getBoundingClientRect();
  if (rect.width === 0 && rect.height === 0) return false;
  let top = -PLOT_MOUNT_MARGIN_PX;
  let bottom = window.innerHeight + PLOT_MOUNT_MARGIN_PX;
  for (
    let element = node.parentElement;
    element && element !== document.body;
    element = element.parentElement
  ) {
    if (getComputedStyle(element).overflowY !== "visible") {
      const clip = element.getBoundingClientRect();
      top = Math.max(top, clip.top);
      bottom = Math.min(bottom, clip.bottom);
    }
  }
  return rect.top <= bottom && rect.bottom >= top;
}

function useSeenOnce(
  ref: RefObject<HTMLElement | null>,
  active: boolean,
): boolean {
  const [seen, setSeen] = useState(
    () => typeof IntersectionObserver === "undefined",
  );
  useEffect(() => {
    const node = ref.current;
    if (!active || seen || !node) return undefined;
    if (isInView(node)) {
      setSeen(true);
      return undefined;
    }
    const frame = requestAnimationFrame(() => {
      if (isInView(node)) setSeen(true);
    });
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[entries.length - 1]?.isIntersecting) setSeen(true);
      },
      { rootMargin: PLOT_MOUNT_MARGIN },
    );
    observer.observe(node);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, [ref, active, seen]);
  return seen;
}

interface ComponentInfo {
  display_name?: string;
  description?: string;
  schema?: { properties?: Record<string, { title?: string }> };
  [key: string]: unknown;
}

function useStepRuntime(
  step: NotebookStep,
  onStatusChange: (id: number, status: number) => void,
) {
  const [component, setComponent] = useState<ComponentInfo>({});
  const componentName =
    step.type === "explorer" ? step.exploration_type : step.converter;

  useEffect(() => {
    if (!componentName) return undefined;
    let cancelled = false;
    (
      getComponentById(
        componentName as never,
      ) as unknown as Promise<ComponentInfo>
    )
      .then((result) => {
        if (!cancelled) setComponent(result ?? {});
      })
      .catch((error) => console.error("Failed to fetch component:", error));
    return () => {
      cancelled = true;
    };
  }, [componentName]);

  useEffect(() => {
    if (!isActiveStatus(step.status)) return undefined;
    const fetchStatus = (step.type === "explorer"
      ? getExplorerById
      : getConverterById) as unknown as (
      id: number,
    ) => Promise<{ id: number; status: number }>;
    const interval = setInterval(async () => {
      try {
        const updated = await fetchStatus(step.id);
        if (updated.status !== step.status)
          onStatusChange(updated.id, updated.status);
        if (!isActiveStatus(updated.status)) clearInterval(interval);
      } catch (error) {
        console.error("Failed to fetch step status:", error);
        if (
          (error as { response?: { status?: number } }).response?.status === 404
        )
          clearInterval(interval);
      }
    }, 1500);
    return () => clearInterval(interval);
  }, [step.id, step.status, step.type, onStatusChange]);

  return component;
}

function StepLeading({
  index,
  Icon,
  tone,
}: {
  index: number;
  Icon: ComponentType<SvgIconProps>;
  tone: string;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 2.5 }}>
      <Typography
        variant="code"
        component="span"
        aria-label={t("datasets:notebook.stepNumber", { index })}
        sx={{
          minWidth: 22,
          fontWeight: 600,
          color: "text.secondary",
        }}
      >
        {String(index).padStart(2, "0")}
      </Typography>
      <Box sx={iconTileSx(theme, tone, 30)}>
        <Icon sx={{ fontSize: 17 }} />
      </Box>
    </Box>
  );
}

function StepKind({ children }: { children: ReactNode }) {
  return (
    <Typography variant="body2" sx={{ color: "text.secondary" }}>
      {children}
    </Typography>
  );
}

function BusyBox({ label, children }: { label: string; children?: ReactNode }) {
  const theme = useTheme();
  return (
    <Box
      role="status"
      aria-busy="true"
      sx={{
        position: "relative",
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        border: `1px solid ${theme.palette.ui.border}`,
        borderRadius: 1,
        bgcolor: theme.palette.ui.box,
      }}
    >
      <CircularProgress aria-label={label} />
      {children && (
        <Box
          aria-hidden
          sx={{
            position: "absolute",
            top: "calc(50% + 32px)",
            left: 0,
            right: 0,
            px: 4,
            textAlign: "center",
            fontSize: "subtitle2.fontSize",
            color: "text.secondary",
          }}
        >
          {children}
        </Box>
      )}
    </Box>
  );
}

interface JobRecord {
  id: string;
  task_type?: string;
  job_name?: string;
  status?: string;
}

interface JobDetails {
  entity_type?: string;
  entity_id?: number;
  error?: string | null;
}

function useExplorerJobError(step: NotebookStep, failed: boolean) {
  const [error, setError] = useState<string | null>(null);
  const explorerType = step.exploration_type;

  useEffect(() => {
    setError(null);
    if (!failed || step.type !== "explorer" || !explorerType) return undefined;
    let active = true;
    (async () => {
      try {
        const jobs = (await getJobs()) as unknown as JobRecord[];
        const candidates = (Array.isArray(jobs) ? jobs : []).filter(
          (job) =>
            job.task_type === "ExplorerJob" &&
            job.status === "error" &&
            job.job_name === `Explore: ${explorerType}`,
        );
        for (const job of candidates) {
          if (!active) return;
          const details = (await getJobDetails(
            job.id,
          )) as unknown as JobDetails;
          if (
            details?.entity_type === "explorer" &&
            details.entity_id === step.id
          ) {
            const text = details.error?.trim();
            if (active) setError(text ? redactPaths(text) : null);
            return;
          }
        }
      } catch (lookupError) {
        console.error("Failed to fetch explorer job error:", lookupError);
      }
    })();
    return () => {
      active = false;
    };
  }, [failed, step.id, step.type, explorerType]);

  return error;
}

function useConverterJobError(step: NotebookStep, failed: boolean) {
  const [error, setError] = useState<string | null>(null);
  const knownHueyId = typeof step.huey_id === "string" ? step.huey_id : null;

  useEffect(() => {
    setError(null);
    if (!failed || step.type !== "converter") return undefined;
    let active = true;
    (async () => {
      try {
        let hueyId = knownHueyId;
        if (!hueyId) {
          const converter = (await getConverterById(
            step.id as never,
          )) as unknown as { huey_id?: string | null };
          hueyId = converter?.huey_id ?? null;
        }
        if (!hueyId || !active) return;
        const details = (await getJobDetails(hueyId)) as unknown as JobDetails;
        if (
          active &&
          details?.entity_type === "converter" &&
          details.entity_id === step.id
        ) {
          const text = details.error?.trim();
          setError(text ? redactPaths(text) : null);
        }
      } catch (lookupError) {
        console.error("Failed to fetch converter job error:", lookupError);
      }
    })();
    return () => {
      active = false;
    };
  }, [failed, step.id, step.type, knownHueyId]);

  return error;
}

interface CardProps {
  step: NotebookStep;
  index: number;
  highlighted: boolean;
  onDelete: (step: NotebookStep) => void;
  onStatusChange: (
    id: number,
    status: number,
    type: NotebookStep["type"],
  ) => void;
  documentMode?: boolean;
}

export const ExplorerCard = memo(function ExplorerCard({
  step,
  index,
  highlighted,
  onDelete,
  onStatusChange,
}: CardProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const statusChange = useCallback(
    (id: number, status: number) => onStatusChange(id, status, "explorer"),
    [onStatusChange],
  );
  const component = useStepRuntime(step, statusChange);
  const {
    loading: resultsLoading,
    artifact,
    error,
    fetchExplorerResults,
  } = useExplorerResults(step);
  const { columnTypes } = useStepsContext();
  const toDisplay = useMemo(() => {
    const labels = categoryLabels(columnTypes);
    const floatColumns = Object.keys(columnTypes ?? {}).filter(
      (column) => columnTypes[column]?.type === "Float",
    );
    return (shown: Artifact) => relabelArtifact(shown, labels, floatColumns);
  }, [columnTypes]);
  const isPlot = artifact?.type === "plotly";
  const plotReady = usePlotReady(isPlot);
  const loading =
    resultsLoading || (!artifact && !error) || (isPlot && !plotReady);
  const [infoOpen, setInfoOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const cardHeightRef = useRef(EXPLORER_CARD_HEIGHT);
  const [plotHeight, setPlotHeight] = useState<number | null>(null);
  const [outerChrome, setOuterChrome] = useState<number | null>(null);
  const innerChrome = parseFloat(theme.spacing(3)) * 2 + 2;
  const stackedHeight = useMemo(
    () =>
      artifact?.type === "plotly"
        ? plotlyStackedHeight(artifact.payload)
        : null,
    [artifact],
  );
  const heightKey = `${step.id}:${step.created}`;
  const measuredHeight =
    stackedHeight != null && outerChrome != null
      ? Math.max(
          EXPLORER_CARD_HEIGHT,
          Math.round(stackedHeight + innerChrome + outerChrome),
        )
      : null;
  const rememberedHeight = readCardHeight(heightKey);
  const cardHeight =
    artifact && stackedHeight == null
      ? EXPLORER_CARD_HEIGHT
      : (measuredHeight ??
        (rememberedHeight != null
          ? Math.max(EXPLORER_CARD_HEIGHT, rememberedHeight)
          : EXPLORER_CARD_HEIGHT));

  useEffect(() => {
    if (!artifact) return;
    if (stackedHeight == null) forgetCardHeight(heightKey);
    else if (measuredHeight != null)
      rememberCardHeight(heightKey, measuredHeight);
  }, [artifact, stackedHeight, measuredHeight, heightKey]);

  useLayoutEffect(() => {
    cardHeightRef.current = cardHeight;
  }, [cardHeight]);

  useEffect(() => {
    const element = bodyRef.current;
    if (!element || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(([entry]) => {
      const bodyHeight = entry.contentRect.height;
      setOuterChrome(Math.round(cardHeightRef.current - bodyHeight));
      setPlotHeight(
        Math.max(MIN_PLOT_HEIGHT, Math.round(bodyHeight - innerChrome)),
      );
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [innerChrome, step.status]);

  const handleSaveEdit = useCallback(
    async (figure: unknown) => {
      if (!artifact) return;
      try {
        await updateExplorerResults(
          step.id as never,
          artifact.index as never,
          figure as never,
        );
        await fetchExplorerResults();
        enqueueSnackbar(
          t("datasets:message.explorerResultsUpdatedSuccessfully"),
          {
            variant: "success",
          },
        );
      } catch (saveError) {
        console.error("Failed to update explorer results:", saveError);
        enqueueSnackbar(t("datasets:error.failedToUpdateExplorerResults"), {
          variant: "error",
        });
        throw saveError;
      }
    },
    [step.id, artifact, fetchExplorerResults, enqueueSnackbar, t],
  );

  const handleResetEdit = useCallback(async () => {
    if (!artifact) return;
    try {
      await resetExplorerResults(step.id as never, artifact.index as never);
      await fetchExplorerResults();
      enqueueSnackbar(
        t("datasets:message.explorerResultsRestoredSuccessfully"),
        {
          variant: "success",
        },
      );
    } catch (resetError) {
      console.error("Failed to reset explorer results:", resetError);
      enqueueSnackbar(t("datasets:error.failedToResetExplorerResults"), {
        variant: "error",
      });
    }
  }, [step.id, artifact, fetchExplorerResults, enqueueSnackbar, t]);

  const title = stepName(
    step,
    component.display_name,
    t("datasets:unknownComponent"),
  );
  const finished = step.status === STEP_FINISHED;
  const failed = step.status === STEP_FAILED;
  const cancelled = step.status === STEP_CANCELLED;
  const running = !finished && !failed && !cancelled;
  const canExpand = finished && !loading && !error && Boolean(artifact);
  const jobError = useExplorerJobError(step, failed);
  const seen = useSeenOnce(bodyRef, finished);

  return (
    <OperationCard
      title={title}
      status={step.status}
      meta={<StepKind>{t("datasets:notebook.exploration")}</StepKind>}
      leading={
        <StepLeading
          index={index}
          Icon={AnalyticsOutlinedIcon}
          tone={theme.palette.primary.main}
        />
      }
      highlighted={highlighted}
      className="explorer-box"
      height={finished || running ? cardHeight : undefined}
      canExpand={canExpand}
      onExpand={() => setExpanded(true)}
      actions={
        finished && (
          <OperationAction
            label={t("common:info")}
            onClick={() => setInfoOpen(true)}
          >
            <InfoOutlinedIcon />
          </OperationAction>
        )
      }
      onDelete={
        finished || failed || cancelled ? () => onDelete(step) : undefined
      }
    >
      {finished || running ? (
        <Box
          ref={bodyRef}
          sx={{ flex: 1, minWidth: 0, minHeight: 0, overflow: "hidden" }}
        >
          {running ? (
            <BusyBox label={t("common:processing")}>
              <LoadingText>{t("common:processing")}</LoadingText>
            </BusyBox>
          ) : (
            <>
              {(loading || (isPlot && !seen && !expanded)) && (
                <BusyBox label={t("common:loading")} />
              )}
              {!loading && Boolean(error) && (
                <OperationState kind="empty">
                  {t("datasets:error.explorerResultsUnavailable")}
                </OperationState>
              )}
              {!loading &&
                !error &&
                artifact &&
                plotHeight != null &&
                (seen || expanded) && (
                  <ArtifactViewer
                    artifact={artifact}
                    onSaveEdit={handleSaveEdit}
                    onResetEdit={handleResetEdit}
                    canReset={Boolean(artifact.overridden)}
                    height={plotHeight}
                    expandTitle={title}
                    expanded={expanded}
                    onExpandedChange={setExpanded}
                    toDisplay={toDisplay}
                  />
                )}
            </>
          )}
        </Box>
      ) : failed ? (
        <OperationState kind="failed" detail={jobError}>
          {t("datasets:error.explorerFailed")}
        </OperationState>
      ) : (
        <OperationState kind="cancelled">
          {t("datasets:message.explorerCancelled")}
        </OperationState>
      )}
      {infoOpen && (
        <ExplorerInfoModal
          open={infoOpen}
          onClose={() => setInfoOpen(false)}
          explorer={step}
          explorerComponent={component}
        />
      )}
    </OperationCard>
  );
});

export const ConverterCard = memo(function ConverterCard({
  step,
  index,
  highlighted,
  onDelete,
  onStatusChange,
  documentMode = false,
}: CardProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const statusChange = useCallback(
    (id: number, status: number) => onStatusChange(id, status, "converter"),
    [onStatusChange],
  );
  const component = useStepRuntime(step, statusChange);
  const title = stepName(
    step,
    component.display_name,
    t("datasets:unknownComponent"),
  );
  const finished = step.status === STEP_FINISHED;
  const failed = step.status === STEP_FAILED;
  const cancelled = step.status === STEP_CANCELLED;
  const jobError = useConverterJobError(step, failed);
  const scope = step.parameters?.scope;
  const columns = scope?.columns ?? [];
  const rows = scope?.rows ?? [];
  const target = step.parameters?.target?.columnName;
  const rawParams = step.parameters?.params;
  const params =
    rawParams && typeof rawParams === "object"
      ? (rawParams as Record<string, unknown>)
      : {};
  const properties = component.schema?.properties ?? {};
  const cells: SpecCellData[] = documentMode
    ? [
        {
          key: "items",
          label: t("datasets:documentNotebook.items"),
          value: (
            <Box component="span" sx={{ whiteSpace: "pre-line" }}>
              {columns.map((column) => describeItemScope(t, column)).join("\n")}
            </Box>
          ),
          wide: true,
        },
      ]
    : [
        {
          key: "target",
          label: t("datasets:label.targetColumn"),
          value: target || t("common:none"),
        },
        {
          key: "columns",
          label: t("datasets:label.scopeColumns"),
          value:
            columns.length === 0
              ? t("common:all")
              : columns.map((column) => column.columnName).join(", "),
        },
        {
          key: "rows",
          label: t("datasets:label.scopeRows"),
          value:
            rows.length === 0
              ? t("common:all")
              : rows.map((row) => Number(row) - 1).join(", "),
        },
      ];

  return (
    <OperationCard
      title={title}
      status={step.status}
      meta={<StepKind>{t("datasets:notebook.transformation")}</StepKind>}
      leading={
        <StepLeading
          index={index}
          Icon={TransformIcon}
          tone={theme.palette.accent.teal}
        />
      }
      highlighted={highlighted}
      className="converter-box"
      onDelete={
        finished || failed || cancelled ? () => onDelete(step) : undefined
      }
    >
      {finished ? (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
          {component.description && (
            <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
              {component.description}
            </Typography>
          )}
          {step.parameters && <InfoGrid cells={cells} minCellWidth={160} />}
          {Object.keys(params).length > 0 && (
            <Box>
              <InfoHeading>{t("common:parameters")}</InfoHeading>
              <ParamGrid
                params={params}
                minCellWidth={160}
                label={(key) => fieldTitle(properties[key]?.title, key)}
                shown={(_, value) =>
                  value === null || value === undefined
                    ? t("common:none")
                    : formatParamValue(value)
                }
              />
            </Box>
          )}
        </Box>
      ) : failed ? (
        <OperationState kind="failed" detail={jobError}>
          {t("datasets:error.converterFailed")}
        </OperationState>
      ) : cancelled ? (
        <OperationState kind="cancelled">
          {t("datasets:message.converterCancelled")}
        </OperationState>
      ) : (
        <OperationState kind="running">
          <LoadingText>{t("common:processing")}</LoadingText>
        </OperationState>
      )}
    </OperationCard>
  );
});
