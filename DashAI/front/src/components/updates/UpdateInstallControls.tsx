import type { ReactNode } from "react";
import { Box, LinearProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import { useTranslation } from "react-i18next";
import type { InstallChannel, UpdateDownloadStatus } from "../../api/system";
import { dashButtonSx, type DashButtonTone } from "../../styles/dashButton";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import LoadingText from "../shared/LoadingText";

export type UpdatePhase =
  "idle" | "downloading" | "confirm" | "installing" | "installed" | "error";

export interface Updater {
  status: UpdateDownloadStatus | null;
  phase: UpdatePhase;
  progress: number | null;
  error: { kind: "download" | "install"; detail?: string } | null;
  installedChannel: InstallChannel | null;
  startDownload: () => void;
  install: (stopRunningJobs: boolean) => void;
  cancelConfirm: () => void;
}

const formatSize = (bytes?: number | null) => {
  if (bytes == null) return "";
  const mb = bytes / 1024 / 1024;
  if (mb >= 1024) return `${(mb / 1024).toFixed(1)} GB`;
  return `${Math.round(mb)} MB`;
};

interface DashLinkProps {
  href: string;
  tone?: DashButtonTone;
  children: ReactNode;
}

export function DashLink({
  href,
  tone = "secondary",
  children,
}: DashLinkProps) {
  const theme = useTheme();
  return (
    <Box
      component="a"
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      sx={dashButtonSx(theme, tone)}
    >
      {children}
    </Box>
  );
}

interface UpdateInstallStatusProps {
  updater: Updater;
  manualUrl?: string;
}

export function UpdateInstallStatus({
  updater,
  manualUrl,
}: UpdateInstallStatusProps) {
  const theme = useTheme();
  const { t } = useTranslation(["updates"]);
  const { phase, progress, error, installedChannel } = updater;

  if (phase === "downloading") {
    const percent = progress == null ? null : Math.round(progress);
    return (
      <Box>
        <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
          <LinearProgress
            variant={percent == null ? "indeterminate" : "determinate"}
            value={percent ?? 0}
            aria-label={t("updates:downloadingShort")}
            sx={{ flex: 1, height: 6, borderRadius: 3 }}
          />
          {percent != null && (
            <Typography
              component="span"
              sx={{
                fontSize: 12,
                fontFamily: "fontFamilyMono",
                color: "text.secondary",
              }}
            >
              {percent}%
            </Typography>
          )}
        </Box>
        <Typography
          component="div"
          sx={{ mt: 1, fontSize: 12.5, fontWeight: 500, color: "text.primary" }}
        >
          <LoadingText live>{t("updates:downloadingShort")}</LoadingText>
        </Typography>
      </Box>
    );
  }

  if (phase === "confirm") {
    return (
      <Callout
        tone={theme.palette.warning.main}
        Icon={WarningAmberRoundedIcon}
        title={t("updates:jobsRunningWarning")}
      >
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 2, mt: 2 }}>
          <DashButton tone="danger" onClick={() => updater.install(true)}>
            {t("updates:installAnyway")}
          </DashButton>
          <DashButton tone="secondary" onClick={updater.cancelConfirm}>
            {t("updates:cancel")}
          </DashButton>
        </Box>
      </Callout>
    );
  }

  if (phase === "installed") {
    return (
      <Callout
        tone={theme.palette.success.main}
        Icon={CheckCircleOutlineRoundedIcon}
        title={
          installedChannel === "macos"
            ? t("updates:installed.macos")
            : installedChannel === "appimage"
              ? t("updates:installed.appimage")
              : t("updates:installed.windows")
        }
      />
    );
  }

  if (phase === "error") {
    return (
      <Callout
        tone={theme.palette.error.main}
        Icon={ErrorOutlineRoundedIcon}
        title={
          error?.kind === "install"
            ? t("updates:installFailed", { error: error.detail ?? "" })
            : t("updates:downloadFailed")
        }
      >
        {manualUrl && (
          <Box sx={{ mt: 2 }}>
            <DashLink href={manualUrl}>{t("updates:manualDownload")}</DashLink>
          </Box>
        )}
      </Callout>
    );
  }

  return null;
}

interface UpdateInstallButtonProps {
  updater: Updater;
  channel: InstallChannel;
}

export function UpdateInstallButton({
  updater,
  channel,
}: UpdateInstallButtonProps) {
  const { t } = useTranslation(["updates"]);
  const { status, phase } = updater;

  if (phase === "confirm" || phase === "installed") return null;

  if (phase === "downloading" || phase === "installing") {
    return (
      <DashButton tone="primary" disabled aria-busy>
        <LoadingText>
          {phase === "downloading"
            ? t("updates:downloadingShort")
            : t("updates:installing")}
        </LoadingText>
      </DashButton>
    );
  }

  if (status?.downloaded) {
    return (
      <DashButton tone="primary" onClick={() => updater.install(false)}>
        {channel === "macos"
          ? t("updates:openInstaller")
          : t("updates:installRestart")}
      </DashButton>
    );
  }

  return (
    <DashButton tone="primary" onClick={updater.startDownload}>
      {t("updates:downloadUpdate", { size: formatSize(status?.size) })}
    </DashButton>
  );
}
