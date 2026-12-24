import { useId, type ComponentType, type ReactNode } from "react";
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import SystemUpdateAltOutlinedIcon from "@mui/icons-material/SystemUpdateAltOutlined";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import ReactMarkdown, { type Components } from "react-markdown";
import { useTranslation } from "react-i18next";
import type { InstallChannel, UpdateInfo } from "../../api/system";
import useUpdateInstallView from "./useUpdateInstall";
import {
  DashLink,
  UpdateInstallButton,
  UpdateInstallStatus,
  type Updater,
} from "./UpdateInstallControls";
import DialogHeaderView from "../shared/DialogHeader";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import LoadingText from "../shared/LoadingText";
import { SpecCell } from "../shared/SpecSheet";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";
import SubtitleMark from "../shared/logo/SubtitleMark";
import StatusMark from "../shared/logo/StatusMark";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  subtitle?: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;

const useUpdateInstall = useUpdateInstallView as unknown as (
  active: boolean,
) => Updater;

const UPDATE_COMMANDS: Partial<Record<InstallChannel, string>> = {
  pip: "pip install -U dashai",
  source: "git pull\nuv sync",
};

const INSTALLER_CHANNELS: InstallChannel[] = ["windows", "macos", "appimage"];

const RELEASE_NOTES_COMPONENTS: Components = {
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
};

interface UpdatesDialogProps {
  open: boolean;
  onClose: () => void;
  info: UpdateInfo | null;
  checking?: boolean;
  onCheck?: () => void;
}

export default function UpdatesDialog({
  open,
  onClose,
  info,
  checking = false,
  onCheck,
}: UpdatesDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["updates"]);
  const titleId = useId();
  const updateAvailable = Boolean(info?.update_available);
  const channel: InstallChannel = info?.channel ?? "unknown";
  const command = UPDATE_COMMANDS[channel];
  const installerChannel = INSTALLER_CHANNELS.includes(channel);
  const downloadUrl =
    (installerChannel && (info?.download_url || info?.release_url)) || null;
  const updater = useUpdateInstall(open && updateAvailable && installerChannel);
  const inAppUpdate = installerChannel && Boolean(updater.status?.available);
  const checkFailed = !info || info.check_failed;

  const hints: Record<InstallChannel, string> = {
    windows: t("updates:hint.windows"),
    macos: t("updates:hint.macos"),
    appimage: t("updates:hint.appimage"),
    pip: t("updates:hint.pip"),
    source: t("updates:hint.source"),
    docker: t("updates:hint.docker"),
    unknown: t("updates:hint.unknown"),
  };

  const status = (() => {
    if (!info?.enabled && !checkFailed)
      return { tone: theme.palette.text.disabled, text: t("updates:disabled") };
    if (updateAvailable)
      return {
        tone: theme.palette.primary.main,
        text: t("updates:updateAvailable", { version: info?.latest_version }),
      };
    return { tone: theme.palette.success.main, text: t("updates:upToDate") };
  })();

  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx(theme) } }}
    >
      <DialogHeader
        id={titleId}
        title={t("updates:title")}
        subtitle={t("updates:subtitle")}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
            <SystemUpdateAltOutlinedIcon sx={{ fontSize: 19 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent sx={{ px: 6, pb: 6 }}>
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3.5 }}>
          {(info || !checking) && (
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
                  gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
                }}
              >
                <SpecCell
                  label={t("updates:installedVersion")}
                  value={info?.current_version ?? t("updates:unknownVersion")}
                  mono
                />
                {updateAvailable && info?.latest_version && (
                  <SpecCell
                    label={t("updates:latestVersion")}
                    value={info.latest_version}
                    mono
                    color={theme.palette.primary.main}
                  />
                )}
              </Box>
            </Box>
          )}

          {checking ? (
            <Box
              role="status"
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 2,
                fontSize: "subtitle1.fontSize",
                fontWeight: 500,
                color: "text.primary",
              }}
            >
              <StatusMark color={theme.palette.primary.main} state="active" />
              <LoadingText>{t("updates:checking")}</LoadingText>
            </Box>
          ) : checkFailed ? (
            <Callout
              tone={theme.palette.error.main}
              Icon={ErrorOutlineRoundedIcon}
              title={t("updates:checkFailed")}
            >
              {onCheck && (
                <Box sx={{ mt: 2 }}>
                  <DashButton tone="secondary" onClick={onCheck}>
                    {t("updates:checkAgain")}
                  </DashButton>
                </Box>
              )}
            </Callout>
          ) : (
            <Box
              role="status"
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 2,
                fontSize: "subtitle1.fontSize",
                fontWeight: updateAvailable ? 600 : 500,
                color: updateAvailable ? "primary.main" : "text.secondary",
              }}
            >
              <StatusMark color={status.tone} />
              {status.text}
            </Box>
          )}

          {updateAvailable && info?.release_notes && (
            <Box>
              <Typography variant="sectionLabel" component="h3">
                <SubtitleMark inline />
                {t("updates:releaseNotes")}
              </Typography>
              <Box
                sx={{
                  mt: 1.5,
                  maxHeight: 240,
                  overflowY: "auto",
                  px: 4,
                  py: 1,
                  border: `1px solid ${theme.palette.ui.borderMed}`,
                  borderRadius: `${theme.layout.radius.surface}px`,
                  bgcolor: "background.box",
                  fontSize: "subtitle2.fontSize",
                  lineHeight: 1.55,
                  "& a": { color: theme.palette.primary.main },
                  "& ul": { pl: 5, my: 1.5 },
                  "& p": { my: 1.5 },
                  "& h1, & h2, & h3, & h4": {
                    fontSize: "subtitle2.fontSize",
                    fontWeight: 700,
                    mt: 2,
                    mb: 1,
                  },
                }}
              >
                <ReactMarkdown components={RELEASE_NOTES_COMPONENTS}>
                  {info.release_notes}
                </ReactMarkdown>
              </Box>
            </Box>
          )}

          {updateAvailable && (
            <Box>
              <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
                {hints[channel]}
              </Typography>
              {command && (
                <Box
                  component="pre"
                  sx={{
                    mt: 1.5,
                    mb: 0,
                    px: 3.5,
                    py: 2.5,
                    fontFamily: "fontFamilyMono",
                    fontSize: "subtitle2.fontSize",
                    whiteSpace: "pre-wrap",
                    bgcolor: "background.box",
                    border: `1px solid ${theme.palette.ui.borderMed}`,
                    borderRadius: `${theme.layout.radius.control}px`,
                  }}
                >
                  {command}
                </Box>
              )}
            </Box>
          )}

          {updateAvailable && inAppUpdate && (
            <UpdateInstallStatus
              updater={updater}
              manualUrl={downloadUrl ?? undefined}
            />
          )}
        </Box>
      </DialogContent>
      {updateAvailable && info && (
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
          {info.release_url && (
            <DashLink href={info.release_url} tone="text">
              {t("updates:viewOnGitHub")}
            </DashLink>
          )}
          {inAppUpdate && (
            <UpdateInstallButton updater={updater} channel={channel} />
          )}
          {!inAppUpdate && downloadUrl && (
            <DashLink href={downloadUrl} tone="primary">
              {t("updates:download")}
            </DashLink>
          )}
        </DialogActions>
      )}
    </Dialog>
  );
}
