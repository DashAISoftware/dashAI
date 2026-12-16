import {
  useEffect,
  useId,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  LinearProgress,
  Typography,
} from "@mui/material";
import { keyframes, useTheme } from "@mui/material/styles";
import TaskAltIcon from "@mui/icons-material/TaskAlt";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import { useTranslation } from "react-i18next";
import { getJobDetails } from "../../api/job";
import { formatDate as formatDateView } from "../../utils";
import { getStatusText } from "../../utils/jobStatusText";
import { parseJobName } from "../../utils/jobLabel";
import redactPaths from "../../utils/redactPaths";
import jobStatusTone from "../../utils/jobStatusTone";
import DialogHeaderView from "../shared/DialogHeader";
import DashButton from "../shared/DashButton";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import { SpecCell } from "../shared/SpecSheet";
import OperationState from "../models/runResults/OperationState";
import useJobLabel, { useJobKindLabels } from "../../hooks/useJobLabel";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";
import SubtitleMark from "../shared/logo/SubtitleMark";

const pulse = keyframes`
  0% { opacity: 1; }
  50% { opacity: 0.35; }
  100% { opacity: 1; }
`;

export interface JobDetailsJob {
  id: string;
  job_name?: string | null;
  task_type?: string | null;
  status: string;
  progress?: number | null;
  progress_message?: string | null;
  error_msg?: string | null;
  last_update?: string | null;
  last_modified?: string | null;
  created_at?: string | null;
  enqueued_at?: string | null;
}

interface JobDetailsDialogProps {
  job: JobDetailsJob | null;
  open: boolean;
  onClose: () => void;
}

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  icon?: ReactNode;
  onClose?: () => void;
  children?: ReactNode;
}>;

const formatDate = formatDateView as unknown as (value: unknown) => string;

const MONO = '"Geist Mono", monospace';

const toDate = (value?: string | null) =>
  value
    ? value.includes("T") || /[zZ]|[+-]\d\d:?\d\d$/.test(value)
      ? value
      : `${value.replace(" ", "T")}Z`
    : null;

export default function JobDetailsDialog({
  job,
  open,
  onClose,
}: JobDetailsDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const titleId = useId();
  const [details, setDetails] = useState<JobDetailsJob | null>(null);
  const [loading, setLoading] = useState(false);
  const jobLabel = useJobLabel([job]);
  const kinds = useJobKindLabels();

  useEffect(() => {
    if (!job?.id || !open) {
      setDetails(job);
      return undefined;
    }
    let cancelled = false;
    setLoading(true);
    getJobDetails(job.id)
      .then((data: Partial<JobDetailsJob>) => {
        if (!cancelled) setDetails({ ...job, ...data });
      })
      .catch(() => {
        if (!cancelled) setDetails(job);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [job, open]);

  if (!job) return null;

  const shown = details ?? job;
  const tone = jobStatusTone(theme, shown.status);
  const failed = shown.status === "error" || shown.status === "killed";
  const running = shown.status === "started";
  const kind = parseJobName(shown).kind;
  const percent =
    running && shown.progress != null ? Math.round(shown.progress) : null;
  const created = toDate(shown.created_at || shown.enqueued_at);
  const updated = toDate(shown.last_modified || shown.last_update);

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="sm"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx(theme) } }}
    >
      <DialogHeader
        id={titleId}
        title={t("common:jobQueue.details.title")}
        icon={
          <Box sx={iconTileSx(theme, tone, 36)}>
            <TaskAltIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        {loading ? (
          <OperationState kind="loading">
            <LoadingText>{t("common:loading")}</LoadingText>
          </OperationState>
        ) : (
          <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
            <Box
              sx={{
                border: `1px solid ${theme.palette.ui.borderMed}`,
                borderRadius: `${theme.layout.radius.sheet - 2}px`,
                overflow: "hidden",
              }}
            >
              <Box
                sx={{
                  mt: "-1px",
                  display: "grid",
                  gridTemplateColumns: {
                    xs: "1fr",
                    sm: "repeat(2, minmax(0, 1fr))",
                  },
                }}
              >
                <SpecCell
                  label={t("common:jobQueue.details.jobName")}
                  value={jobLabel(shown)}
                  wide
                />
                <SpecCell
                  label={t("common:jobQueue.details.jobType")}
                  value={kind ? kinds[kind] : t("common:unknown")}
                />
                <SpecCell
                  label={t("common:status")}
                  value={
                    <Box
                      component="span"
                      sx={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 1.5,
                        color: tone,
                      }}
                    >
                      <Box
                        component="span"
                        aria-hidden
                        sx={{
                          width: 7,
                          height: 7,
                          flexShrink: 0,
                          borderRadius: "50%",
                          bgcolor: tone,
                          animation: running
                            ? `${pulse} 1.6s ease-in-out infinite`
                            : "none",
                        }}
                      />
                      {getStatusText(shown.status, t)}
                    </Box>
                  }
                />
                <SpecCell
                  label={t("common:createdAt")}
                  value={created ? formatDate(created) : t("common:na")}
                  mono
                />
                <SpecCell
                  label={t("common:jobQueue.details.lastUpdated")}
                  value={updated ? formatDate(updated) : t("common:na")}
                  mono
                />
              </Box>
            </Box>

            {running && (
              <Box>
                <Typography variant="sectionLabel" component="h3">
                  <SubtitleMark inline />
                  {t("common:jobQueue.details.progress")}
                </Typography>
                {shown.progress_message && (
                  <Typography
                    sx={{ mt: 1, fontSize: 13, color: "text.secondary" }}
                  >
                    {shown.progress_message}
                  </Typography>
                )}
                <Box
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    gap: 2,
                    mt: 1.5,
                  }}
                >
                  <LinearProgress
                    variant={percent != null ? "determinate" : "indeterminate"}
                    value={percent ?? undefined}
                    aria-label={t("common:jobQueue.details.progress")}
                    sx={{ flex: 1, height: 6, borderRadius: 3 }}
                  />
                  {percent != null && (
                    <Typography
                      component="span"
                      sx={{
                        fontSize: 12,
                        fontFamily: MONO,
                        color: "text.secondary",
                      }}
                    >
                      {percent}%
                    </Typography>
                  )}
                </Box>
              </Box>
            )}

            {failed && (
              <Callout
                tone={theme.palette.error.main}
                Icon={ErrorOutlineRoundedIcon}
                title={t("common:jobQueue.details.errorMessage")}
              >
                <Box
                  sx={{
                    mt: 1,
                    maxHeight: 200,
                    overflow: "auto",
                    fontFamily: MONO,
                    fontSize: 12,
                    lineHeight: 1.5,
                    whiteSpace: "pre-wrap",
                    overflowWrap: "anywhere",
                  }}
                >
                  {shown.error_msg
                    ? redactPaths(shown.error_msg)
                    : t("common:unknownError")}
                </Box>
              </Callout>
            )}

            {shown.status === "cancelled" && (
              <Callout
                tone={theme.palette.cancelled.text}
                Icon={DoNotDisturbOnOutlinedIcon}
                title={t("common:jobQueue.jobCancelled")}
              />
            )}
          </Box>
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
        <DashButton tone="secondary" onClick={onClose} autoFocus>
          {t("common:close")}
        </DashButton>
      </DialogActions>
    </Dialog>
  );
}
