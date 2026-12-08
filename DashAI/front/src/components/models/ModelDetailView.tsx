import { useEffect, useState, type ComponentType } from "react";
import { Box, CircularProgress, Tooltip, Typography } from "@mui/material";
import { alpha, keyframes, useTheme } from "@mui/material/styles";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import EditRoundedIcon from "@mui/icons-material/EditRounded";
import DeleteRoundedIcon from "@mui/icons-material/DeleteRounded";
import FileUploadRoundedIcon from "@mui/icons-material/FileUploadRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import ModelsBreadcrumbs from "./ModelsBreadcrumbs";
import RunResultsView from "./RunResults";
import FactLine from "./session/FactLine";
import HeaderAction from "./session/HeaderAction";
import Callout from "../shared/Callout";
import { dashButtonSx } from "../../styles/dashButton";
import { exportRunModel, getRunOperationsCount } from "../../api/run";
import { getJobStatus } from "../../api/job";
import { getApiErrorMessageAsync as getApiErrorMessageAsyncJs } from "../../utils/apiError";
import useComponentDisplayName from "../../hooks/useComponentDisplayName";
import {
  DeleteConfirmationModal,
  ModelIcon,
  RunEditDialog,
  canTrainRun,
  getComponentCredentialState,
  getRunStatus,
  isRunActive,
  modelTone,
  runDuration,
  runStatusTone,
  useCredentialStatuses,
  useModelDownloadGate,
  type SessionModel,
  type SessionRun,
  type SessionShape,
} from "./session/runTypes";

const getApiErrorMessageAsync = getApiErrorMessageAsyncJs as unknown as (
  error: unknown,
) => Promise<string | null>;

const RunResults = RunResultsView as unknown as ComponentType<{
  run: SessionRun;
  session: SessionShape;
  onRefresh?: () => void;
  explainerRefreshTrigger?: number;
  resultsVisible?: boolean;
  setResultsVisible?: (value: boolean) => void;
  fillHeight?: boolean;
}>;

const pulse = keyframes`
  0% { opacity: 1; }
  50% { opacity: 0.35; }
  100% { opacity: 1; }
`;

interface ModelDetailViewProps {
  run: SessionRun;
  models?: SessionModel[];
  session: SessionShape;
  onTrain: (run: SessionRun) => void;
  onDelete: (run: SessionRun) => void;
  explainerRefreshTrigger?: number;
  onOperationsRefresh?: () => void;
  existingRuns?: SessionRun[];
  onRefresh?: () => void;
}

export default function ModelDetailView({
  run,
  models = [],
  session,
  onTrain,
  onDelete,
  explainerRefreshTrigger,
  onOperationsRefresh,
  existingRuns = [],
  onRefresh,
}: ModelDetailViewProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common", "credentials"]);
  const { enqueueSnackbar } = useSnackbar();
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [operations, setOperations] = useState<{
    explainers: number;
    predictions: number;
  } | null>(null);

  useEffect(() => {
    let active = true;
    getRunOperationsCount(String(run.id))
      .then((count) => {
        if (active) setOperations(count);
      })
      .catch(() => {
        if (active) setOperations(null);
      });
    return () => {
      active = false;
    };
  }, [run.id, run.status, explainerRefreshTrigger]);

  const [failure, setFailure] = useState<string | null>(null);
  const hueyId = typeof run.huey_id === "string" ? run.huey_id : null;
  useEffect(() => {
    setFailure(null);
    if (run.status !== 4 || !hueyId) return undefined;
    let active = true;
    getJobStatus(hueyId)
      .then((job: { error?: string | null }) => {
        if (active) setFailure(job?.error?.trim() || null);
      })
      .catch(() => {
        if (active) setFailure(null);
      });
    return () => {
      active = false;
    };
  }, [run.status, hueyId]);

  const model = models.find((item) => item.name === run.model_name);
  const modelName = model?.display_name || run.model_name;
  const tone = modelTone(theme, model);
  const canTrain = canTrainRun(run.status);
  const running = isRunActive(run.status);
  const statusLabel = getRunStatus(run.status, t);
  const statusTone = runStatusTone(theme, run.status);
  const optimizerLabel = useComponentDisplayName(run.optimizer_name);
  const duration = runDuration(run);
  const { modelNotDownloaded } = useModelDownloadGate(model, run.model_name);
  const { statuses, loaded } = useCredentialStatuses();
  const { locked, requiredPlatforms } = getComponentCredentialState(
    model ?? {},
    statuses,
    loaded,
  );

  const handleExport = async () => {
    setExporting(true);
    try {
      const blob = (await exportRunModel(run.id as never)) as Blob;
      const safeName =
        (run.name || "model").replace(/[^A-Za-z0-9_-]+/g, "_") || "model";
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `${safeName}.dashai-model`);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error("Error exporting model:", error);
      const reason = await getApiErrorMessageAsync(error);
      const message = t("models:error.exportModel");
      enqueueSnackbar(reason ? `${message}: ${reason}` : message, {
        variant: "error",
      });
    } finally {
      setExporting(false);
    }
  };

  const hasOperations =
    (operations?.explainers ?? 0) > 0 || (operations?.predictions ?? 0) > 0;
  const trainTooltip = locked
    ? t("credentials:requiredTooltip", { platform: requiredPlatforms })
    : modelNotDownloaded
      ? t("common:componentDownload.mustDownload")
      : run.status === 3 && hasOperations
        ? t("models:message.retrainWillResetOperations", {
            explainersCount: operations?.explainers ?? 0,
            predictionsCount: operations?.predictions ?? 0,
          })
        : "";

  const facts = [
    <>
      <Box
        component="span"
        aria-hidden
        sx={{
          width: 7,
          height: 7,
          borderRadius: "50%",
          bgcolor: statusTone,
          animation: running ? `${pulse} 1.6s ease-in-out infinite` : "none",
        }}
      />
      {statusLabel}
    </>,
    modelName,
    ...(optimizerLabel ? [`${t("common:optimizer")} ${optimizerLabel}`] : []),
    ...(duration ? [`${t("common:duration")} ${duration}`] : []),
  ];

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
        minHeight: 0,
      }}
    >
      <Box sx={{ flexShrink: 0, px: 4, pt: 4 }}>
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
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 3,
              minWidth: 0,
              flex: "1 1 280px",
            }}
          >
            <Box
              sx={{
                width: 42,
                height: 42,
                flexShrink: 0,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: `${theme.layout.radius.surface}px`,
                bgcolor: alpha(
                  tone,
                  theme.palette.mode === "dark" ? 0.2 : 0.12,
                ),
                "& svg": { fontSize: "23px !important" },
              }}
            >
              <ModelIcon iconName={model?.metadata?.icon} color={tone} />
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography
                component="h1"
                sx={{
                  fontSize: 20,
                  fontWeight: 700,
                  letterSpacing: "-0.01em",
                  lineHeight: 1.3,
                  mb: 0.5,
                  overflowWrap: "anywhere",
                }}
              >
                {run.name}
              </Typography>
              <FactLine items={facts} />
            </Box>
          </Box>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
            {run.status === 3 && (
              <HeaderAction
                label={t("models:button.exportModel")}
                onClick={handleExport}
                busy={exporting}
              >
                <FileUploadRoundedIcon />
              </HeaderAction>
            )}
            <HeaderAction
              label={t("common:edit")}
              tooltip={
                running ? t("models:label.runInProgressCannotEdit") : undefined
              }
              disabled={running}
              onClick={() => setEditOpen(true)}
            >
              <EditRoundedIcon />
            </HeaderAction>
            <HeaderAction
              label={t("models:button.deleteRun")}
              danger
              disabled={running}
              onClick={() => setDeleteOpen(true)}
            >
              <DeleteRoundedIcon />
            </HeaderAction>
            {canTrain && (
              <Tooltip title={trainTooltip}>
                <Box component="span" sx={{ display: "inline-flex" }}>
                  <Box
                    component="button"
                    type="button"
                    disabled={modelNotDownloaded || locked}
                    onClick={() => onTrain(run)}
                    sx={dashButtonSx(theme, "primary")}
                  >
                    <PlayArrowRoundedIcon />
                    {run.status === 3
                      ? t("common:retrain")
                      : t("common:trainVerb")}
                  </Box>
                </Box>
              </Tooltip>
            )}
            {running && (
              <Box
                component="button"
                type="button"
                disabled
                aria-busy
                sx={dashButtonSx(theme, "primary")}
              >
                <CircularProgress size={16} sx={{ color: "inherit" }} />
                {t("common:running")}
              </Box>
            )}
          </Box>
        </Box>
        {failure && (
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineRoundedIcon}
            title={t("models:label.runFailedTitle")}
            sx={{ mt: 4 }}
          >
            <Typography
              sx={{
                mt: 1,
                maxHeight: 132,
                overflowY: "auto",
                fontFamily: '"Geist Mono", monospace',
                fontSize: 12,
                lineHeight: 1.55,
                color: "text.secondary",
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere",
              }}
            >
              {failure}
            </Typography>
          </Callout>
        )}
      </Box>

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          display: "flex",
          flexDirection: "column",
          px: 4,
          pt: 4,
          pb: 4,
        }}
      >
        <RunResults
          run={run}
          session={session}
          onRefresh={onOperationsRefresh}
          explainerRefreshTrigger={explainerRefreshTrigger}
          resultsVisible
          setResultsVisible={() => undefined}
          fillHeight
        />
      </Box>

      <DeleteConfirmationModal
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        onConfirm={() => {
          setDeleteOpen(false);
          localStorage.removeItem(`run-${run.id}-results-visible`);
          localStorage.removeItem(`run-${run.id}-active-tab`);
          onDelete(run);
        }}
        content={t("models:message.confirmDeleteRun")}
      />
      <RunEditDialog
        run={run}
        session={session}
        existingRuns={existingRuns}
        onRefresh={onRefresh}
        open={editOpen}
        onClose={() => setEditOpen(false)}
      />
    </Box>
  );
}
