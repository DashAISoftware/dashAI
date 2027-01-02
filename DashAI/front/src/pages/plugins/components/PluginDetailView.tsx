import { Box, CircularProgress, Tooltip, Typography } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import VerifiedIcon from "@mui/icons-material/Verified";
import ExtensionRoundedIcon from "@mui/icons-material/ExtensionRounded";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import UpgradeRoundedIcon from "@mui/icons-material/UpgradeRounded";
import DeleteOutlineRoundedIcon from "@mui/icons-material/DeleteOutlineRounded";
import { useTranslation } from "react-i18next";
import BackCrumb from "../../../components/shared/BackCrumb";
import TagChipList from "../../../components/shared/TagChip";
import LoadingText from "../../../components/shared/LoadingText";
import MarkdownText from "../../../components/shared/MarkdownText";
import FactLine from "../../../components/models/session/FactLine";
import { dashButtonSx } from "../../../styles/dashButton";
import { iconTileSx as iconTileSxJs } from "../../../styles/surfaces";
import type { IPlugin } from "../../../types/plugin";
import {
  isPluginInstalled,
  pluginDisplayName,
  pluginHasUpdate,
  pluginLicense,
  pluginTagNames,
  type PluginAction,
} from "../pluginUtils";

const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  tone: string,
  size?: number,
) => SxProps<Theme>;

interface PluginDetailViewProps {
  plugin: IPlugin;
  onBack: () => void;
  pending?: PluginAction;
  onAction: (plugin: IPlugin, action: PluginAction) => void;
}

export default function PluginDetailView({
  plugin,
  onBack,
  pending,
  onAction,
}: PluginDetailViewProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins", "common"]);
  const name = pluginDisplayName(plugin);
  const installed = isPluginInstalled(plugin);
  const hasUpdate = pluginHasUpdate(plugin);
  const tags = pluginTagNames(plugin);
  const markdown = (plugin.description_content_type ?? "")
    .toLowerCase()
    .startsWith("text/markdown");

  const license = pluginLicense(plugin);
  const facts = [
    plugin.author,
    license &&
      (license.name
        ? t("plugins:label.licenseAt", { license: license.name })
        : t("plugins:label.licenseUnknown")),
    installed
      ? t("plugins:label.installedAt", { version: plugin.installed_version })
      : t("plugins:label.notInstalled"),
    plugin.lastest_version
      ? t("plugins:label.latestAt", { version: plugin.lastest_version })
      : t("plugins:label.latestUnknown"),
  ].filter(Boolean);

  const renderActions = () => {
    if (pending) {
      const labels: Record<PluginAction, string> = {
        install: t("plugins:label.installing"),
        uninstall: t("plugins:label.uninstalling"),
        update: t("plugins:label.updating"),
      };
      return (
        <Box
          component="button"
          type="button"
          onClick={() => onAction(plugin, pending)}
          sx={[dashButtonSx(theme, "secondary"), { color: "text.secondary" }]}
        >
          <CircularProgress size={14} color="inherit" />
          <LoadingText>{labels[pending]}</LoadingText>
        </Box>
      );
    }
    if (!installed) {
      return (
        <Box
          component="button"
          type="button"
          onClick={() => onAction(plugin, "install")}
          sx={dashButtonSx(theme, "primary")}
        >
          <DownloadRoundedIcon />
          {t("plugins:button.install")}
        </Box>
      );
    }
    return (
      <>
        <Box
          component="button"
          type="button"
          onClick={() => onAction(plugin, "uninstall")}
          sx={[dashButtonSx(theme, "secondary"), { color: "error.main" }]}
        >
          <DeleteOutlineRoundedIcon />
          {t("plugins:button.uninstall")}
        </Box>
        {hasUpdate && (
          <Box
            component="button"
            type="button"
            onClick={() => onAction(plugin, "update")}
            sx={dashButtonSx(theme, "primary")}
          >
            <UpgradeRoundedIcon />
            {t("plugins:button.updateTo", {
              version: plugin.lastest_version,
            })}
          </Box>
        )}
      </>
    );
  };

  return (
    <Box sx={{ px: 5, pt: 3, pb: 8 }}>
      <BackCrumb
        onBack={onBack}
        items={[
          { label: t("common:plugins"), onClick: onBack },
          { label: name },
        ]}
      />
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: 3,
        }}
      >
        <Box
          sx={
            [
              iconTileSx(theme, theme.palette.accent.purple, 44),
              { "& svg": { fontSize: "23px !important" } },
            ] as SxProps<Theme>
          }
        >
          <ExtensionRoundedIcon />
        </Box>
        <Box sx={{ flex: "1 1 320px", minWidth: 0 }}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
            <Typography
              variant="h2"
              component="h1"
              sx={{ overflowWrap: "anywhere" }}
            >
              {name}
            </Typography>
            {plugin.verified && (
              <Tooltip title={t("plugins:label.verified")} placement="top">
                <VerifiedIcon
                  aria-label={t("plugins:label.verifiedShort")}
                  sx={{ fontSize: 20, flexShrink: 0, color: "primary.main" }}
                />
              </Tooltip>
            )}
          </Box>
          {plugin.summary && (
            <Typography
              variant="subtitle1"
              sx={{ mt: 1, color: "text.secondary", maxWidth: 760 }}
            >
              {plugin.summary}
            </Typography>
          )}
          <Box sx={{ mt: 1.5 }}>
            <FactLine items={facts} />
          </Box>
          {tags.length > 0 && <TagChipList tags={tags} sx={{ mt: 2.5 }} />}
        </Box>
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 2,
            flexShrink: 0,
            ml: "auto",
          }}
        >
          {renderActions()}
        </Box>
      </Box>

      <Box component="section" sx={{ mt: 6 }}>
        {plugin.description ? (
          markdown ? (
            <MarkdownText text={plugin.description} />
          ) : (
            <Typography
              variant="subtitle2"
              component="pre"
              sx={{
                m: 0,
                whiteSpace: "pre-wrap",
                fontFamily: "fontFamilyMono",
                lineHeight: 1.6,
              }}
            >
              {plugin.description}
            </Typography>
          )
        ) : (
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {t("plugins:label.noReadme")}
          </Typography>
        )}
      </Box>
    </Box>
  );
}
