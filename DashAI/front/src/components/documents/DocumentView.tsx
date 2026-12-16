import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  Box,
  CircularProgress,
  LinearProgress,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import AddIcon from "@mui/icons-material/Add";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import FileDownloadOutlinedIcon from "@mui/icons-material/FileDownloadOutlined";
import DeleteIcon from "@mui/icons-material/Delete";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import DocumentReader from "./DocumentReader";
import DocumentRightBar, { type DocumentBarState } from "./DocumentRightBar";
import DocumentSpecSheet from "./DocumentSpecSheet";
import BackCrumb from "../shared/BackCrumb";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import { SpecStatus } from "../shared/SpecSheet";
import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import { useDatasetsAndNotebooks } from "../custom/contexts/DatasetsAndNotebooksContext";
import {
  getDocument,
  getDocumentContent,
  getDocumentOutline,
  getDocumentSourceDownloadAbsoluteUrl,
  getDocumentSourceViewAbsoluteUrl,
  hasDocumentSource,
  type IDataDocument,
} from "../../api/documents";
import { DOCUMENT_STATUS } from "../../hooks/datasets/useDocuments";
import { dashButtonSx } from "../../styles/dashButton";
import type { DataFolder } from "../notebooks/dataTypes/dataModule";
import LoadingText from "../shared/LoadingText";
import DataNotFoundState from "../shared/DataNotFoundState";
import useDocumentJobError from "../../hooks/datasets/useDocumentJobError";
import useDocumentJobProgress from "../../hooks/datasets/useDocumentJobProgress";

interface DocumentViewContext {
  folders?: DataFolder[];
  setRightBarContent: (content: ReactNode) => void;
  deleteDocumentById?: (id: number) => Promise<boolean>;
  fetchDocuments?: () => Promise<unknown>;
}

interface DocumentViewProps {
  dataDocument?: IDataDocument | null;
  documentId?: number | null;
  onNewNotebook?: () => void;
}

const barStateOf = (
  dataDocument: IDataDocument | null | undefined,
  missing: boolean,
): DocumentBarState => {
  if (!dataDocument) return missing ? "missing" : "loading";
  if (dataDocument.status === DOCUMENT_STATUS.FINISHED) return "ready";
  if (dataDocument.status === DOCUMENT_STATUS.ERROR) return "failed";
  if (dataDocument.status === DOCUMENT_STATUS.CANCELLED) return "cancelled";
  return "processing";
};

export default function DocumentView({
  dataDocument,
  documentId,
  onNewNotebook,
}: DocumentViewProps) {
  const theme = useTheme();
  const navigate = useNavigate();
  const { t } = useTranslation(["datasets", "common"]);
  const { folders, setRightBarContent, deleteDocumentById, fetchDocuments } =
    useDatasetsAndNotebooks() as unknown as DocumentViewContext;
  const [missing, setMissing] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [sourceAvailable, setSourceAvailable] = useState(false);
  const id = dataDocument?.id ?? documentId ?? null;
  const barState = barStateOf(dataDocument, missing);
  const jobError = useDocumentJobError(
    dataDocument?.id,
    dataDocument?.name,
    dataDocument?.created,
    barState === "failed",
  );
  const jobProgress = useDocumentJobProgress(
    dataDocument?.id,
    dataDocument?.name,
    barState === "processing",
  );
  const progressLabels: Record<string, string> = {
    "Storing source file": t("datasets:document.progress.storing"),
    "Parsing document": t("datasets:document.progress.parsing"),
    "Applying converter pipeline": t("datasets:document.progress.converting"),
    "Saving document": t("datasets:document.progress.saving"),
  };
  const progressLabel = jobProgress?.message
    ? progressLabels[jobProgress.message]
    : undefined;

  const fetchPage = useCallback(
    (contentType: string, offset: number, limit: number) =>
      getDocumentContent(Number(id), contentType, offset, limit),
    [id],
  );
  const fetchOutline = useCallback(() => getDocumentOutline(Number(id)), [id]);

  useEffect(() => {
    if (dataDocument || documentId == null) return undefined;
    let cancelled = false;
    getDocument(documentId)
      .then(() => {
        if (!cancelled) void fetchDocuments?.();
      })
      .catch((error: { response?: { status?: number } }) => {
        if (!cancelled && error.response?.status === 404) setMissing(true);
      });
    return () => {
      cancelled = true;
    };
  }, [dataDocument, documentId, fetchDocuments]);

  useEffect(() => {
    if (barState === "ready") return;
    setRightBarContent(<DocumentRightBar state={barState} />);
  }, [barState, setRightBarContent]);

  useEffect(() => () => setRightBarContent(null), [setRightBarContent]);

  useEffect(() => {
    setSourceAvailable(false);
    if (barState !== "ready" || id == null) return undefined;
    let cancelled = false;
    hasDocumentSource(Number(id)).then((available) => {
      if (!cancelled) setSourceAvailable(available);
    });
    return () => {
      cancelled = true;
    };
  }, [barState, id]);

  const goToData = () => navigate("/app/data");

  const frame = (children: ReactNode) => (
    <Box sx={{ px: 5, pt: 3, pb: 6 }}>
      <BackCrumb
        onBack={goToData}
        items={[
          { label: t("common:data"), onClick: goToData },
          ...(dataDocument ? [{ label: dataDocument.name }] : []),
        ]}
      />
      {children}
    </Box>
  );

  if (!dataDocument) {
    if (missing) {
      return frame(
        <DataNotFoundState message={t("datasets:document.notFound")} />,
      );
    }
    return (
      <Box
        role="status"
        sx={{
          height: "100%",
          minHeight: 240,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 3,
        }}
      >
        <CircularProgress size={24} />
        <Typography variant="body1" color="text.secondary">
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      </Box>
    );
  }

  const handleDelete = async () => {
    setDeleteOpen(false);
    if (!deleteDocumentById) return;
    const deleted = await deleteDocumentById(dataDocument.id);
    if (deleted) goToData();
  };

  const notebookBlocked = barState !== "ready";
  const newNotebookButton = (
    <Tooltip
      title={
        notebookBlocked ? t("datasets:error.documentNotReadyForNotebook") : ""
      }
    >
      <Box component="span" sx={{ display: "inline-flex" }}>
        <Box
          component="button"
          type="button"
          disabled={notebookBlocked || !onNewNotebook}
          onClick={onNewNotebook}
          sx={dashButtonSx(theme, "primary")}
        >
          <AddIcon />
          {t("datasets:button.newNotebook")}
        </Box>
      </Box>
    </Tooltip>
  );

  const sourceActions = sourceAvailable ? (
    <>
      <Box
        component="a"
        href={getDocumentSourceViewAbsoluteUrl(dataDocument.id)}
        target="_blank"
        rel="noopener noreferrer"
        sx={dashButtonSx(theme, "secondary")}
      >
        <OpenInNewIcon />
        {t("datasets:document.openOriginal")}
      </Box>
      <Box
        component="a"
        href={getDocumentSourceDownloadAbsoluteUrl(dataDocument.id)}
        download={dataDocument.file_name ?? true}
        sx={dashButtonSx(theme, "secondary")}
      >
        <FileDownloadOutlinedIcon />
        {t("datasets:document.download")}
      </Box>
    </>
  ) : null;

  if (barState === "failed" || barState === "cancelled") {
    const cancelled = barState === "cancelled";
    const sessions = (dataDocument.sessions ?? []).map(
      (session) => session.name,
    );
    return frame(
      <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <DocumentSpecSheet
          document={dataDocument}
          folders={folders}
          status={
            <SpecStatus
              label={
                cancelled
                  ? t("datasets:document.statusCancelled")
                  : t("datasets:document.statusError")
              }
              tone={
                cancelled
                  ? theme.palette.cancelled.main
                  : theme.palette.error.main
              }
              state={cancelled ? "partial" : "done"}
            />
          }
        />
        <Callout
          tone={
            cancelled ? theme.palette.cancelled.text : theme.palette.error.main
          }
          Icon={
            cancelled ? DoNotDisturbOnOutlinedIcon : ErrorOutlineRoundedIcon
          }
          title={
            cancelled
              ? t("datasets:document.statusCancelled")
              : t("datasets:document.statusError")
          }
          action={
            <DashButton
              startIcon={<DeleteIcon />}
              disabled={!deleteDocumentById}
              onClick={() => setDeleteOpen(true)}
            >
              {t("common:delete")}
            </DashButton>
          }
        >
          <Typography
            variant="subtitle2"
            sx={{
              mt: 0.5,
              lineHeight: 1.5,
              color: "text.secondary",
            }}
          >
            {cancelled
              ? t("datasets:document.cancelledHint")
              : t("datasets:document.errorHint")}
          </Typography>
          {!cancelled && jobError && (
            <Typography
              component="p"
              variant="code"
              sx={{
                mt: 1.5,
                lineHeight: 1.5,
                color: "text.secondary",
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere",
              }}
            >
              {jobError}
            </Typography>
          )}
        </Callout>
        <DeleteConfirmationModal
          open={deleteOpen}
          onClose={() => setDeleteOpen(false)}
          onConfirm={handleDelete}
          content={t("datasets:document.confirmDelete", {
            name: dataDocument.name,
          })}
          warning={
            sessions.length > 0
              ? t("datasets:document.cascadeWarning", {
                  sessions: sessions.join(", "),
                })
              : undefined
          }
        />
      </Box>,
    );
  }

  if (barState === "processing") {
    return frame(
      <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <DocumentSpecSheet
          document={dataDocument}
          folders={folders}
          status={
            <SpecStatus
              label={t("datasets:document.statusProcessing")}
              tone={theme.palette.info.main}
              state="active"
            />
          }
          actions={newNotebookButton}
        />
        <Box
          role="status"
          sx={{
            minHeight: 200,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 3,
            border: `1px dashed ${theme.palette.ui.borderMed}`,
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
            p: 6,
          }}
        >
          <CircularProgress color="primary" size={28} />
          <Typography variant="body1" sx={{ fontWeight: 600 }}>
            <LoadingText>{t("datasets:document.processingTitle")}</LoadingText>
          </Typography>
          {jobProgress?.progress != null && (
            <LinearProgress
              variant="determinate"
              value={jobProgress.progress}
              aria-label={t("datasets:document.processingTitle")}
              sx={{ width: "100%", maxWidth: 280, borderRadius: 999 }}
            />
          )}
          <Typography variant="body2" color="text.secondary" textAlign="center">
            {progressLabel ?? t("datasets:document.processingMessage")}
          </Typography>
        </Box>
      </Box>,
    );
  }

  return frame(
    <Box sx={{ display: "flex", flexDirection: "column", gap: 4 }}>
      <DocumentSpecSheet
        document={dataDocument}
        folders={folders}
        actions={
          <>
            {sourceActions}
            {newNotebookButton}
          </>
        }
      />
      <DocumentReader
        fetchPage={fetchPage}
        fetchOutline={fetchOutline}
        imageCount={dataDocument.content_counts?.Image ?? 0}
        totalPages={dataDocument.total_pages}
      />
    </Box>,
  );
}
