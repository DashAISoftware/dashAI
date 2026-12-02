import PropTypes from "prop-types";
import {
  Box,
  Breadcrumbs,
  Button,
  Chip,
  CircularProgress,
  Divider,
  IconButton,
  Link,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tooltip,
  Typography,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import VerifiedIcon from "@mui/icons-material/Verified";
import DownloadIcon from "@mui/icons-material/Download";
import UpgradeIcon from "@mui/icons-material/Upgrade";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useTranslation } from "react-i18next";
import { PluginStatus } from "../../../types/plugin";
import usePluginsUpdate from "../hooks/usePluginsUpdate";
import usePluginsUpgrade from "../hooks/usePluginsUpgrade";
import { pluginDisplayName } from "./PluginListSection";

function isMarkdownContentType(contentType) {
  return (contentType ?? "").toLowerCase().startsWith("text/markdown");
}

const markdownTableComponents = {
  table: ({ children }) => (
    <TableContainer component={Paper} variant="outlined" sx={{ my: 2 }}>
      <Table size="small">{children}</Table>
    </TableContainer>
  ),
  thead: ({ children }) => <TableHead>{children}</TableHead>,
  tbody: ({ children }) => <TableBody>{children}</TableBody>,
  tr: ({ children }) => <TableRow>{children}</TableRow>,
  th: ({ children, style }) => (
    <TableCell sx={{ fontWeight: 600 }} align={style?.textAlign}>
      {children}
    </TableCell>
  ),
  td: ({ children, style }) => (
    <TableCell align={style?.textAlign}>{children}</TableCell>
  ),
};

export default function PluginDetailView({ plugin, onBack, onChanged }) {
  const { t } = useTranslation(["plugins", "common"]);
  const isInstalled = plugin.status === PluginStatus.INSTALLED;

  const { updatePlugin, loading: updating } = usePluginsUpdate({
    pluginId: plugin.id,
    newStatus: isInstalled ? PluginStatus.REGISTERED : PluginStatus.INSTALLED,
    onSuccess: () => onChanged(plugin, !isInstalled),
  });
  const { upgradePlugin } = usePluginsUpgrade({ pluginId: plugin.id });
  const canUpgrade =
    isInstalled && plugin.installed_version !== plugin.lastest_version;

  return (
    <Box sx={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
      <Box sx={{ mb: 4, display: "flex", alignItems: "center", gap: 2 }}>
        <IconButton size="small" onClick={onBack}>
          <ArrowBackIcon fontSize="small" />
        </IconButton>
        <Breadcrumbs>
          <Link
            component="button"
            underline="hover"
            color="inherit"
            onClick={onBack}
          >
            {t("common:plugins")}
          </Link>
          <Typography color="text.primary">
            {pluginDisplayName(plugin)}
          </Typography>
        </Breadcrumbs>
      </Box>

      <Box
        sx={{
          px: 4,
          pt: 4,
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 4,
        }}
      >
        <Box sx={{ minWidth: 0 }}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
            <Typography variant="h5" sx={{ fontWeight: 700 }} noWrap>
              {pluginDisplayName(plugin)}
            </Typography>
            {plugin.verified && (
              <Tooltip
                title={t("plugins:label.verified")}
                arrow
                placement="top"
              >
                <VerifiedIcon color="primary" sx={{ fontSize: 20 }} />
              </Tooltip>
            )}
          </Box>
          <Typography variant="body1" color="text.secondary">
            {plugin.summary}
          </Typography>
          {plugin.tags?.length > 0 && (
            <Stack
              direction="row"
              spacing={1}
              useFlexGap
              flexWrap="wrap"
              sx={{ mt: 2 }}
            >
              {plugin.tags.map((tag) => (
                <Chip
                  key={tag.id}
                  label={tag.name}
                  size="small"
                  variant="outlined"
                />
              ))}
            </Stack>
          )}
        </Box>
        <Stack direction="row" spacing={2} sx={{ flexShrink: 0 }}>
          {isInstalled && (
            <Button
              size="small"
              variant="outlined"
              startIcon={<UpgradeIcon />}
              disabled={!canUpgrade}
              onClick={() => upgradePlugin()}
            >
              {t("plugins:button.upgrade")}
            </Button>
          )}
          <Button
            size="small"
            variant={isInstalled ? "outlined" : "contained"}
            color={isInstalled ? "error" : "primary"}
            disabled={updating}
            startIcon={
              updating ? (
                <CircularProgress size={14} color="inherit" />
              ) : isInstalled ? (
                <DeleteOutlineIcon />
              ) : (
                <DownloadIcon />
              )
            }
            onClick={() => updatePlugin()}
          >
            {isInstalled
              ? t("plugins:button.uninstall")
              : t("plugins:button.install")}
          </Button>
        </Stack>
      </Box>

      <Divider sx={{ my: 4 }} />

      <Box sx={{ px: 4, pb: 4 }}>
        <Typography variant="h6" sx={{ mb: 2 }}>
          {t("plugins:label.details")}
        </Typography>
        {isMarkdownContentType(plugin.description_content_type) ? (
          <Markdown
            remarkPlugins={[remarkGfm]}
            components={markdownTableComponents}
          >
            {plugin.description}
          </Markdown>
        ) : (
          <Typography component="pre" sx={{ whiteSpace: "pre-wrap" }}>
            {plugin.description}
          </Typography>
        )}
      </Box>
    </Box>
  );
}

PluginDetailView.propTypes = {
  plugin: PropTypes.object.isRequired,
  onBack: PropTypes.func.isRequired,
  onChanged: PropTypes.func.isRequired,
};
