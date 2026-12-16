import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import {
  Box,
  ButtonBase,
  LinearProgress,
  Stack,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import VisibilityIcon from "@mui/icons-material/Visibility";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import {
  ATTACH_STATUS,
  FAILURE_CODE,
  FILE_STATUS,
  UPLOAD_PHASE,
} from "./uploadConstants";
import LoadingText from "../../../shared/LoadingText";
import Callout from "../../../shared/Callout";
import DashButton from "../../../shared/DashButton";
import StatusMark from "../../../shared/logo/StatusMark";

const ITEM_LIST_MAX_HEIGHT = 320;

const SUMMARY_LINE_SX = {
  mt: 0.5,
  fontSize: "subtitle2.fontSize",
  lineHeight: 1.5,
  color: "text.secondary",
};

/**
 * @param {object} theme - The MUI theme.
 * @param {object} item - A progress item.
 * @returns {string} The dot color for the item status.
 */
function statusTone(theme, item) {
  if (item.status === FILE_STATUS.ERROR)
    return item.failure?.code === FAILURE_CODE.CANCELLED
      ? theme.palette.cancelled.main
      : theme.palette.error.main;
  if (item.status === FILE_STATUS.READY) return theme.palette.success.main;
  if (item.status === FILE_STATUS.PENDING) return theme.palette.text.secondary;
  return theme.palette.info.main;
}

function statusMarkState(item) {
  if (item.status === FILE_STATUS.ERROR)
    return item.failure?.code === FAILURE_CODE.CANCELLED ? "partial" : "done";
  if (item.status === FILE_STATUS.READY) return "done";
  if (item.status === FILE_STATUS.PENDING || item.status === FILE_STATUS.QUEUED)
    return "waiting";
  return "active";
}

const STATUS_LABEL_KEY = Object.freeze({
  [FILE_STATUS.PENDING]: "generative:documentUpload.status.pending",
  [FILE_STATUS.UPLOADING]: "generative:documentUpload.status.uploading",
  [FILE_STATUS.QUEUED]: "generative:documentUpload.status.queued",
  [FILE_STATUS.PROCESSING]: "generative:documentUpload.status.processing",
  [FILE_STATUS.READY]: "generative:documentUpload.status.ready",
  [FILE_STATUS.ERROR]: "generative:documentUpload.status.error",
});

/**
 * @param {{code: string, detail: string}} failure - A failure descriptor.
 * @param {Function} t - Translation function.
 * @returns {string} The reason to show for it.
 */
function failureLabel(failure, t) {
  switch (failure.code) {
    case FAILURE_CODE.CANCELLED:
      return t("common:jobQueue.jobCancelled");
    case FAILURE_CODE.BATCH:
      return failure.detail || t("generative:documentUpload.batchFailed");
    case FAILURE_CODE.ENQUEUE:
      return t("generative:documentUpload.enqueueFailed", {
        reason:
          failure.detail || t("generative:documentUpload.parseFailedReason"),
      });
    case FAILURE_CODE.FOLDER_NAME:
      return t("generative:documentUpload.folderNameRequired");
    case FAILURE_CODE.PARSER:
      return t("generative:documentUpload.parserRequired");
    case FAILURE_CODE.TIMEOUT:
      return t("generative:documentUpload.timeoutReason");
    default:
      return t("generative:documentUpload.parseFailedReason");
  }
}

/**
 * Shows the per-file progress of an upload run and its final summary.
 *
 * @param {object}   props
 * @param {string}   props.phase - The upload phase.
 * @param {object}   props.progress - `{ completed, total, items }`.
 * @param {Array}    props.failures - Failures with `{ name, code, detail }`.
 * @param {Array}    props.skipped - Files left out by the picker.
 * @param {object}   props.attach - `{ status, ids, failure }`.
 * @param {string}   props.requestedFolderName - Folder name the user typed.
 * @param {string|null} props.resolvedFolderName - Folder name actually used.
 * @param {number}   props.renamedCount - Documents renamed to avoid a duplicate.
 * @param {Function} [props.onRetryAttach] - Retries the failed attach.
 * @param {object}   [props.titleRef] - Focus target for the dialog heading.
 * @returns {JSX.Element}
 */
export default function UploadProgressPanel({
  phase,
  progress,
  failures,
  skipped,
  attach,
  requestedFolderName,
  resolvedFolderName,
  renamedCount,
  onRetryAttach,
  onPreviewDocument,
  titleRef,
}) {
  const { t } = useTranslation(["generative", "common"]);
  const theme = useTheme();
  const reduceMotion = useMediaQuery("(prefers-reduced-motion: reduce)");
  const total = progress.total;
  const completed = Math.min(progress.completed, total);
  const readyCount = progress.items.filter(
    (item) => item.status === FILE_STATUS.READY,
  ).length;
  const errorCount = progress.items.filter(
    (item) => item.status === FILE_STATUS.ERROR,
  ).length;
  const isProcessing = phase === UPLOAD_PHASE.PROCESSING;
  const isDone = phase === UPLOAD_PHASE.DONE;
  const readyPercent = total > 0 ? Math.round((readyCount / total) * 100) : 0;
  const percent = isDone
    ? 100
    : total > 0
      ? Math.round((completed / total) * 100)
      : 0;
  const endedWithFailures = isDone && (errorCount > 0 || failures.length > 0);
  const attachFailed = attach.status === ATTACH_STATUS.FAILED;
  const attachPending =
    attach.status === ATTACH_STATUS.PENDING && attach.ids.length > 0;
  const folderRenamed =
    resolvedFolderName != null &&
    resolvedFolderName !== requestedFolderName.trim();

  return (
    <Stack
      role="status"
      spacing={2}
      sx={{
        minWidth: 0,
        height: "100%",
        flex: 1,
        overflowY: "auto",
        overscrollBehavior: "contain",
        pr: 0.5,
      }}
    >
      <Box>
        <Typography
          ref={titleRef}
          tabIndex={-1}
          variant="body1"
          sx={{ fontWeight: 600 }}
        >
          {t("generative:documentUpload.progressTitle")}
        </Typography>
        <Typography variant="body2" color="text.secondary" aria-live="polite">
          {t("generative:documentUpload.progressSummary", {
            completed,
            total,
          })}
        </Typography>
      </Box>

      <LinearProgress
        variant={
          isProcessing && !reduceMotion ? "indeterminate" : "determinate"
        }
        value={isProcessing && reduceMotion ? readyPercent : percent}
        color={endedWithFailures ? "warning" : "primary"}
      />

      {folderRenamed && (
        <Callout
          tone={theme.palette.info.main}
          Icon={InfoOutlinedIcon}
          title={t("generative:documentUpload.folderRenamed", {
            name: resolvedFolderName,
          })}
        />
      )}

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          maxHeight: ITEM_LIST_MAX_HEIGHT,
          overflowY: "auto",
          overscrollBehavior: "contain",
          border: `1px solid ${theme.palette.ui.borderMed}`,
          borderRadius: `${theme.layout.radius.surface}px`,
          p: 1.5,
        }}
      >
        {progress.items.map((item) => {
          const basename = item.relativePath
            ? item.relativePath.split("/").pop()
            : item.name;
          const previewable =
            item.status === FILE_STATUS.READY &&
            item.document?.file_type === "pdf";
          const Row = previewable ? ButtonBase : Box;
          return (
            <Row
              key={item.key}
              onClick={
                previewable && onPreviewDocument
                  ? () => onPreviewDocument(item.document)
                  : undefined
              }
              aria-label={
                previewable
                  ? `${item.name}, ${t("documentsBar.preview")}`
                  : undefined
              }
              sx={{
                display: "flex",
                alignItems: "flex-start",
                justifyContent: "space-between",
                gap: 1.5,
                width: "100%",
                px: 0.5,
                py: 0.75,
                borderRadius: 1,
                textAlign: "left",
                ...(previewable &&
                  onPreviewDocument && {
                    cursor: "pointer",
                    "@media (hover: hover)": {
                      "&:hover": { bgcolor: "action.hover" },
                    },
                    "&.Mui-focusVisible": {
                      outline: "2px solid",
                      outlineColor: "primary.main",
                      outlineOffset: -2,
                    },
                  }),
              }}
            >
              <Box
                component="span"
                sx={{
                  display: "flex",
                  flexDirection: "column",
                  minWidth: 0,
                  flex: 1,
                }}
              >
                <Typography
                  variant="body2"
                  component="span"
                  noWrap
                  title={item.relativePath ?? item.name}
                  sx={{ display: "block" }}
                >
                  {item.name}
                </Typography>
                {basename !== item.name && (
                  <Typography
                    variant="caption"
                    component="span"
                    color="text.secondary"
                    noWrap
                    title={item.relativePath}
                    sx={{ display: "block" }}
                  >
                    {item.relativePath}
                  </Typography>
                )}
                {item.status === FILE_STATUS.ERROR && item.failure && (
                  <Typography
                    variant="caption"
                    component="span"
                    sx={{
                      display: "block",
                      color:
                        item.failure.code === FAILURE_CODE.CANCELLED
                          ? theme.palette.cancelled.text
                          : "error.main",
                    }}
                  >
                    {failureLabel(item.failure, t)}
                  </Typography>
                )}
                {item.status === FILE_STATUS.ERROR &&
                  item.failure?.code === FAILURE_CODE.PARSE &&
                  item.failure.detail && (
                    <Typography
                      variant="code"
                      component="span"
                      sx={{
                        display: "block",
                        mt: 0.5,
                        lineHeight: 1.5,
                        color: "text.secondary",
                        whiteSpace: "pre-wrap",
                        overflowWrap: "anywhere",
                      }}
                    >
                      {item.failure.detail}
                    </Typography>
                  )}
              </Box>
              {previewable && (
                <VisibilityIcon
                  fontSize="small"
                  color="action"
                  aria-hidden="true"
                />
              )}
              <Box
                component="span"
                sx={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 1.25,
                  flexShrink: 0,
                  pt: 0.25,
                }}
              >
                <StatusMark
                  color={statusTone(theme, item)}
                  state={statusMarkState(item)}
                />
                <Typography
                  variant="body2"
                  component="span"
                  sx={{ color: "text.secondary" }}
                >
                  {item.failure?.code === FAILURE_CODE.CANCELLED
                    ? t("common:cancelled")
                    : t(
                        STATUS_LABEL_KEY[item.status] ??
                          STATUS_LABEL_KEY[FILE_STATUS.PENDING],
                      )}
                </Typography>
              </Box>
            </Row>
          );
        })}
      </Box>

      {!isDone && (
        <Typography variant="caption" color="text.secondary">
          {t("generative:documentUpload.processingNotice")}
        </Typography>
      )}

      {attachPending && (
        <Callout
          tone={theme.palette.info.main}
          Icon={InfoOutlinedIcon}
          title={
            <LoadingText>
              {t("generative:documentUpload.attachRetrying")}
            </LoadingText>
          }
        />
      )}

      {attachFailed && (
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineRoundedIcon}
          title={t("generative:documentUpload.attachFailedSummary", {
            count: attach.ids.length,
          })}
          action={
            onRetryAttach && (
              <DashButton
                startIcon={<ReplayRoundedIcon />}
                onClick={onRetryAttach}
              >
                {t("generative:documentUpload.retryAttach")}
              </DashButton>
            )
          }
        >
          {attach.failure?.detail && (
            <Typography variant="subtitle2" sx={SUMMARY_LINE_SX}>
              {attach.failure.detail}
            </Typography>
          )}
        </Callout>
      )}

      {isDone && !attachFailed && !attachPending && (
        <Callout
          tone={
            errorCount > 0
              ? theme.palette.warning.main
              : theme.palette.success.main
          }
          Icon={
            errorCount > 0
              ? WarningAmberRoundedIcon
              : CheckCircleOutlineRoundedIcon
          }
          title={
            <Box component="span" aria-live="polite">
              {t("generative:documentUpload.doneSummary", {
                count: readyCount,
              })}
            </Box>
          }
        >
          {failures.length > 0 && (
            <Typography variant="subtitle2" sx={SUMMARY_LINE_SX}>
              {t("generative:documentUpload.failedSummary", {
                count: failures.length,
              })}
            </Typography>
          )}
          {errorCount > 0 && (
            <Typography variant="subtitle2" sx={SUMMARY_LINE_SX}>
              {t("generative:documentUpload.failedDocumentsInData")}
            </Typography>
          )}
          {renamedCount > 0 && (
            <Typography variant="subtitle2" sx={SUMMARY_LINE_SX}>
              {t("generative:documentUpload.renamedSummary", {
                count: renamedCount,
              })}
            </Typography>
          )}
        </Callout>
      )}

      {skipped.length > 0 && (
        <Callout
          tone={theme.palette.info.main}
          Icon={InfoOutlinedIcon}
          title={t("generative:documentUpload.skippedSummary", {
            count: skipped.length,
          })}
        />
      )}
    </Stack>
  );
}

UploadProgressPanel.propTypes = {
  phase: PropTypes.string.isRequired,
  progress: PropTypes.shape({
    completed: PropTypes.number,
    total: PropTypes.number,
    items: PropTypes.arrayOf(PropTypes.object),
  }).isRequired,
  failures: PropTypes.arrayOf(PropTypes.object).isRequired,
  skipped: PropTypes.arrayOf(PropTypes.object).isRequired,
  attach: PropTypes.shape({
    status: PropTypes.string,
    ids: PropTypes.arrayOf(PropTypes.number),
    failure: PropTypes.object,
  }).isRequired,
  requestedFolderName: PropTypes.string.isRequired,
  resolvedFolderName: PropTypes.string,
  renamedCount: PropTypes.number,
  onRetryAttach: PropTypes.func,
  onPreviewDocument: PropTypes.func,
  titleRef: PropTypes.shape({ current: PropTypes.any }),
};
