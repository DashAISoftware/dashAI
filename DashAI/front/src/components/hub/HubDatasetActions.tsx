import { Box, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import CloudDownloadOutlinedIcon from "@mui/icons-material/CloudDownloadOutlined";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import { useTranslation } from "react-i18next";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import LoadingText from "../shared/LoadingText";
import ExpandableDetail from "../shared/ExpandableDetail";
import type { Datafile } from "../../api/hub";

interface HubDatasetButtonsProps {
  download: Datafile | null;
  starting: boolean;
  cancelling: boolean;
  onStartDownload: () => void;
  onCancelDownload: () => void;
  onStartImport: () => void;
}

export function HubDownloadCallout({
  download,
}: {
  download: Datafile | null;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["hub"]);
  const status = download?.status ?? null;
  if (status !== "error" && status !== "cancelled") return null;
  const cancelled = status === "cancelled";
  return (
    <Callout
      tone={cancelled ? theme.palette.cancelled.text : theme.palette.error.main}
      Icon={cancelled ? DoNotDisturbOnOutlinedIcon : ErrorOutlineRoundedIcon}
      title={cancelled ? t("hub:downloadCancelled") : t("hub:downloadFailed")}
    >
      {!cancelled && (
        <Box sx={{ mt: 1, display: "flex", flexDirection: "column", gap: 1 }}>
          <Typography
            variant="body2"
            sx={{ lineHeight: 1.5, color: "text.secondary" }}
          >
            {t("hub:downloadError")}
          </Typography>
          <ExpandableDetail text={download?.error_message} />
        </Box>
      )}
    </Callout>
  );
}

export function HubDatasetButtons({
  download,
  starting,
  cancelling,
  onStartDownload,
  onCancelDownload,
  onStartImport,
}: HubDatasetButtonsProps) {
  const { t } = useTranslation(["hub"]);
  const status = download?.status ?? null;

  if (starting) {
    return (
      <DashButton tone="primary" disabled>
        <CircularProgress size={14} color="inherit" />
        <LoadingText>{t("hub:startingDownload")}</LoadingText>
      </DashButton>
    );
  }
  if (!download) {
    return (
      <DashButton
        tone="primary"
        startIcon={<CloudDownloadOutlinedIcon />}
        onClick={onStartDownload}
      >
        {t("hub:downloadToDashAI")}
      </DashButton>
    );
  }
  if (status === "downloading") {
    return (
      <>
        <DashButton tone="primary" disabled>
          <CircularProgress size={14} color="inherit" />
          <LoadingText>{t("hub:downloading")}</LoadingText>
        </DashButton>
        {download.job_id && (
          <DashButton
            tone="secondary"
            startIcon={<CloseRoundedIcon />}
            onClick={onCancelDownload}
            disabled={cancelling}
          >
            {t("hub:cancelDownload")}
          </DashButton>
        )}
      </>
    );
  }
  if (status === "error" || status === "cancelled") {
    return (
      <DashButton startIcon={<ReplayRoundedIcon />} onClick={onStartDownload}>
        {t("hub:retry")}
      </DashButton>
    );
  }
  return (
    <DashButton
      tone="primary"
      startIcon={<AddRoundedIcon />}
      onClick={onStartImport}
    >
      {t("hub:addToDashAI")}
    </DashButton>
  );
}
