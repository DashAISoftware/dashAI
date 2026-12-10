import { useCallback, useEffect, useState } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import { createPortal } from "react-dom";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import DashButton from "../../shared/DashButton";
import { useNavigate } from "react-router-dom";
import DocumentRenderer from "../../documents/DocumentRenderer";
import {
  LoadMoreFooter,
  usePagedContent,
} from "../../documents/DocumentReader";
import RAGAdvancedDialog from "../../shared/RAGAdvancedDialog";
import { getDocument, getDocumentContent } from "../../../api/documents";
import { DOCUMENT_STATUS } from "../../../hooks/datasets/useDocuments";
import LoadingText from "../../shared/LoadingText";
import Callout from "../../shared/Callout";
import OperationState from "../../models/runResults/OperationState";
import useDocumentJobError from "../../../hooks/datasets/useDocumentJobError";

function CenteredState({ children }) {
  return (
    <Box
      sx={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 2,
        p: 4,
        textAlign: "center",
      }}
    >
      {children}
    </Box>
  );
}

function RetryButton({ onClick }) {
  const { t } = useTranslation(["common"]);
  return (
    <DashButton startIcon={<ReplayRoundedIcon />} onClick={onClick}>
      {t("common:retry")}
    </DashButton>
  );
}

function DocumentPreviewBody({ dataDocument }) {
  const { t } = useTranslation(["datasets", "common"]);
  const theme = useTheme();
  const documentId = dataDocument.id;
  const fetchPage = useCallback(
    (contentType, offset, limit) =>
      getDocumentContent(documentId, contentType, offset, limit),
    [documentId],
  );
  const content = usePagedContent(fetchPage, "all", true);

  const isEmpty = Object.values(dataDocument.content_counts || {}).every(
    (count) => !count,
  );

  if (content.items.length === 0) {
    if (content.failed)
      return (
        <CenteredState>
          <OperationState kind="failed">
            {t("datasets:document.loadingFailed")}
          </OperationState>
          <RetryButton onClick={() => void content.loadMore()} />
        </CenteredState>
      );
    return (
      <CenteredState>
        {isEmpty ? (
          <OperationState kind="empty">
            {t("datasets:document.noContent")}
          </OperationState>
        ) : (
          <OperationState kind="loading">
            <LoadingText>{t("common:loading")}</LoadingText>
          </OperationState>
        )}
      </CenteredState>
    );
  }

  return (
    <Box
      sx={{
        flex: 1,
        minHeight: 0,
        overflowY: "auto",
        overscrollBehavior: "contain",
        p: { xs: 2, md: 4 },
      }}
    >
      <Box
        sx={{
          maxWidth: 860,
          mx: "auto",
          bgcolor: "background.box",
          borderRadius: 1,
          p: { xs: 2, md: 4 },
        }}
      >
        <DocumentRenderer
          items={content.items}
          mode="read"
          totalPages={dataDocument.total_pages}
        />
      </Box>
      {content.failed && (
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineRoundedIcon}
          title={t("datasets:document.loadingFailed")}
          action={<RetryButton onClick={() => void content.loadMore()} />}
          sx={{ maxWidth: 860, mx: "auto", mt: 3 }}
        />
      )}
      <LoadMoreFooter content={content} />
    </Box>
  );
}

const PROCESSING_POLL_MS = 3000;

export default function DocumentPreviewModal({ open, onClose, document }) {
  const { t } = useTranslation(["generative", "datasets", "common"]);
  const navigate = useNavigate();
  const [dataDocument, setDataDocument] = useState(null);
  const [status, setStatus] = useState("loading");
  const [attempt, setAttempt] = useState(0);
  const jobError = useDocumentJobError(
    dataDocument?.id,
    dataDocument?.name,
    dataDocument?.created,
    dataDocument?.status === DOCUMENT_STATUS.ERROR,
  );

  useEffect(() => {
    if (!open || !document) {
      setDataDocument(null);
      setStatus("loading");
      return undefined;
    }
    let cancelled = false;
    setStatus("loading");
    getDocument(document.id)
      .then((loaded) => {
        if (cancelled) return;
        setDataDocument(loaded);
        setStatus("ready");
      })
      .catch(() => {
        if (!cancelled) {
          setDataDocument(null);
          setStatus("error");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [open, document, attempt]);

  const processing =
    status === "ready" &&
    dataDocument != null &&
    ![
      DOCUMENT_STATUS.FINISHED,
      DOCUMENT_STATUS.ERROR,
      DOCUMENT_STATUS.CANCELLED,
    ].includes(dataDocument.status);

  useEffect(() => {
    if (!open || !document || !processing) return undefined;
    let cancelled = false;
    const timer = setInterval(() => {
      getDocument(document.id)
        .then((loaded) => {
          if (!cancelled && loaded?.status !== dataDocument.status)
            setDataDocument(loaded);
        })
        .catch(() => undefined);
    }, PROCESSING_POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [open, document, processing, dataDocument?.status]);

  const openInData = () => {
    onClose();
    navigate(`/app/data/documents/${document.id}`);
  };

  const renderContent = () => {
    if (status === "loading")
      return (
        <CenteredState>
          <OperationState kind="loading">
            <LoadingText>{t("common:loading")}</LoadingText>
          </OperationState>
        </CenteredState>
      );
    if (status === "error")
      return (
        <CenteredState>
          <OperationState kind="failed">
            {t("generative:rag.documentPreview.loadFailed")}
          </OperationState>
          <RetryButton onClick={() => setAttempt((value) => value + 1)} />
        </CenteredState>
      );
    if (dataDocument.status === DOCUMENT_STATUS.ERROR)
      return (
        <CenteredState>
          <OperationState kind="failed" detail={jobError}>
            {t("datasets:document.errorMessage")}
          </OperationState>
        </CenteredState>
      );
    if (dataDocument.status === DOCUMENT_STATUS.CANCELLED)
      return (
        <CenteredState>
          <OperationState kind="cancelled">
            {t("datasets:document.cancelledMessage")}
          </OperationState>
        </CenteredState>
      );
    if (dataDocument.status !== DOCUMENT_STATUS.FINISHED)
      return (
        <CenteredState>
          <OperationState kind="running">
            <LoadingText>{t("datasets:document.processingTitle")}</LoadingText>
          </OperationState>
        </CenteredState>
      );
    return (
      <DocumentPreviewBody key={dataDocument.id} dataDocument={dataDocument} />
    );
  };

  const dialogContent = (
    <RAGAdvancedDialog
      open={open}
      onClose={onClose}
      title={document?.name ?? t("generative:rag.documentPreview.title")}
      maxWidth="lg"
      minHeight={0}
      paperSx={{
        height: "85vh",
        bgcolor: "background.paper",
        backgroundImage: "none",
      }}
      contentSx={{
        p: 0,
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
        overflow: "hidden",
      }}
      actions={
        <>
          <DashButton
            tone="text"
            startIcon={<OpenInNewIcon />}
            disabled={!document}
            onClick={openInData}
          >
            {t("generative:rag.documentPreview.openInData")}
          </DashButton>
          <DashButton onClick={onClose}>{t("common:close")}</DashButton>
        </>
      }
    >
      {renderContent()}
    </RAGAdvancedDialog>
  );

  return createPortal(dialogContent, globalThis.document.body);
}

CenteredState.propTypes = {
  children: PropTypes.node,
};

RetryButton.propTypes = {
  onClick: PropTypes.func.isRequired,
};

DocumentPreviewBody.propTypes = {
  dataDocument: PropTypes.object.isRequired,
};

DocumentPreviewModal.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  document: PropTypes.object,
};
