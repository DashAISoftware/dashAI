import PropTypes from "prop-types";
import { Box, Button, Chip, Stack, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import VerifiedIcon from "@mui/icons-material/Verified";
import { useTranslation } from "react-i18next";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import { PluginStatus } from "../../../types/plugin";
import { pluginDisplayName } from "./PluginListSection";

function InfoRow({ label, children }) {
  return (
    <Box sx={{ py: 2 }}>
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Box sx={{ mt: 0.5 }}>{children}</Box>
    </Box>
  );
}

InfoRow.propTypes = {
  label: PropTypes.string.isRequired,
  children: PropTypes.node,
};

export default function PluginsRightBar({ plugin, onOpen }) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins"]);
  const isInstalled = plugin?.status === PluginStatus.INSTALLED;

  return (
    <SideBar>
      <Box sx={{ display: "flex", flexDirection: "column", height: "100%" }}>
        <Box
          sx={{
            p: 4,
            height: 64,
            display: "flex",
            alignItems: "center",
            flexShrink: 0,
            borderBottom: `1px solid ${theme.palette.ui.border}`,
          }}
        >
          <Typography variant="h6" color="text.primary">
            {t("plugins:label.pluginDetails")}
          </Typography>
        </Box>
        <Box sx={{ flex: 1, overflowY: "auto", p: 4 }}>
          {!plugin ? (
            <Box
              sx={{
                height: "100%",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ textAlign: "center" }}
              >
                {t("plugins:label.selectPluginHint")}
              </Typography>
            </Box>
          ) : (
            <>
              <Box sx={{ pb: 2 }}>
                <Typography variant="h6" color="text.primary">
                  {pluginDisplayName(plugin)}
                </Typography>
                {plugin.summary && (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mt: 1 }}
                  >
                    {plugin.summary}
                  </Typography>
                )}
                {onOpen && (
                  <Button
                    size="small"
                    variant="outlined"
                    onClick={() => onOpen(plugin)}
                    sx={{ mt: 3 }}
                  >
                    {t("plugins:button.openPlugin")}
                  </Button>
                )}
              </Box>
              <InfoRow label={t("plugins:label.author")}>
                <Typography variant="body1">{plugin.author}</Typography>
                <Box
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    gap: 1,
                    color: "text.secondary",
                  }}
                >
                  {plugin.verified && (
                    <VerifiedIcon color="primary" sx={{ fontSize: 16 }} />
                  )}
                  <Typography variant="body2">
                    {plugin.verified
                      ? t("plugins:label.verifiedShort")
                      : t("plugins:label.community")}
                  </Typography>
                </Box>
              </InfoRow>
              {plugin.license && (
                <InfoRow label={t("plugins:label.license")}>
                  <Typography variant="body1">{plugin.license}</Typography>
                </InfoRow>
              )}
              <InfoRow label={t("plugins:label.status")}>
                <Typography variant="body1">
                  {isInstalled
                    ? t("plugins:label.installed")
                    : t("plugins:label.notInstalled")}
                </Typography>
              </InfoRow>
              <InfoRow label={t("plugins:label.installedVersion")}>
                <Typography variant="body1">
                  {plugin.installed_version || t("plugins:label.notInstalled")}
                </Typography>
              </InfoRow>
              <InfoRow label={t("plugins:label.latestVersion")}>
                <Typography variant="body1">
                  {plugin.lastest_version || t("plugins:label.unknownVersion")}
                </Typography>
              </InfoRow>
              {plugin.tags?.length > 0 && (
                <InfoRow label={t("plugins:label.tags")}>
                  <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                    {plugin.tags.map((tag) => (
                      <Chip
                        key={tag.id}
                        label={tag.name}
                        size="small"
                        variant="outlined"
                      />
                    ))}
                  </Stack>
                </InfoRow>
              )}
            </>
          )}
        </Box>
      </Box>
    </SideBar>
  );
}

PluginsRightBar.propTypes = {
  plugin: PropTypes.object,
  onOpen: PropTypes.func,
};
