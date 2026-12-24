import { useRef, useState, type ChangeEvent, type ReactNode } from "react";
import {
  Box,
  CircularProgress,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import FileDownloadRoundedIcon from "@mui/icons-material/FileDownloadRounded";
import { FileDownload } from "@mui/icons-material";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import { useNavigate } from "react-router-dom";
import { importGenerativeSession } from "../../api/session";
import type { IGenerativeSessionImportResult } from "../../types/session";
import { describeSessionImportError as describeSessionImportErrorJs } from "../../utils/sessionImportError";
import { startComponentDownload as startComponentDownloadJs } from "../models/model/ComponentDownloadControl";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import ModelFormDialog from "../models/session/ModelFormDialog";
import { dashButtonSx } from "../../styles/dashButton";
import { sessionRouteFor as sessionRouteForJs } from "./workflowEntryPoints";

type Translate = (key: string, options?: Record<string, unknown>) => string;

interface ImportError {
  message: string;
  pluginsLink?: string | null;
}

type MissingDownload = IGenerativeSessionImportResult["needs_download"][number];

const describeSessionImportError = describeSessionImportErrorJs as unknown as (
  error: unknown,
  t: Translate,
  options?: { messageKeys?: Record<string, string> },
) => ImportError;
const startComponentDownload = startComponentDownloadJs as unknown as (args: {
  component: MissingDownload;
  enqueueSnackbar: ReturnType<typeof useSnackbar>["enqueueSnackbar"];
  t: Translate;
}) => Promise<void>;
const sessionRouteFor = sessionRouteForJs as unknown as (
  workflowName: string,
  sessionId: number,
) => string;

type Phase = "closed" | "warning" | "importing" | "result" | "error";

interface ImportGenerativeSessionButtonProps {
  onImported?: () => Promise<unknown> | unknown;
}

const CalloutText = ({ children }: { children: ReactNode }) => (
  <Box
    component="span"
    sx={{
      display: "block",
      fontSize: "subtitle2.fontSize",
      fontWeight: 500,
      lineHeight: 1.5,
    }}
  >
    {children}
  </Box>
);

export default function ImportGenerativeSessionButton({
  onImported,
}: ImportGenerativeSessionButtonProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "models", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [phase, setPhase] = useState<Phase>("closed");
  const [result, setResult] = useState<IGenerativeSessionImportResult | null>(
    null,
  );
  const [importError, setImportError] = useState<ImportError | null>(null);
  const [downloadStarted, setDownloadStarted] = useState(false);

  const importing = phase === "importing";
  const translate = t as unknown as Translate;

  const routeOf = (imported: IGenerativeSessionImportResult) =>
    sessionRouteFor(imported.workflow_name, imported.session_id);

  const close = () => {
    if (importing) return;
    setPhase("closed");
    if (phase === "result" && result) navigate(routeOf(result));
  };

  const handleFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setPhase("importing");
    try {
      const imported = await importGenerativeSession(file);
      await onImported?.();
      if (
        imported.warnings.length > 0 ||
        imported.needs_download.length > 0 ||
        imported.document_count > 0
      ) {
        setResult(imported);
        setDownloadStarted(false);
        setPhase("result");
      } else {
        setPhase("closed");
        navigate(routeOf(imported));
        enqueueSnackbar(
          t("generative:label.sessionImported", {
            session: imported.session_name,
          }),
          { variant: "success" },
        );
      }
    } catch (error) {
      setImportError(
        describeSessionImportError(error, translate, {
          messageKeys: { wrong_kind: "generative:importError.wrongKind" },
        }),
      );
      setPhase("error");
    }
  };

  const goToPlugins = () => {
    const link = importError?.pluginsLink;
    setPhase("closed");
    if (link) navigate(link);
  };

  const downloadMissing = () => {
    if (!result) return;
    setDownloadStarted(true);
    result.needs_download.forEach((component) =>
      startComponentDownload({ component, enqueueSnackbar, t: translate }),
    );
  };

  const renderBody = () => {
    if (importing) {
      return (
        <Box sx={{ display: "flex", alignItems: "center", gap: 3, py: 1 }}>
          <CircularProgress size={24} />
          <Box>
            <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
              <LoadingText>{t("models:label.importingSession")}</LoadingText>
            </Typography>
            <Typography
              variant="subtitle2"
              sx={{ mt: 0.25, color: "text.secondary" }}
            >
              {t("generative:label.importingSessionHelp")}
            </Typography>
          </Box>
        </Box>
      );
    }

    if (phase === "error") {
      return (
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineRoundedIcon}
          title={<CalloutText>{importError?.message}</CalloutText>}
        />
      );
    }

    if (phase === "result" && result) {
      const addedDocuments =
        result.document_count - result.reused_document_count;
      return (
        <>
          <Callout
            tone={theme.palette.success.main}
            Icon={CheckCircleOutlineRoundedIcon}
            title={
              <CalloutText>
                {t("generative:label.sessionImported", {
                  session: result.session_name,
                })}
              </CalloutText>
            }
          />
          {result.document_count > 0 && (
            <Callout
              tone={theme.palette.info.main}
              Icon={InfoOutlinedIcon}
              title={
                <CalloutText>
                  {[
                    addedDocuments > 0 &&
                      t("generative:label.importedDocuments", {
                        count: addedDocuments,
                      }),
                    result.reused_document_count > 0 &&
                      t("generative:label.importedReusedDocuments", {
                        count: result.reused_document_count,
                      }),
                    t("generative:label.importedIndexOnOpen"),
                  ]
                    .filter(Boolean)
                    .join(" ")}
                </CalloutText>
              }
            />
          )}
          {result.warnings.map((warning) => (
            <Callout
              key={warning}
              tone={theme.palette.warning.main}
              Icon={WarningAmberRoundedIcon}
              title={<CalloutText>{warning}</CalloutText>}
            />
          ))}
          {result.needs_download.length > 0 && (
            <Callout
              tone={theme.palette.warning.main}
              Icon={WarningAmberRoundedIcon}
              title={
                <CalloutText>
                  {t("generative:label.importedNeedsDownload", {
                    names: result.needs_download
                      .map((component) => component.display_name)
                      .join(", "),
                  })}
                </CalloutText>
              }
            >
              <Box
                component="button"
                type="button"
                onClick={downloadMissing}
                disabled={downloadStarted}
                sx={[dashButtonSx(theme, "secondary"), { mt: 2 }]}
              >
                {downloadStarted ? (
                  <LoadingText>
                    {t("common:componentDownload.downloading")}
                  </LoadingText>
                ) : (
                  t("common:componentDownload.download")
                )}
              </Box>
            </Callout>
          )}
        </>
      );
    }

    return (
      <Callout
        tone={theme.palette.warning.main}
        Icon={WarningAmberRoundedIcon}
        title={
          <CalloutText>
            {t("generative:label.importSessionWarning")}
          </CalloutText>
        }
      />
    );
  };

  const isResult = phase === "result" && result != null;
  const isError = phase === "error";

  const primaryLabel = isResult
    ? t("models:button.gotIt")
    : isError
      ? importError?.pluginsLink
        ? t("models:button.goToPlugins")
        : t("common:close")
      : t("models:button.chooseFile");

  const onPrimary = isResult
    ? close
    : isError
      ? importError?.pluginsLink
        ? goToPlugins
        : close
      : () => inputRef.current?.click();

  return (
    <>
      <Tooltip title={t("models:button.importSession")}>
        <span>
          <IconButton
            size="small"
            disabled={importing}
            onClick={() => setPhase("warning")}
            aria-label={t("models:button.importSession")}
            sx={{ color: "text.secondary" }}
          >
            {importing ? (
              <CircularProgress size={16} />
            ) : (
              <FileDownload sx={{ fontSize: 18 }} />
            )}
          </IconButton>
        </span>
      </Tooltip>
      <input
        ref={inputRef}
        type="file"
        accept=".dashai"
        hidden
        onChange={handleFile}
        data-testid="generative-import-input"
      />
      <ModelFormDialog
        open={phase !== "closed"}
        onClose={close}
        busy={importing}
        maxWidth="sm"
        minHeight={0}
        title={
          isResult
            ? t("models:label.sessionImportedTitle")
            : t("models:button.importSession")
        }
        subtitle={isResult ? result.session_name : undefined}
        icon={<FileDownloadRoundedIcon />}
        tone={theme.palette.primary.main}
        hideCancel={isResult || (isError && !importError?.pluginsLink)}
        cancelLabel={isError ? t("common:close") : undefined}
        primaryLabel={primaryLabel}
        onPrimary={onPrimary}
        primaryDisabled={importing}
      >
        {renderBody()}
      </ModelFormDialog>
    </>
  );
}
