import { useState, type KeyboardEvent, type ReactNode } from "react";
import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import { alpha, keyframes, useTheme } from "@mui/material/styles";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import EditRoundedIcon from "@mui/icons-material/EditRounded";
import DeleteRoundedIcon from "@mui/icons-material/DeleteRounded";
import ChevronRightRoundedIcon from "@mui/icons-material/ChevronRightRounded";
import { useTranslation } from "react-i18next";
import {
  DeleteConfirmationModal,
  ModelIcon,
  RunEditDialog,
  canTrainRun,
  getComponentCredentialState,
  getRunStatus,
  isRunActive,
  modelTone,
  runStatusTone,
  useCredentialStatuses,
  useModelDownloadGate,
  type SessionModel,
  type SessionRun,
  type SessionShape,
} from "./runTypes";

const pulse = keyframes`
  0% { opacity: 1; }
  50% { opacity: 0.35; }
  100% { opacity: 1; }
`;

interface RunCardProps {
  run: SessionRun;
  models: SessionModel[];
  session: SessionShape | null;
  existingRuns: SessionRun[];
  onTrain: (run: SessionRun) => void;
  onDelete: (run: SessionRun) => void;
  onRefresh?: () => void;
  onOpen: () => void;
  highlighted?: boolean;
  trainTour?: boolean;
}

function CardAction({
  label,
  disabled = false,
  danger = false,
  onClick,
  dataTour,
  children,
}: {
  label: string;
  disabled?: boolean;
  danger?: boolean;
  onClick: () => void;
  dataTour?: string;
  children: ReactNode;
}) {
  const theme = useTheme();
  return (
    <Tooltip title={label}>
      <Box component="span" sx={{ display: "inline-flex" }}>
        <IconButton
          size="small"
          aria-label={label}
          disabled={disabled}
          data-tour={dataTour}
          onClick={onClick}
          sx={{
            width: 32,
            height: 32,
            color: danger
              ? theme.palette.error.main
              : theme.palette.text.primary,
            "& svg": { fontSize: 20 },
            "&:hover": {
              bgcolor: alpha(
                danger ? theme.palette.error.main : theme.palette.text.primary,
                0.08,
              ),
            },
          }}
        >
          {children}
        </IconButton>
      </Box>
    </Tooltip>
  );
}

export default function RunCard({
  run,
  models,
  session,
  existingRuns,
  onTrain,
  onDelete,
  onRefresh,
  onOpen,
  highlighted = false,
  trainTour = false,
}: RunCardProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common", "credentials"]);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);

  const model = models.find((item) => item.name === run.model_name);
  const modelName = model?.display_name || run.model_name;
  const canTrain = canTrainRun(run.status);
  const running = isRunActive(run.status);
  const statusTone = runStatusTone(theme, run.status);
  const statusLabel = getRunStatus(run.status, t);
  const tone = modelTone(theme, model);
  const { modelNotDownloaded } = useModelDownloadGate(model, run.model_name);
  const { statuses, loaded } = useCredentialStatuses();
  const { locked, requiredPlatforms } = getComponentCredentialState(
    model ?? {},
    statuses,
    loaded,
  );

  const trainLabel = locked
    ? t("credentials:requiredTooltip", { platform: requiredPlatforms })
    : modelNotDownloaded
      ? t("common:componentDownload.mustDownload")
      : run.status === 3
        ? t("common:retrain")
        : t("common:trainVerb");

  const ease = `${theme.layout.motion.base} ${theme.layout.motion.easing}`;

  return (
    <Box
      role="group"
      aria-label={run.name}
      tabIndex={0}
      onClick={onOpen}
      onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
        if (event.target !== event.currentTarget) return;
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onOpen();
        }
      }}
      sx={{
        position: "relative",
        display: "flex",
        alignItems: "stretch",
        minHeight: 72,
        overflow: "hidden",
        cursor: "pointer",
        bgcolor: "background.paper",
        border: `1px solid ${theme.palette.ui.border}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        outline: "none",
        transition: `border-color ${ease}, transform ${ease}, box-shadow ${ease}`,
        "&::before": {
          content: '""',
          position: "absolute",
          top: 0,
          left: 16,
          width: 28,
          height: 3,
          backgroundColor: statusTone,
          transform: `skewY(${theme.layout.dash.slope})`,
          transformOrigin: "left top",
          transition: `width ${theme.layout.motion.slow} ${theme.layout.motion.easing}`,
          animation: running ? `${pulse} 1.6s ease-in-out infinite` : "none",
        },
        ...(highlighted && {
          boxShadow: `0 0 0 3px ${alpha(theme.palette.primary.main, 0.4)}, 0 0 20px 6px ${alpha(theme.palette.primary.main, 0.18)}`,
        }),
        "&:hover": {
          borderColor: alpha(theme.palette.primary.main, 0.6),
          transform: "translateY(-2px)",
          boxShadow: `0 10px 24px -12px ${alpha(
            theme.palette.primary.dark,
            theme.palette.mode === "dark" ? 0.9 : 0.35,
          )}`,
        },
        "&:hover::before": { width: 44 },
        "&:hover .run-card-name": { color: "primary.main" },
        "&:hover .run-card-chevron": { color: "primary.main" },
        "&:hover .run-card-chevron svg": { transform: "translateX(2px)" },
        "&:focus-visible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: 2,
        },
      }}
    >
      <Box
        sx={{
          flex: 1,
          minWidth: 0,
          display: "flex",
          alignItems: "center",
          gap: 3,
          pl: 4,
          pr: 2,
          py: 3,
        }}
      >
        <Box
          sx={{
            width: 40,
            height: 40,
            flexShrink: 0,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: `${theme.layout.radius.control}px`,
            bgcolor: alpha(tone, theme.palette.mode === "dark" ? 0.2 : 0.12),
            "& svg": { fontSize: "22px !important" },
          }}
        >
          <ModelIcon iconName={model?.metadata?.icon} color={tone} />
        </Box>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography
            className="run-card-name"
            noWrap
            title={run.name}
            sx={{
              fontSize: 14.5,
              fontWeight: 650,
              lineHeight: 1.3,
              transition: `color ${ease}`,
            }}
          >
            {run.name}
          </Typography>
          <Box
            sx={{ display: "flex", alignItems: "center", gap: 1.5, mt: 0.5 }}
          >
            <Tooltip title={statusLabel}>
              <Box
                component="span"
                role="img"
                aria-label={statusLabel}
                sx={{
                  width: 7,
                  height: 7,
                  flexShrink: 0,
                  borderRadius: "50%",
                  bgcolor: statusTone,
                  animation: running
                    ? `${pulse} 1.6s ease-in-out infinite`
                    : "none",
                }}
              />
            </Tooltip>
            <Typography
              noWrap
              title={modelName}
              sx={{ fontSize: 12.5, color: "text.secondary", minWidth: 0 }}
            >
              {modelName}
            </Typography>
          </Box>
        </Box>
        <Box
          onClick={(event) => event.stopPropagation()}
          sx={{ display: "flex", alignItems: "center", gap: 0.5 }}
        >
          {canTrain && (
            <CardAction
              label={trainLabel}
              disabled={modelNotDownloaded || locked}
              dataTour={trainTour ? "train-button" : undefined}
              onClick={() => onTrain(run)}
            >
              <PlayArrowRoundedIcon />
            </CardAction>
          )}
          <CardAction
            label={t("common:edit")}
            disabled={running}
            onClick={() => setEditOpen(true)}
          >
            <EditRoundedIcon />
          </CardAction>
          <CardAction
            label={t("models:button.deleteRun")}
            danger
            disabled={running}
            onClick={() => setDeleteOpen(true)}
          >
            <DeleteRoundedIcon />
          </CardAction>
        </Box>
      </Box>
      <Box
        aria-hidden
        className="run-card-chevron"
        sx={{
          width: 40,
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          borderLeft: `1px solid ${theme.palette.divider}`,
          my: 2.5,
          color: "text.disabled",
          transition: `color ${ease}`,
        }}
      >
        <ChevronRightRoundedIcon
          sx={{ fontSize: 20, transition: `transform ${ease}` }}
        />
      </Box>
      <Box onClick={(event) => event.stopPropagation()}>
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
    </Box>
  );
}
