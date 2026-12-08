import type { AnchorHTMLAttributes } from "react";
import { Box, CircularProgress, Tooltip, Typography } from "@mui/material";
import {
  alpha,
  useTheme,
  type SxProps,
  type Theme,
} from "@mui/material/styles";
import VerifiedIcon from "@mui/icons-material/Verified";
import ExtensionRoundedIcon from "@mui/icons-material/ExtensionRounded";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import UpgradeRoundedIcon from "@mui/icons-material/UpgradeRounded";
import DeleteOutlineRoundedIcon from "@mui/icons-material/DeleteOutlineRounded";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useTranslation } from "react-i18next";
import BackCrumb from "../../../components/shared/BackCrumb";
import TagChipList from "../../../components/shared/TagChip";
import LoadingText from "../../../components/shared/LoadingText";
import FactLine from "../../../components/models/session/FactLine";
import { InfoHeading } from "../../../components/models/session/InfoSheet";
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

const MONO = '"Geist Mono", monospace';

const markdownComponents = {
  a: ({
    children,
    href,
    node: _node,
    ...props
  }: AnchorHTMLAttributes<HTMLAnchorElement> & { node?: unknown }) =>
    href && /^https?:\/\//i.test(href) ? (
      <a {...props} href={href} target="_blank" rel="noopener noreferrer">
        {children}
      </a>
    ) : (
      <a {...props} href={href}>
        {children}
      </a>
    ),
};

function readmeSx(theme: Theme): SxProps<Theme> {
  const border = `1px solid ${theme.palette.ui.borderMed}`;
  return {
    fontSize: 14,
    lineHeight: 1.65,
    color: "text.primary",
    overflowWrap: "break-word",
    "& > :first-of-type": { mt: 0 },
    "& h1": { fontSize: 22, fontWeight: 700, mt: 5, mb: 2 },
    "& h2": { fontSize: 18, fontWeight: 700, mt: 5, mb: 2 },
    "& h3, & h4, & h5, & h6": { fontSize: 15, fontWeight: 600, mt: 4, mb: 1.5 },
    "& p": { my: 2 },
    "& ul, & ol": { pl: 5, my: 2 },
    "& li": { my: 0.5 },
    "& a": { color: "primary.main" },
    "& img": { maxWidth: "100%", verticalAlign: "middle" },
    "& code": {
      fontFamily: MONO,
      fontSize: 12.5,
      px: 0.75,
      py: 0.25,
      borderRadius: "4px",
      bgcolor: "background.box",
    },
    "& pre": {
      fontFamily: MONO,
      fontSize: 12.5,
      p: 3,
      my: 3,
      overflowX: "auto",
      border,
      borderRadius: `${theme.layout.radius.surface}px`,
      bgcolor: "background.box",
      "& code": { p: 0, bgcolor: "transparent" },
    },
    "& blockquote": {
      m: 0,
      my: 3,
      pl: 3,
      color: "text.secondary",
      borderLeft: `3px solid ${alpha(theme.palette.primary.main, 0.5)}`,
    },
    "& hr": { border: "none", borderTop: border, my: 4 },
    "& table": {
      width: "100%",
      my: 3,
      borderCollapse: "separate",
      borderSpacing: 0,
      border,
      borderRadius: `${theme.layout.radius.surface}px`,
      overflow: "hidden",
      fontSize: 13,
    },
    "& th": {
      ...theme.typography.sectionLabel,
      textAlign: "left",
      color: "text.secondary",
      bgcolor: "background.box",
      px: 3,
      py: 2,
      borderBottom: border,
    },
    "& td": {
      px: 3,
      py: 2,
      verticalAlign: "top",
      borderTop: `1px solid ${theme.palette.divider}`,
    },
    "& tr:nth-of-type(1) td": { borderTop: "none" },
  };
}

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
              iconTileSx(theme, theme.palette.primary.main, 44),
              { "& svg": { fontSize: "23px !important" } },
            ] as SxProps<Theme>
          }
        >
          <ExtensionRoundedIcon />
        </Box>
        <Box sx={{ flex: "1 1 320px", minWidth: 0 }}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
            <Typography
              component="h1"
              sx={{
                fontSize: 24,
                fontWeight: 700,
                letterSpacing: "-0.01em",
                lineHeight: 1.25,
                overflowWrap: "anywhere",
              }}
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
              sx={{
                mt: 1,
                fontSize: 14,
                color: "text.secondary",
                maxWidth: 760,
              }}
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
        <InfoHeading>{t("plugins:label.readme")}</InfoHeading>
        {plugin.description ? (
          markdown ? (
            <Box sx={readmeSx(theme)}>
              <Markdown
                remarkPlugins={[remarkGfm]}
                components={markdownComponents}
              >
                {plugin.description}
              </Markdown>
            </Box>
          ) : (
            <Typography
              component="pre"
              sx={{
                m: 0,
                whiteSpace: "pre-wrap",
                fontFamily: MONO,
                fontSize: 12.5,
                lineHeight: 1.6,
              }}
            >
              {plugin.description}
            </Typography>
          )
        ) : (
          <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
            {t("plugins:label.noReadme")}
          </Typography>
        )}
      </Box>
    </Box>
  );
}
