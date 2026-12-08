import { Box, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import VerifiedIcon from "@mui/icons-material/Verified";
import ArrowOutwardRoundedIcon from "@mui/icons-material/ArrowOutwardRounded";
import { useTranslation } from "react-i18next";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../../../components/threeSectionLayout/panelContainers/RightBarHeader";
import TagChipList from "../../../components/shared/TagChip";
import { SpecStatus } from "../../../components/shared/SpecSheet";
import {
  InfoGrid,
  InfoHeading,
} from "../../../components/models/session/InfoSheet";
import { dashButtonSx } from "../../../styles/dashButton";
import type { IPlugin } from "../../../types/plugin";
import {
  isPluginInstalled,
  pluginDisplayName,
  pluginHasUpdate,
  pluginLicense,
  pluginTagNames,
} from "../pluginUtils";

interface PluginsRightBarProps {
  plugin: IPlugin | null;
  onOpen?: (plugin: IPlugin) => void;
}

export default function PluginsRightBar({
  plugin,
  onOpen,
}: PluginsRightBarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins", "common"]);

  const renderPlugin = (current: IPlugin) => {
    const installed = isPluginInstalled(current);
    const tags = pluginTagNames(current);
    const unknown = t("plugins:label.unknownVersion");
    const license = pluginLicense(current);
    const cells = [
      {
        key: "author",
        label: t("plugins:label.author"),
        value: current.author || unknown,
        truncate: true,
      },
      ...(license
        ? [
            {
              key: "license",
              label: t("plugins:label.license"),
              value: license.name ?? t("plugins:label.unknownLicense"),
              truncate: true,
            },
          ]
        : []),
      {
        key: "source",
        label: t("plugins:label.source"),
        value: current.verified
          ? t("plugins:label.verifiedShort")
          : t("plugins:label.community"),
      },
      {
        key: "status",
        label: t("plugins:label.status"),
        value: (
          <SpecStatus
            label={
              installed
                ? t("plugins:label.installed")
                : t("plugins:label.notInstalled")
            }
            tone={
              installed
                ? theme.palette.success.main
                : theme.palette.text.disabled
            }
          />
        ),
      },
      {
        key: "installed",
        label: t("plugins:label.installedVersion"),
        value: installed
          ? current.installed_version || unknown
          : t("plugins:label.notInstalled"),
        mono: installed && Boolean(current.installed_version),
      },
      {
        key: "latest",
        label: t("plugins:label.latestVersion"),
        value: current.lastest_version || unknown,
        mono: Boolean(current.lastest_version),
        color: pluginHasUpdate(current)
          ? theme.palette.primary.main
          : undefined,
        tooltip: pluginHasUpdate(current)
          ? t("plugins:label.updateAvailable")
          : undefined,
      },
    ];

    return (
      <Box sx={{ display: "flex", flexDirection: "column", gap: 5 }}>
        <Box>
          <Box
            sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}
          >
            <Typography
              component="h3"
              sx={{
                fontSize: 16,
                fontWeight: 700,
                lineHeight: 1.35,
                overflowWrap: "anywhere",
              }}
            >
              {pluginDisplayName(current)}
            </Typography>
            {current.verified && (
              <Tooltip title={t("plugins:label.verified")} placement="top">
                <VerifiedIcon
                  aria-label={t("plugins:label.verifiedShort")}
                  sx={{ fontSize: 16, flexShrink: 0, color: "primary.main" }}
                />
              </Tooltip>
            )}
          </Box>
          {current.summary && (
            <Typography
              sx={{
                mt: 1,
                fontSize: 13,
                lineHeight: 1.55,
                color: "text.secondary",
              }}
            >
              {current.summary}
            </Typography>
          )}
          {onOpen && (
            <Box
              component="button"
              type="button"
              onClick={() => onOpen(current)}
              sx={[dashButtonSx(theme, "secondary"), { mt: 3 }]}
            >
              <ArrowOutwardRoundedIcon />
              {t("plugins:button.openPlugin")}
            </Box>
          )}
        </Box>
        <Box component="section">
          <InfoHeading>{t("plugins:label.details")}</InfoHeading>
          <InfoGrid cells={cells} minCellWidth={150} />
        </Box>
        {tags.length > 0 && (
          <Box component="section">
            <InfoHeading>{t("plugins:label.tags")}</InfoHeading>
            <TagChipList tags={tags} />
          </Box>
        )}
      </Box>
    );
  };

  return (
    <SideBar>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <RightBarHeader
          title={t("plugins:label.pluginDetails")}
          Icon={InfoOutlinedIcon}
        />
        {plugin ? (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: 3, py: 4 }}>
            {renderPlugin(plugin)}
          </Box>
        ) : (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              p: 6,
            }}
          >
            <Typography
              sx={{
                fontSize: 13,
                color: "text.secondary",
                textAlign: "center",
              }}
            >
              {t("plugins:label.selectPluginHint")}
            </Typography>
          </Box>
        )}
      </Box>
    </SideBar>
  );
}
