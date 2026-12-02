import { useState } from "react";
import PropTypes from "prop-types";
import { Box, Collapse, IconButton, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import KeyboardArrowRightIcon from "@mui/icons-material/KeyboardArrowRight";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import VerifiedIcon from "@mui/icons-material/Verified";
import { useTranslation } from "react-i18next";

export function pluginDisplayName(plugin) {
  return plugin.name.replace("dashai-", "");
}

function PluginRow({ plugin, selected, onClick }) {
  const { t } = useTranslation(["plugins"]);
  const version = plugin.installed_version
    ? `v${plugin.installed_version}`
    : null;
  const description = [plugin.author, version].filter(Boolean).join(" | ");

  return (
    <Box
      onClick={onClick}
      sx={{
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        minHeight: 50,
        px: 4,
        py: 1,
        cursor: "pointer",
        borderRadius: 1,
        bgcolor: selected ? "action.selected" : "transparent",
        "&:hover": { bgcolor: selected ? "action.selected" : "action.hover" },
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
        <Typography variant="body1" color="text.primary" noWrap>
          {pluginDisplayName(plugin)}
        </Typography>
        {plugin.verified && (
          <Tooltip title={t("plugins:label.verified")} arrow placement="top">
            <VerifiedIcon
              color="primary"
              sx={{ fontSize: 16, flexShrink: 0 }}
            />
          </Tooltip>
        )}
      </Box>
      <Typography variant="body2" color="text.secondary" noWrap sx={{ pl: 1 }}>
        {description}
      </Typography>
    </Box>
  );
}

PluginRow.propTypes = {
  plugin: PropTypes.object.isRequired,
  selected: PropTypes.bool,
  onClick: PropTypes.func.isRequired,
};

export default function PluginListSection({
  title,
  Icon,
  plugins,
  selectedId,
  onSelect,
  emptyText,
}) {
  const theme = useTheme();
  const [open, setOpen] = useState(true);

  return (
    <Box sx={{ py: 2 }}>
      <Box
        display="flex"
        alignItems="center"
        onClick={() => setOpen((value) => !value)}
        sx={{
          cursor: "pointer",
          py: 2,
          px: 4,
          borderRadius: 1,
          "&:hover": { bgcolor: theme.palette.ui.hover },
        }}
      >
        <Icon sx={{ fontSize: 20, color: theme.palette.primary.main, mr: 4 }} />
        <Typography
          variant="h5"
          color="text.primary"
          noWrap
          sx={{ flex: 1 }}
          title={title}
        >
          {title}
        </Typography>
        <Typography
          variant="body2"
          component="div"
          sx={{
            mr: 2,
            bgcolor: "primary.main",
            color: "primary.contrastText",
            borderRadius: "10px",
            minWidth: 20,
            height: 20,
            px: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {plugins.length}
        </Typography>
        <IconButton size="small" disableRipple sx={{ cursor: "inherit" }}>
          {open ? (
            <KeyboardArrowDownIcon
              sx={{ fontSize: 20, color: theme.palette.primary.main }}
            />
          ) : (
            <KeyboardArrowRightIcon
              sx={{ fontSize: 20, color: theme.palette.primary.main }}
            />
          )}
        </IconButton>
      </Box>
      <Collapse in={open}>
        <Box sx={{ px: 4 }}>
          {plugins.length === 0 ? (
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ textAlign: "center", py: 4 }}
            >
              {emptyText}
            </Typography>
          ) : (
            plugins.map((plugin) => (
              <PluginRow
                key={plugin.id}
                plugin={plugin}
                selected={plugin.id === selectedId}
                onClick={() => onSelect(plugin)}
              />
            ))
          )}
        </Box>
      </Collapse>
    </Box>
  );
}

PluginListSection.propTypes = {
  title: PropTypes.string.isRequired,
  Icon: PropTypes.elementType.isRequired,
  plugins: PropTypes.array.isRequired,
  selectedId: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
  emptyText: PropTypes.string,
};
