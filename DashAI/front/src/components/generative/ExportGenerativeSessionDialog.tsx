import { useEffect, useState } from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import IosShareRoundedIcon from "@mui/icons-material/IosShareRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import {
  exportGenerativeSession,
  getGenerativeSessionExportPreview,
} from "../../api/session";
import type { IGenerativeSessionExportPreview } from "../../types/session";
import { getApiErrorMessageAsync as getApiErrorMessageAsyncJs } from "../../utils/apiError";
import { triggerDownload as triggerDownloadJs } from "../../utils/downloadArtifact";
import {
  formatBytes as formatBytesJs,
  sessionFilename as sessionFilenameJs,
} from "../../utils/sessionFile";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import ModelFormDialog from "../models/session/ModelFormDialog";
import PickRow from "../models/session/PickRow";
import type { SessionId } from "./generativeTypes";

const getApiErrorMessageAsync = getApiErrorMessageAsyncJs as unknown as (
  error: unknown,
) => Promise<string>;
const triggerDownload = triggerDownloadJs as unknown as (
  blob: Blob,
  filename: string,
) => void;
const formatBytes = formatBytesJs as unknown as (bytes: number) => string;
const sessionFilename = sessionFilenameJs as unknown as (
  name: string,
) => string;

interface ExportGenerativeSessionDialogProps {
  open: boolean;
  sessionId: SessionId | null;
  onClose: () => void;
}

export default function ExportGenerativeSessionDialog({
  open,
  sessionId,
  onClose,
}: ExportGenerativeSessionDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "models", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const [preview, setPreview] =
    useState<IGenerativeSessionExportPreview | null>(null);
  const [includeConversation, setIncludeConversation] = useState(false);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    if (!open || sessionId == null) return undefined;
    let cancelled = false;
    setPreview(null);
    setIncludeConversation(false);
    getGenerativeSessionExportPreview(sessionId)
      .then((data) => {
        if (!cancelled) setPreview(data);
      })
      .catch(() => {
        if (cancelled) return;
        enqueueSnackbar(t("generative:error.loadExportPreview"), {
          variant: "error",
        });
        onClose();
      });
    return () => {
      cancelled = true;
    };
  }, [open, sessionId]);

  const handleExport = async () => {
    if (!preview || sessionId == null) return;
    setExporting(true);
    try {
      const blob = await exportGenerativeSession(sessionId, {
        includeConversation,
      });
      triggerDownload(blob, sessionFilename(preview.session_name));
      onClose();
    } catch (error) {
      const reason = await getApiErrorMessageAsync(error);
      const message = t("generative:error.exportSession");
      enqueueSnackbar(reason ? `${message}: ${reason}` : message, {
        variant: "error",
      });
    } finally {
      setExporting(false);
    }
  };

  const hasMessages = (preview?.message_count ?? 0) > 0;
  const size =
    (preview?.documents_size_bytes ?? 0) +
    (includeConversation ? (preview?.media_size_bytes ?? 0) : 0);
  const conversationHelp = hasMessages
    ? [
        (preview?.media_size_bytes ?? 0) > 0 &&
          t("generative:label.includeConversationImages"),
        t("generative:label.includeConversationHelp"),
      ]
        .filter(Boolean)
        .join(" ")
    : t("generative:label.noConversation");

  return (
    <ModelFormDialog
      open={open}
      onClose={onClose}
      busy={exporting}
      maxWidth="sm"
      minHeight={0}
      title={t("models:label.exportSessionTitle", {
        name: preview?.session_name ?? "",
      })}
      icon={<IosShareRoundedIcon />}
      tone={theme.palette.primary.main}
      primaryLabel={t("common:export")}
      onPrimary={handleExport}
      primaryDisabled={!preview || exporting}
    >
      {!preview ? (
        <Box
          sx={{
            py: 6,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 2,
            color: "text.secondary",
          }}
        >
          <CircularProgress size={20} />
          <Typography variant="subtitle2">
            <LoadingText>{t("common:loading")}</LoadingText>
          </Typography>
        </Box>
      ) : (
        <>
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {t("generative:label.exportIncludes")}
          </Typography>
          <PickRow
            title={t("generative:label.exportItemConfiguration")}
            selected
            disabled
            onToggle={() => undefined}
          />
          {preview.document_count > 0 && (
            <PickRow
              title={t("generative:label.exportItemDocuments", {
                count: preview.document_count,
              })}
              selected
              disabled
              onToggle={() => undefined}
            />
          )}
          <PickRow
            title={t("generative:label.includeConversation", {
              count: preview.message_count,
            })}
            description={conversationHelp}
            selected={includeConversation}
            disabled={!hasMessages}
            onToggle={() => setIncludeConversation((previous) => !previous)}
          />
          {includeConversation && preview.unfinished_count > 0 && (
            <Callout
              tone={theme.palette.info.main}
              Icon={InfoOutlinedIcon}
              title={t("generative:label.unfinishedNotExported", {
                count: preview.unfinished_count,
              })}
            />
          )}
          {size > 0 && (
            <Callout
              tone={theme.palette.info.main}
              Icon={InfoOutlinedIcon}
              title={t("models:label.approxSize", { size: formatBytes(size) })}
            />
          )}
        </>
      )}
    </ModelFormDialog>
  );
}
