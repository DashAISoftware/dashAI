import type { ReactNode } from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import DeleteOutlineRoundedIcon from "@mui/icons-material/DeleteOutlineRounded";
import UpgradeRoundedIcon from "@mui/icons-material/UpgradeRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import { useTranslation } from "react-i18next";
import ModelFormDialog from "../../../components/models/session/ModelFormDialog";
import { InfoHeading } from "../../../components/models/session/InfoSheet";
import Callout from "../../../components/shared/Callout";
import LoadingText from "../../../components/shared/LoadingText";
import type { IComponent } from "../../../types/component";
import type { PluginActionState } from "../hooks/usePluginActions";
import { pluginDisplayName, type PluginAction } from "../pluginUtils";

const ICONS: Record<PluginAction, ReactNode> = {
  install: <DownloadRoundedIcon />,
  uninstall: <DeleteOutlineRoundedIcon />,
  update: <UpgradeRoundedIcon />,
};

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

function ComponentList({
  title,
  components,
}: {
  title: string;
  components: IComponent[];
}) {
  const theme = useTheme();
  if (components.length === 0) return null;
  return (
    <Box component="section">
      <InfoHeading>{title}</InfoHeading>
      <Box
        component="ul"
        sx={{
          listStyle: "none",
          m: 0,
          p: 0,
          border: `1px solid ${theme.palette.ui.borderMed}`,
          borderRadius: `${theme.layout.radius.surface}px`,
          overflow: "hidden",
        }}
      >
        {components.map((component, index) => (
          <Box
            component="li"
            key={component.name}
            sx={{
              display: "flex",
              alignItems: "baseline",
              gap: 3,
              px: 4,
              py: 2.25,
              borderTop:
                index === 0 ? "none" : `1px solid ${theme.palette.divider}`,
            }}
          >
            <Typography
              variant="subtitle1"
              sx={{ flex: 1, minWidth: 0, fontWeight: 600 }}
              noWrap
              title={component.display_name || component.name}
            >
              {component.display_name || component.name}
            </Typography>
            <Typography
              component="p"
              variant="code"
              sx={{
                flexShrink: 0,
                color: "text.secondary",
              }}
            >
              {component.type}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  );
}

interface PluginActionDialogProps {
  state: PluginActionState | null;
  onConfirm: () => void;
  onClose: () => void;
}

export default function PluginActionDialog({
  state,
  onConfirm,
  onClose,
}: PluginActionDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins", "common"]);

  if (!state) return null;

  const { plugin, action, phase } = state;
  const name = pluginDisplayName(plugin);
  const uninstall = action === "uninstall";
  const tone = uninstall
    ? theme.palette.error.main
    : theme.palette.primary.main;

  const version =
    action === "install"
      ? plugin.lastest_version
      : action === "update"
        ? plugin.lastest_version
        : plugin.installed_version;

  const titles: Record<PluginAction, string> = {
    install: t("plugins:dialog.installTitle", { name }),
    uninstall: t("plugins:dialog.uninstallTitle", { name }),
    update: t("plugins:dialog.updateTitle", { name }),
  };

  const confirmLabels: Record<PluginAction, string> = {
    install: t("plugins:button.install"),
    uninstall: t("plugins:button.uninstall"),
    update: t("plugins:button.update"),
  };

  const workingLabels: Record<PluginAction, string> = {
    install: t("plugins:dialog.installing", { name }),
    uninstall: t("plugins:dialog.uninstalling", { name }),
    update: t("plugins:dialog.updating", { name }),
  };

  const doneLabels: Record<PluginAction, string> = {
    install: t("plugins:message.installed", { name }),
    uninstall: t("plugins:message.uninstalled", { name }),
    update: t("plugins:message.updated", {
      name,
      version: plugin.installed_version,
    }),
  };

  const failureLabels: Record<PluginAction, string> = {
    install: t("plugins:error.install", { name }),
    uninstall: t("plugins:error.uninstall", { name }),
    update: t("plugins:error.update", { name }),
  };

  const renderConfirm = () => {
    if (action === "uninstall") {
      return (
        <Callout
          tone={theme.palette.warning.main}
          Icon={WarningAmberRoundedIcon}
          title={
            <CalloutText>{t("plugins:dialog.uninstallNotice")}</CalloutText>
          }
        >
          <Typography
            variant="subtitle2"
            sx={{ mt: 0.5, color: "text.secondary" }}
          >
            {t("plugins:dialog.uninstallHelp")}
          </Typography>
        </Callout>
      );
    }
    return (
      <Callout
        tone={theme.palette.info.main}
        Icon={InfoOutlinedIcon}
        title={
          <CalloutText>
            {action === "install"
              ? t("plugins:dialog.installNotice")
              : t("plugins:dialog.updateNotice", {
                  from: plugin.installed_version,
                  to: plugin.lastest_version,
                })}
          </CalloutText>
        }
      >
        <Typography
          variant="subtitle2"
          sx={{ mt: 0.5, color: "text.secondary" }}
        >
          {t("plugins:dialog.noRestart")}
        </Typography>
      </Callout>
    );
  };

  const renderBody = () => {
    if (phase === "working") {
      return (
        <Box
          role="status"
          sx={{ display: "flex", alignItems: "center", gap: 3, py: 1 }}
        >
          <CircularProgress size={24} />
          <Box>
            <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
              <LoadingText>{workingLabels[action]}</LoadingText>
            </Typography>
            <Typography
              variant="subtitle2"
              sx={{ mt: 0.25, color: "text.secondary" }}
            >
              {t("plugins:dialog.workingHelp")}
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
          title={<CalloutText>{failureLabels[action]}</CalloutText>}
        >
          <Typography
            variant="subtitle2"
            sx={{
              mt: 0.5,
              color: "text.secondary",
              overflowWrap: "anywhere",
            }}
          >
            {state.error}
          </Typography>
        </Callout>
      );
    }
    if (phase === "done") {
      return (
        <>
          <Callout
            tone={theme.palette.success.main}
            Icon={CheckCircleOutlineRoundedIcon}
            title={<CalloutText>{doneLabels[action]}</CalloutText>}
          />
          <ComponentList
            title={t("plugins:dialog.addedComponents")}
            components={state.added ?? []}
          />
          <ComponentList
            title={t("plugins:dialog.removedComponents")}
            components={state.removed ?? []}
          />
        </>
      );
    }
    return renderConfirm();
  };

  const primaryLabel =
    phase === "confirm"
      ? confirmLabels[action]
      : phase === "error"
        ? t("plugins:button.tryAgain")
        : phase === "working"
          ? t("common:close")
          : t("plugins:button.done");

  const onPrimary =
    phase === "confirm" || phase === "error" ? onConfirm : onClose;

  return (
    <ModelFormDialog
      open
      onClose={onClose}
      maxWidth="sm"
      minHeight={0}
      title={titles[action]}
      subtitle={version ? `v${version}` : undefined}
      context={plugin.author}
      icon={ICONS[action]}
      tone={tone}
      hideCancel={phase === "working" || phase === "done"}
      cancelLabel={phase === "error" ? t("common:close") : undefined}
      primaryLabel={primaryLabel}
      onPrimary={onPrimary}
    >
      {renderBody()}
    </ModelFormDialog>
  );
}
