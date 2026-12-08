import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentType,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  Box,
  Button,
  ButtonBase,
  CircularProgress,
  ClickAwayListener,
  Dialog,
  DialogActions,
  DialogContent,
  IconButton,
  LinearProgress,
  Paper,
  Popper,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme, type Theme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import TaskAltIcon from "@mui/icons-material/TaskAlt";
import HourglassEmptyIcon from "@mui/icons-material/HourglassEmpty";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import CancelOutlinedIcon from "@mui/icons-material/CancelOutlined";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import MoreHorizIcon from "@mui/icons-material/MoreHoriz";
import CloseIcon from "@mui/icons-material/Close";
import RefreshIcon from "@mui/icons-material/Refresh";
import DeleteSweepOutlinedIcon from "@mui/icons-material/DeleteSweepOutlined";
import RemoveIcon from "@mui/icons-material/Remove";
import { useTranslation } from "react-i18next";
import RailButton from "../shell/RailButton";
import LoadingText from "../shared/LoadingText";
import JobDetailsDialogView from "./JobDetailsDialog";
import DialogHeaderView from "../shared/DialogHeader";
import { deleteAllJobs, deleteJob } from "../../api/job";
import { forceRefreshNow, useJobManager } from "../../hooks/useJobPolling";
import { getStatusText } from "../../utils/jobStatusText";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";

interface Job {
  id: string;
  job_name?: string | null;
  task_type?: string | null;
  status: string;
  progress?: number | null;
  progress_message?: string | null;
  error_msg?: string | null;
  last_update?: string | null;
}

interface JobManager {
  jobs: Job[];
  loading: boolean;
  error: string | null;
  refresh: () => void;
}

const JobDetailsDialog = JobDetailsDialogView as unknown as ComponentType<{
  job: Job | null;
  open: boolean;
  onClose: () => void;
}>;

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  icon?: ReactNode;
  onClose?: () => void;
  closeDisabled?: boolean;
}>;

const useJobs = useJobManager as unknown as () => JobManager;

const ACTIVE_STATUSES = ["started", "not_started"];
const FAILED_STATUSES = ["error", "killed"];

const isActive = (job?: Job | null) =>
  Boolean(job && ACTIVE_STATUSES.includes(job.status));

const parseTimestamp = (value?: string | null) =>
  value
    ? value.includes("T")
      ? new Date(value)
      : new Date(`${value.replace(" ", "T")}Z`)
    : new Date(0);

const byLastUpdate = (a: Job, b: Job) =>
  parseTimestamp(b.last_update).getTime() -
  parseTimestamp(a.last_update).getTime();

function statusLook(
  theme: Theme,
  status: string,
): { tone: string; Icon: ComponentType<SvgIconProps> } {
  switch (status) {
    case "not_started":
      return { tone: theme.palette.text.secondary, Icon: HourglassEmptyIcon };
    case "started":
      return { tone: theme.palette.primary.main, Icon: PlayArrowIcon };
    case "finished":
      return { tone: theme.palette.success.main, Icon: CheckCircleOutlineIcon };
    case "error":
    case "killed":
      return { tone: theme.palette.error.main, Icon: ErrorOutlineIcon };
    case "cancelled":
      return { tone: theme.palette.cancelled.text, Icon: CancelOutlinedIcon };
    case "deleted":
      return { tone: theme.palette.text.disabled, Icon: DeleteOutlineIcon };
    default:
      return { tone: theme.palette.text.secondary, Icon: MoreHorizIcon };
  }
}

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  message: string;
  detail?: string;
  cancelLabel: string;
  confirmLabel: string;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

function ConfirmDialog({
  open,
  title,
  message,
  detail,
  cancelLabel,
  confirmLabel,
  busy = false,
  onCancel,
  onConfirm,
}: ConfirmDialogProps) {
  const theme = useTheme();
  const titleId = useId();
  return (
    <Dialog
      open={open}
      onClose={busy ? undefined : onCancel}
      maxWidth="xs"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx } }}
    >
      <DialogHeader
        id={titleId}
        title={title}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.error.main, 36)}>
            <DeleteOutlineIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onCancel}
        closeDisabled={busy}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        <Typography color="text.secondary">{message}</Typography>
        {detail && (
          <Typography sx={{ mt: 2, fontWeight: 600, overflowWrap: "anywhere" }}>
            {detail}
          </Typography>
        )}
      </DialogContent>
      <DialogActions
        sx={{
          gap: 2,
          px: 6,
          py: 3.5,
          bgcolor: "background.box",
          borderTop: `1px solid ${theme.palette.ui.border}`,
          "& > :not(style) ~ :not(style)": { ml: 0 },
        }}
      >
        <Button
          onClick={onCancel}
          disabled={busy}
          autoFocus
          sx={{ color: "text.secondary" }}
        >
          {cancelLabel}
        </Button>
        <Button
          onClick={onConfirm}
          color="error"
          disabled={busy}
          startIcon={busy ? <CircularProgress size={16} /> : undefined}
        >
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CountPill({ label, tone }: { label: string; tone: string }) {
  const theme = useTheme();
  return (
    <Box
      component="span"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        height: 22,
        px: 2,
        borderRadius: `${theme.layout.radius.pill}px`,
        fontSize: 11.5,
        fontWeight: 600,
        color: tone,
        bgcolor: alpha(tone, 0.1),
      }}
    >
      {label}
    </Box>
  );
}

export default function JobQueueTool() {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const panelId = useId();
  const { jobs, loading, error, refresh } = useJobs();
  const anchorRef = useRef<HTMLButtonElement | null>(null);
  const [open, setOpen] = useState(false);
  const [showFinished, setShowFinished] = useState(false);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [jobToDelete, setJobToDelete] = useState<Job | null>(null);
  const [confirmClearAll, setConfirmClearAll] = useState(false);
  const [clearingAll, setClearingAll] = useState(false);
  const [, setTick] = useState(0);

  const activeJobs = jobs.filter(isActive);
  const failedJobs = jobs.filter((job) => FAILED_STATUSES.includes(job.status));
  const jobsToShow = showFinished
    ? [...jobs].sort(byLastUpdate).slice(0, 25)
    : [...activeJobs].sort(byLastUpdate).slice(0, 10);

  const initializedRef = useRef(false);
  const previousActiveRef = useRef(0);

  useEffect(() => {
    if (!loading && !initializedRef.current) {
      initializedRef.current = true;
      previousActiveRef.current = activeJobs.length;
    }
  }, [loading, activeJobs.length]);

  useEffect(() => {
    if (!initializedRef.current) return;
    const previous = previousActiveRef.current;
    const current = activeJobs.length;
    if (previous === 0 && current > 0) setOpen(true);
    else if (previous > 0 && current === 0) setOpen(false);
    previousActiveRef.current = current;
  }, [activeJobs.length]);

  const relativeTime = useCallback(
    (timestamp?: string | null) => {
      if (!timestamp) return t("common:jobQueue.relativeTime.unknown");
      const seconds = Math.floor(
        (Date.now() - parseTimestamp(timestamp).getTime()) / 1000,
      );
      if (Number.isNaN(seconds))
        return t("common:jobQueue.relativeTime.unknown");
      if (seconds < 0) {
        const ahead = Math.abs(seconds);
        if (ahead < 60) return t("common:jobQueue.relativeTime.justNow");
        if (ahead < 3600)
          return t("common:jobQueue.relativeTime.inMinutes", {
            count: Math.floor(ahead / 60),
          });
        if (ahead < 86400)
          return t("common:jobQueue.relativeTime.inHours", {
            count: Math.floor(ahead / 3600),
          });
        return t("common:jobQueue.relativeTime.inDays", {
          count: Math.floor(ahead / 86400),
        });
      }
      if (seconds < 30) return t("common:jobQueue.relativeTime.justNow");
      if (seconds < 60)
        return t("common:jobQueue.relativeTime.secondsAgo", { count: seconds });
      if (seconds < 3600)
        return t("common:jobQueue.relativeTime.minutesAgo", {
          count: Math.floor(seconds / 60),
        });
      if (seconds < 86400)
        return t("common:jobQueue.relativeTime.hoursAgo", {
          count: Math.floor(seconds / 3600),
        });
      return t("common:jobQueue.relativeTime.daysAgo", {
        count: Math.floor(seconds / 86400),
      });
    },
    [t],
  );

  const handleRefresh = () => {
    setTick((tick) => tick + 1);
    refresh();
  };

  const confirmDeleteJob = async () => {
    if (!jobToDelete) return;
    try {
      await deleteJob(jobToDelete.id);
      forceRefreshNow();
      setTimeout(refresh, 500);
    } catch (deleteError) {
      console.error("Error deleting job:", deleteError);
    } finally {
      setJobToDelete(null);
    }
  };

  const confirmClearAllJobs = async () => {
    setClearingAll(true);
    try {
      await deleteAllJobs();
      refresh();
      forceRefreshNow();
      setTimeout(() => {
        refresh();
        setClearingAll(false);
        setConfirmClearAll(false);
      }, 500);
    } catch (clearError) {
      console.error("Error clearing all jobs:", clearError);
      setClearingAll(false);
      setConfirmClearAll(false);
    }
  };

  const dialogsOpen = Boolean(selectedJob || jobToDelete || confirmClearAll);

  const close = () => setOpen(false);

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || dialogsOpen) return;
    event.stopPropagation();
    close();
    anchorRef.current?.focus();
  };

  const jobName = (job: Job) =>
    job.job_name ||
    (job.task_type ? job.task_type.split(".").pop() : null) ||
    t("common:unknown");

  const headerAction = (
    label: string,
    icon: ReactNode,
    onClick: () => void,
  ) => (
    <Tooltip title={label}>
      <IconButton
        size="small"
        aria-label={label}
        onClick={onClick}
        sx={{
          color: "text.secondary",
          borderRadius: `${theme.layout.radius.control}px`,
        }}
      >
        {icon}
      </IconButton>
    </Tooltip>
  );

  const message = (text: ReactNode, tone = "text.secondary") => (
    <Typography
      role="status"
      sx={{ px: 4, py: 6, fontSize: 12.5, color: tone, textAlign: "center" }}
    >
      {text}
    </Typography>
  );

  const tooltip =
    activeJobs.length > 0
      ? `${t("common:jobQueue.title")}, ${t("common:jobQueue.activeCount", {
          count: activeJobs.length,
        })}`
      : t("common:jobQueue.title");

  return (
    <>
      <RailButton
        ref={anchorRef}
        label={t("common:jobQueue.title")}
        tooltip={tooltip}
        icon={<TaskAltIcon />}
        onClick={() => setOpen((value) => !value)}
        active={open}
        popupOpen={open}
        count={activeJobs.length}
        busy={activeJobs.some((job) => job.status === "started")}
      />
      <Popper
        open={open}
        anchorEl={anchorRef.current}
        placement="right-end"
        modifiers={[{ name: "offset", options: { offset: [0, 12] } }]}
        sx={{ zIndex: theme.zIndex.modal - 1 }}
      >
        <ClickAwayListener
          onClickAway={(event) => {
            const target = event.target as Element | null;
            if (dialogsOpen || target?.closest?.(".MuiDialog-root")) return;
            if (anchorRef.current?.contains(target)) return;
            close();
          }}
        >
          <Paper
            id={panelId}
            role="dialog"
            aria-label={t("common:jobQueue.title")}
            onKeyDown={handleKeyDown}
            elevation={0}
            sx={{
              width: 360,
              maxWidth: "calc(100vw - 112px)",
              maxHeight: "min(72vh, 540px)",
              display: "flex",
              flexDirection: "column",
              overflow: "hidden",
              bgcolor: "background.paper",
              backgroundImage: "none",
              border: `1px solid ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.sheet}px`,
              boxShadow: `0 24px 56px -24px ${alpha(
                theme.palette.primary.dark,
                theme.palette.mode === "dark" ? 0.9 : 0.45,
              )}`,
            }}
          >
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 2,
                pl: 4,
                pr: 2,
                py: 2.5,
                borderBottom: `1px solid ${theme.palette.divider}`,
              }}
            >
              <Box sx={iconTileSx(theme, theme.palette.primary.main, 30)}>
                <TaskAltIcon sx={{ fontSize: 17 }} />
              </Box>
              <Typography
                component="h2"
                sx={{ flex: 1, minWidth: 0, fontSize: 14.5, fontWeight: 700 }}
              >
                {t("common:jobQueue.title")}
              </Typography>
              {headerAction(
                t("common:jobQueue.refresh"),
                <RefreshIcon fontSize="small" />,
                handleRefresh,
              )}
              {jobs.length > 0 &&
                headerAction(
                  t("common:jobQueue.clearAllJobs"),
                  <DeleteSweepOutlinedIcon fontSize="small" />,
                  () => setConfirmClearAll(true),
                )}
              {headerAction(
                t("common:jobQueue.minimize"),
                <RemoveIcon fontSize="small" />,
                () => {
                  close();
                  anchorRef.current?.focus();
                },
              )}
            </Box>

            <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
              {loading &&
                jobs.length === 0 &&
                message(<LoadingText>{t("common:loading")}</LoadingText>)}
              {error && message(t("common:jobQueue.loadError"), "error.main")}
              {!loading &&
                !error &&
                jobsToShow.length === 0 &&
                message(
                  showFinished
                    ? t("common:jobQueue.noJobs")
                    : t("common:jobQueue.noActiveJobs"),
                )}
              {jobsToShow.length > 0 && (
                <Box
                  component="ul"
                  sx={{
                    listStyle: "none",
                    m: 0,
                    p: 2,
                    display: "flex",
                    flexDirection: "column",
                    gap: 1,
                  }}
                >
                  {jobsToShow.map((job) => {
                    const { tone, Icon } = statusLook(theme, job.status);
                    const running = job.status === "started";
                    const failed = FAILED_STATUSES.includes(job.status);
                    return (
                      <Box
                        component="li"
                        key={job.id}
                        sx={{
                          display: "flex",
                          alignItems: "center",
                          gap: 1,
                          borderRadius: `${theme.layout.radius.surface}px`,
                          bgcolor: running
                            ? alpha(theme.palette.primary.main, 0.06)
                            : "transparent",
                        }}
                      >
                        <ButtonBase
                          onClick={() => setSelectedJob(job)}
                          sx={{
                            flex: 1,
                            minWidth: 0,
                            display: "flex",
                            alignItems: "flex-start",
                            gap: 2.5,
                            p: 2.5,
                            textAlign: "left",
                            borderRadius: `${theme.layout.radius.surface}px`,
                            "&:hover": { bgcolor: "action.hover" },
                            "&.Mui-focusVisible": {
                              outline: `2px solid ${theme.palette.primary.main}`,
                              outlineOffset: -2,
                            },
                          }}
                        >
                          <Box sx={iconTileSx(theme, tone, 28)}>
                            <Icon sx={{ fontSize: 16 }} />
                          </Box>
                          <Box sx={{ flex: 1, minWidth: 0 }}>
                            <Typography
                              noWrap
                              title={job.job_name ?? undefined}
                              sx={{ fontSize: 13, fontWeight: 600 }}
                            >
                              {jobName(job)}
                            </Typography>
                            <Box
                              sx={{
                                display: "flex",
                                alignItems: "center",
                                gap: 1,
                                mt: 0.25,
                              }}
                            >
                              <Typography
                                noWrap
                                sx={{
                                  flex: 1,
                                  minWidth: 0,
                                  fontSize: 12,
                                  color: failed
                                    ? "error.main"
                                    : "text.secondary",
                                }}
                              >
                                {running && job.progress_message
                                  ? job.progress_message
                                  : getStatusText(job.status, t)}
                              </Typography>
                              {failed && (
                                <Tooltip
                                  title={
                                    job.error_msg || t("common:unknownError")
                                  }
                                >
                                  <ErrorOutlineIcon
                                    sx={{ fontSize: 15, color: "error.main" }}
                                  />
                                </Tooltip>
                              )}
                              <Typography
                                component="span"
                                sx={{
                                  flexShrink: 0,
                                  fontSize: 11,
                                  color: "text.secondary",
                                  fontFamily: '"Geist Mono", monospace',
                                }}
                              >
                                {relativeTime(job.last_update)}
                              </Typography>
                            </Box>
                            {running && (
                              <LinearProgress
                                variant={
                                  job.progress != null
                                    ? "determinate"
                                    : "indeterminate"
                                }
                                value={job.progress ?? undefined}
                                sx={{ mt: 1.5, height: 4, borderRadius: 2 }}
                              />
                            )}
                          </Box>
                        </ButtonBase>
                        {job.status !== "deleted" && (
                          <Tooltip
                            title={
                              isActive(job)
                                ? t("common:jobQueue.cancelJob")
                                : t("common:jobQueue.deleteJob")
                            }
                          >
                            <IconButton
                              size="small"
                              aria-label={
                                isActive(job)
                                  ? t("common:jobQueue.cancelJob")
                                  : t("common:jobQueue.deleteJob")
                              }
                              onClick={() => setJobToDelete(job)}
                              sx={{
                                mr: 1,
                                color: "text.secondary",
                                borderRadius: `${theme.layout.radius.control}px`,
                              }}
                            >
                              <CloseIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                        )}
                      </Box>
                    );
                  })}
                </Box>
              )}
            </Box>

            {jobs.length > 0 && (
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 1.5,
                  px: 4,
                  py: 2,
                  borderTop: `1px solid ${theme.palette.divider}`,
                  bgcolor: "background.box",
                }}
              >
                <CountPill
                  label={t("common:jobQueue.activeCount", {
                    count: activeJobs.length,
                  })}
                  tone={theme.palette.primary.main}
                />
                <CountPill
                  label={t("common:jobQueue.failedCount", {
                    count: failedJobs.length,
                  })}
                  tone={theme.palette.error.main}
                />
                <Button
                  size="small"
                  onClick={() => setShowFinished((value) => !value)}
                  aria-pressed={showFinished}
                  sx={{ ml: "auto", fontSize: 12.5 }}
                >
                  {showFinished
                    ? t("common:jobQueue.hideCompleted")
                    : t("common:jobQueue.showCompleted")}
                </Button>
              </Box>
            )}
          </Paper>
        </ClickAwayListener>
      </Popper>

      <JobDetailsDialog
        job={selectedJob}
        open={Boolean(selectedJob)}
        onClose={() => setSelectedJob(null)}
      />

      <ConfirmDialog
        open={Boolean(jobToDelete)}
        title={
          isActive(jobToDelete)
            ? t("common:jobQueue.cancelJob")
            : t("common:jobQueue.deleteJob")
        }
        message={
          isActive(jobToDelete)
            ? t("common:jobQueue.confirmCancelJob")
            : t("common:jobQueue.confirmDeleteJob")
        }
        detail={jobToDelete ? jobName(jobToDelete) : undefined}
        cancelLabel={
          isActive(jobToDelete) ? t("common:back") : t("common:cancel")
        }
        confirmLabel={
          isActive(jobToDelete)
            ? t("common:jobQueue.cancelJob")
            : t("common:delete")
        }
        onCancel={() => setJobToDelete(null)}
        onConfirm={confirmDeleteJob}
      />

      <ConfirmDialog
        open={confirmClearAll}
        title={t("common:jobQueue.clearAllJobs")}
        message={t("common:jobQueue.confirmClearAll")}
        detail={t("common:jobQueue.confirmClearAllDetail")}
        cancelLabel={t("common:cancel")}
        confirmLabel={
          clearingAll
            ? t("common:jobQueue.clearing")
            : t("common:jobQueue.clearAll")
        }
        busy={clearingAll}
        onCancel={() => setConfirmClearAll(false)}
        onConfirm={confirmClearAllJobs}
      />
    </>
  );
}
