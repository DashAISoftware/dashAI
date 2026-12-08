import PropTypes from "prop-types";
import {
  Box,
  Button,
  CircularProgress,
  Tooltip,
  Typography,
} from "@mui/material";
import VerifiedIcon from "@mui/icons-material/Verified";
import { useTranslation } from "react-i18next";
import { PluginStatus } from "../../../types/plugin";
import { pluginDisplayName } from "../pluginUtils";

const COLUMNS = "minmax(0, 1.2fr) minmax(0, 2fr) minmax(0, 1fr) 72px 96px";

function PluginRowAction({ plugin, pending, onAction }) {
  const { t } = useTranslation(["plugins"]);
  const loading = Boolean(pending);

  if (plugin.status === PluginStatus.INSTALLED) {
    return (
      <Typography variant="caption" color="success.main">
        {t("plugins:label.installed")}
      </Typography>
    );
  }

  return (
    <Button
      size="small"
      variant="outlined"
      disabled={loading}
      onClick={(event) => {
        event.stopPropagation();
        onAction(plugin, "install");
      }}
      onDoubleClick={(event) => event.stopPropagation()}
      sx={{ minWidth: 0, py: 0, px: 2 }}
    >
      {loading ? <CircularProgress size={14} /> : t("plugins:button.install")}
    </Button>
  );
}

PluginRowAction.propTypes = {
  plugin: PropTypes.object.isRequired,
  pending: PropTypes.string,
  onAction: PropTypes.func.isRequired,
};

function PluginRow({ plugin, selected, onSelect, onOpen, pending, onAction }) {
  const { t } = useTranslation(["plugins"]);
  const version = plugin.installed_version || plugin.lastest_version;
  const tags = (plugin.tags ?? []).map((tag) => tag.name);

  return (
    <Box
      role="row"
      tabIndex={0}
      aria-selected={selected}
      onClick={() => onSelect(plugin)}
      onDoubleClick={() => onOpen(plugin)}
      onKeyDown={(event) => {
        if (event.key === "Enter") onOpen(plugin);
        if (event.key === " ") {
          event.preventDefault();
          onSelect(plugin);
        }
      }}
      sx={{
        display: "grid",
        gridTemplateColumns: COLUMNS,
        alignItems: "center",
        columnGap: 4,
        minHeight: 40,
        px: 3,
        cursor: "pointer",
        borderBottom: 1,
        borderColor: "divider",
        bgcolor: selected ? "action.selected" : "transparent",
        "&:hover": { bgcolor: selected ? "action.selected" : "action.hover" },
        "&:focus-visible": {
          outline: 2,
          outlineColor: "primary.main",
          outlineOffset: -2,
        },
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
        <Typography variant="body2" fontWeight={600} noWrap>
          {pluginDisplayName(plugin)}
        </Typography>
        {plugin.verified && (
          <Tooltip title={t("plugins:label.verified")} arrow placement="top">
            <VerifiedIcon
              color="primary"
              sx={{ fontSize: 14, flexShrink: 0 }}
            />
          </Tooltip>
        )}
      </Box>
      <Typography variant="body2" color="text.secondary" noWrap>
        {plugin.summary}
      </Typography>
      <Typography variant="caption" color="text.secondary" noWrap>
        {tags.join(", ")}
      </Typography>
      <Typography
        variant="caption"
        color="text.secondary"
        noWrap
        sx={{ fontFamily: "monospace" }}
      >
        {version ? `v${version}` : ""}
      </Typography>
      <Box sx={{ display: "flex", justifyContent: "flex-end" }}>
        <PluginRowAction
          plugin={plugin}
          pending={pending}
          onAction={onAction}
        />
      </Box>
    </Box>
  );
}

PluginRow.propTypes = {
  plugin: PropTypes.object.isRequired,
  selected: PropTypes.bool,
  onSelect: PropTypes.func.isRequired,
  onOpen: PropTypes.func.isRequired,
  pending: PropTypes.string,
  onAction: PropTypes.func.isRequired,
};

export default function PluginRowList({
  plugins,
  selectedId,
  onSelect,
  onOpen,
  pending,
  onAction,
}) {
  const { t } = useTranslation(["plugins", "common"]);

  return (
    <Box role="grid" sx={{ borderTop: 1, borderColor: "divider" }}>
      <Box
        role="row"
        sx={{
          display: "grid",
          gridTemplateColumns: COLUMNS,
          columnGap: 4,
          px: 3,
          py: 1,
          borderBottom: 1,
          borderColor: "divider",
        }}
      >
        {[
          { key: "name", label: t("common:name") },
          { key: "summary", label: t("plugins:label.summary") },
          { key: "tags", label: t("plugins:label.tags") },
          { key: "version", label: t("plugins:label.versionColumn") },
          { key: "action", label: "" },
        ].map(({ key, label }) => (
          <Typography
            key={key}
            variant="caption"
            color="text.secondary"
            fontWeight={600}
            noWrap
          >
            {label}
          </Typography>
        ))}
      </Box>
      {plugins.map((plugin) => (
        <PluginRow
          key={plugin.id}
          plugin={plugin}
          selected={plugin.id === selectedId}
          onSelect={onSelect}
          onOpen={onOpen}
          pending={pending[plugin.id]}
          onAction={onAction}
        />
      ))}
    </Box>
  );
}

PluginRowList.propTypes = {
  plugins: PropTypes.array.isRequired,
  selectedId: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
  onOpen: PropTypes.func.isRequired,
  pending: PropTypes.object.isRequired,
  onAction: PropTypes.func.isRequired,
};
