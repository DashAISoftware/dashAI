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
} from "react";
import {
  Box,
  CircularProgress,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, keyframes, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import AnalyticsOutlinedIcon from "@mui/icons-material/AnalyticsOutlined";
import TransformIcon from "@mui/icons-material/Transform";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import OpenInFullIcon from "@mui/icons-material/OpenInFull";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import LoadingText from "../../shared/LoadingText";
import { describeItemScope as describeItemScopeJs } from "../documentNotebook/documentItems";
import { iconTileSx } from "../../../styles/surfaces";
import { getComponentById } from "../../../api/component";
import {
  getExplorerById,
  resetExplorerResults,
  updateExplorerResults,
} from "../../../api/explorer";
import { getConverterById } from "../../../api/converter";
import plotlyStackedHeight from "../../../utils/plotlyStackedHeight";
import {
  ArtifactViewer,
  ExplorerInfoModal,
  RunStatusDot,
  STEP_CANCELLED,
  STEP_FAILED,
  STEP_FINISHED,
  getConverterStatus,
  getExplorerStatus,
  isActiveStatus,
  stepName,
  useExplorerResults,
  type NotebookStep,
} from "./notebookTypes";

const describeItemScope = describeItemScopeJs as unknown as (
  t: unknown,
  column: unknown,
) => string;

const MIN_PLOT_HEIGHT = 160;
export const EXPLORER_CARD_HEIGHT = 520;

const highlight = (color: string) => keyframes`
  0% { box-shadow: none; }
  20% { box-shadow: 0 0 0 3px ${alpha(color, 0.6)}, 0 0 24px 6px ${alpha(
    color,
    0.18,
  )}; }
  100% { box-shadow: none; }
`;

interface ComponentInfo {
  display_name?: string;
  description?: string;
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

interface StepShellProps {
  index: number;
  step: NotebookStep;
  title: string;
  statusLabel: string;
  Icon: ComponentType<SvgIconProps>;
  tone: string;
  actions: ReactNode;
  highlighted: boolean;
  fixedHeight?: number;
  className: string;
  children: ReactNode;
}

function StepShell({
  index,
  step,
  title,
  statusLabel,
  Icon,
  tone,
  actions,
  highlighted,
  fixedHeight,
  className,
  children,
}: StepShellProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const active = isActiveStatus(step.status);
  return (
    <Box
      component="article"
      className={className}
      aria-label={title}
      sx={{
        display: "flex",
        flexDirection: "column",
        height: fixedHeight,
        bgcolor: "background.paper",
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        animation: highlighted
          ? `${highlight(theme.palette.primary.main)} 4s ease-in-out forwards`
          : "none",
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2.5,
          px: 3.5,
          py: 2.5,
          borderBottom: `1px solid ${theme.palette.divider}`,
          flexShrink: 0,
        }}
      >
        <Typography
          component="span"
          aria-label={t("datasets:notebook.stepNumber", { index })}
          sx={{
            minWidth: 22,
            fontFamily: '"Geist Mono", monospace',
            fontSize: 11.5,
            fontWeight: 600,
            color: "text.secondary",
          }}
        >
          {String(index).padStart(2, "0")}
        </Typography>
        <Box sx={iconTileSx(theme, tone, 30)}>
          <Icon sx={{ fontSize: 17 }} />
        </Box>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography noWrap sx={{ fontSize: 14, fontWeight: 700 }}>
            {title}
          </Typography>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
            <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
              {step.type === "explorer"
                ? t("datasets:notebook.exploration")
                : t("datasets:notebook.transformation")}
            </Typography>
            <Box
              sx={{ display: "inline-flex", alignItems: "center", gap: 0.75 }}
            >
              <RunStatusDot
                status={step.status}
                colorKey={active ? "info" : undefined}
              />
              <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                {statusLabel}
              </Typography>
            </Box>
          </Box>
        </Box>
        <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
          {actions}
        </Box>
      </Box>
      {children}
    </Box>
  );
}

function StepMessage({
  kind,
  children,
}: {
  kind: "running" | "failed" | "cancelled";
  children: ReactNode;
}) {
  const theme = useTheme();
  const borderTone =
    kind === "failed"
      ? alpha(theme.palette.error.main, 0.5)
      : kind === "cancelled"
        ? alpha(theme.palette.cancelled.main, 0.7)
        : theme.palette.ui.borderMed;
  return (
    <Box
      role="status"
      sx={{
        flex: 1,
        minHeight: 120,
        m: 3,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 2,
        borderRadius: `${theme.layout.radius.control}px`,
        border: `1px dashed ${borderTone}`,
        color: kind === "failed" ? "error.main" : "text.secondary",
      }}
    >
      {kind === "running" ? (
        <CircularProgress size={18} />
      ) : kind === "cancelled" ? (
        <DoNotDisturbOnOutlinedIcon
          sx={{ fontSize: 18, color: theme.palette.cancelled.text }}
        />
      ) : (
        <ErrorOutlineIcon sx={{ fontSize: 18 }} />
      )}
      <Typography sx={{ fontSize: 13 }}>{children}</Typography>
    </Box>
  );
}

function DeleteAction({
  label,
  onClick,
}: {
  label: string;
  onClick: () => void;
}) {
  const theme = useTheme();
  return (
    <Tooltip title={label}>
      <IconButton
        size="small"
        aria-label={label}
        onClick={onClick}
        sx={{
          borderRadius: `${theme.layout.radius.control}px`,
          color: "text.secondary",
          "&:hover": { color: "error.main" },
        }}
      >
        <DeleteOutlineIcon fontSize="small" />
      </IconButton>
    </Tooltip>
  );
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
  const { loading, artifact, error, fetchExplorerResults } =
    useExplorerResults(step);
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
  const cardHeight =
    stackedHeight != null && outerChrome != null
      ? Math.max(
          EXPLORER_CARD_HEIGHT,
          Math.round(stackedHeight + innerChrome + outerChrome),
        )
      : EXPLORER_CARD_HEIGHT;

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
  const canExpand = finished && !loading && !error && Boolean(artifact);

  return (
    <StepShell
      index={index}
      step={step}
      title={title}
      statusLabel={getExplorerStatus(step.status, t)}
      Icon={AnalyticsOutlinedIcon}
      tone={theme.palette.primary.main}
      highlighted={highlighted}
      fixedHeight={cardHeight}
      className="explorer-box"
      actions={
        <>
          {canExpand && (
            <Tooltip title={t("common:openFullWidth")}>
              <IconButton
                size="small"
                aria-label={t("common:openFullWidth")}
                onClick={() => setExpanded(true)}
                sx={{ borderRadius: `${theme.layout.radius.control}px` }}
              >
                <OpenInFullIcon sx={{ fontSize: 17 }} />
              </IconButton>
            </Tooltip>
          )}
          {finished && (
            <Tooltip title={t("common:info")}>
              <IconButton
                size="small"
                aria-label={t("common:info")}
                onClick={() => setInfoOpen(true)}
                sx={{ borderRadius: `${theme.layout.radius.control}px` }}
              >
                <InfoOutlinedIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          )}
          {(finished || failed || cancelled) && (
            <DeleteAction
              label={t("common:delete")}
              onClick={() => onDelete(step)}
            />
          )}
        </>
      }
    >
      {finished ? (
        <Box
          ref={bodyRef}
          sx={{ flex: 1, minWidth: 0, minHeight: 0, overflow: "hidden", px: 1 }}
        >
          {loading && (
            <Box sx={{ display: "flex", justifyContent: "center", p: 4 }}>
              <CircularProgress size={22} />
            </Box>
          )}
          {!loading && Boolean(error) && (
            <Typography
              sx={{
                fontSize: 13,
                color: "text.secondary",
                textAlign: "center",
                p: 4,
              }}
            >
              {t("datasets:error.explorerResultsUnavailable")}
            </Typography>
          )}
          {!loading && !error && artifact && plotHeight != null && (
            <ArtifactViewer
              artifact={artifact}
              onSaveEdit={handleSaveEdit}
              onResetEdit={handleResetEdit}
              canReset={Boolean(artifact.overridden)}
              height={plotHeight}
              expandTitle={title}
              expanded={expanded}
              onExpandedChange={setExpanded}
            />
          )}
        </Box>
      ) : failed ? (
        <StepMessage kind="failed">
          {t("datasets:error.explorerFailed")}
        </StepMessage>
      ) : cancelled ? (
        <StepMessage kind="cancelled">
          {t("datasets:message.explorerCancelled")}
        </StepMessage>
      ) : (
        <StepMessage kind="running">
          <LoadingText>{t("common:processing")}</LoadingText>
        </StepMessage>
      )}
      {infoOpen && (
        <ExplorerInfoModal
          open={infoOpen}
          onClose={() => setInfoOpen(false)}
          explorer={step}
          explorerComponent={component}
        />
      )}
    </StepShell>
  );
});

function ParamCell({ label, value }: { label: string; value: string }) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
        {label}
      </Typography>
      <Typography
        sx={{
          mt: 0.25,
          fontSize: 13,
          fontWeight: 600,
          overflowWrap: "anywhere",
          whiteSpace: "pre-line",
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}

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
  const scope = step.parameters?.scope;
  const columns = scope?.columns ?? [];
  const rows = scope?.rows ?? [];
  const target = step.parameters?.target?.columnName;

  return (
    <StepShell
      index={index}
      step={step}
      title={title}
      statusLabel={getConverterStatus(step.status, t)}
      Icon={TransformIcon}
      tone={theme.palette.accent.purple}
      highlighted={highlighted}
      className="converter-box"
      actions={
        (finished || failed || cancelled) && (
          <DeleteAction
            label={t("common:delete")}
            onClick={() => onDelete(step)}
          />
        )
      }
    >
      {finished ? (
        <Box
          sx={{
            px: 3.5,
            py: 3,
            display: "flex",
            flexDirection: "column",
            gap: 2.5,
          }}
        >
          {component.description && (
            <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
              {component.description}
            </Typography>
          )}
          {step.parameters && (
            <Box
              sx={{
                display: "grid",
                gap: 2.5,
                gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
                p: 3,
                borderRadius: `${theme.layout.radius.control}px`,
                bgcolor: "background.box",
              }}
            >
              {documentMode ? (
                <ParamCell
                  label={t("datasets:documentNotebook.items")}
                  value={columns
                    .map((column) => describeItemScope(t, column))
                    .join("\n")}
                />
              ) : (
                <>
                  <ParamCell
                    label={t("datasets:label.targetColumn")}
                    value={target || t("common:none")}
                  />
                  <ParamCell
                    label={t("datasets:label.scopeColumns")}
                    value={
                      columns.length === 0
                        ? t("common:all")
                        : columns.map((column) => column.columnName).join(", ")
                    }
                  />
                  <ParamCell
                    label={t("datasets:label.scopeRows")}
                    value={
                      rows.length === 0 ? t("common:all") : rows.join(", ")
                    }
                  />
                </>
              )}
            </Box>
          )}
        </Box>
      ) : failed ? (
        <StepMessage kind="failed">
          {t("datasets:error.converterFailed")}
        </StepMessage>
      ) : cancelled ? (
        <StepMessage kind="cancelled">
          {t("datasets:message.converterCancelled")}
        </StepMessage>
      ) : (
        <StepMessage kind="running">
          <LoadingText>{t("common:processing")}</LoadingText>
        </StepMessage>
      )}
    </StepShell>
  );
});
