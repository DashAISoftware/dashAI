import { useRef, type KeyboardEvent, type MouseEvent } from "react";
import { Box, CircularProgress, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import VerifiedIcon from "@mui/icons-material/Verified";
import { useTranslation } from "react-i18next";
import { SpecStatus } from "../../../components/shared/SpecSheet";
import LoadingText from "../../../components/shared/LoadingText";
import { dashButtonSx } from "../../../styles/dashButton";
import type { IPlugin } from "../../../types/plugin";
import {
  isPluginInstalled,
  pluginDisplayName,
  pluginHasUpdate,
  pluginVersion,
  type PluginAction,
} from "../pluginUtils";

const COLUMNS = "minmax(0, 1.3fr) minmax(0, 2fr) 76px 120px";
const MONO = '"Geist Mono", monospace';

interface RowActionProps {
  plugin: IPlugin;
  pending?: PluginAction;
  onAction: (plugin: IPlugin, action: PluginAction) => void;
}

function RowAction({ plugin, pending, onAction }: RowActionProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins"]);
  const stop = (event: MouseEvent) => event.stopPropagation();
  const smallButton = [
    dashButtonSx(theme, "secondary"),
    { height: 28, px: "10px", fontSize: 12.5 },
  ];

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
        onClick={(event: MouseEvent) => {
          stop(event);
          onAction(plugin, pending);
        }}
        onDoubleClick={stop}
        sx={[
          ...smallButton,
          { gap: 1.25, color: "text.secondary", fontWeight: 500 },
        ]}
      >
        <CircularProgress size={12} color="inherit" />
        <LoadingText>{labels[pending]}</LoadingText>
      </Box>
    );
  }

  if (pluginHasUpdate(plugin)) {
    return (
      <Box
        component="button"
        type="button"
        onClick={(event: MouseEvent) => {
          stop(event);
          onAction(plugin, "update");
        }}
        onDoubleClick={stop}
        sx={smallButton}
      >
        {t("plugins:button.update")}
      </Box>
    );
  }

  if (isPluginInstalled(plugin)) {
    return (
      <SpecStatus
        label={t("plugins:label.installed")}
        tone={theme.palette.success.main}
      />
    );
  }

  return (
    <Box
      component="button"
      type="button"
      onClick={(event: MouseEvent) => {
        stop(event);
        onAction(plugin, "install");
      }}
      onDoubleClick={stop}
      sx={smallButton}
    >
      {t("plugins:button.install")}
    </Box>
  );
}

interface PluginRowListProps {
  plugins: IPlugin[];
  selectedId: number | null;
  onSelect: (plugin: IPlugin) => void;
  onOpen: (plugin: IPlugin) => void;
  pending: Record<number, PluginAction>;
  onAction: (plugin: IPlugin, action: PluginAction) => void;
}

export default function PluginRowList({
  plugins,
  selectedId,
  onSelect,
  onOpen,
  pending,
  onAction,
}: PluginRowListProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins", "common"]);
  const rowsRef = useRef<Array<HTMLDivElement | null>>([]);

  const focusRow = (index: number) => {
    const plugin = plugins[index];
    if (!plugin) return;
    rowsRef.current[index]?.focus();
    onSelect(plugin);
  };

  const onKeyDown = (
    event: KeyboardEvent<HTMLDivElement>,
    plugin: IPlugin,
    index: number,
  ) => {
    if (event.target !== event.currentTarget) return;
    if (event.key === "Enter") {
      event.preventDefault();
      onOpen(plugin);
    } else if (event.key === " ") {
      event.preventDefault();
      onSelect(plugin);
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      focusRow(index + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      focusRow(index - 1);
    }
  };

  const headers = [
    t("common:name"),
    t("plugins:label.summary"),
    t("plugins:label.versionColumn"),
    "",
  ];

  return (
    <Box
      role="grid"
      aria-label={t("common:plugins")}
      sx={{
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        bgcolor: "background.paper",
      }}
    >
      <Box
        role="row"
        sx={{
          display: "grid",
          gridTemplateColumns: COLUMNS,
          alignItems: "center",
          columnGap: 4,
          minHeight: 34,
          px: 4,
          bgcolor: "background.box",
          borderBottom: `1px solid ${theme.palette.divider}`,
        }}
      >
        {headers.map((label, index) => (
          <Typography
            key={index}
            role="columnheader"
            variant="sectionLabel"
            color="text.secondary"
            align="center"
            noWrap
          >
            {label}
          </Typography>
        ))}
      </Box>
      {plugins.map((plugin, index) => {
        const selected = plugin.id === selectedId;
        const version = pluginVersion(plugin);
        return (
          <Box
            key={plugin.id}
            ref={(node: HTMLDivElement | null) => {
              rowsRef.current[index] = node;
            }}
            role="row"
            tabIndex={0}
            aria-selected={selected}
            onClick={() => onSelect(plugin)}
            onDoubleClick={() => onOpen(plugin)}
            onKeyDown={(event: KeyboardEvent<HTMLDivElement>) =>
              onKeyDown(event, plugin, index)
            }
            sx={{
              display: "grid",
              gridTemplateColumns: COLUMNS,
              alignItems: "center",
              columnGap: 4,
              minHeight: 46,
              px: 4,
              cursor: "pointer",
              userSelect: "none",
              borderTop:
                index === 0 ? "none" : `1px solid ${theme.palette.divider}`,
              bgcolor: selected
                ? alpha(theme.palette.primary.main, 0.08)
                : "transparent",
              boxShadow: selected
                ? `inset 3px 0 0 ${theme.palette.primary.main}`
                : "none",
              transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
              "&:hover": {
                bgcolor: selected
                  ? alpha(theme.palette.primary.main, 0.1)
                  : theme.palette.action.hover,
              },
              "&:focus-visible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: -2,
              },
            }}
          >
            <Box
              role="gridcell"
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1,
                minWidth: 0,
              }}
            >
              <Typography
                noWrap
                title={pluginDisplayName(plugin)}
                sx={{
                  fontSize: 13.5,
                  fontWeight: 600,
                  color: selected ? "primary.main" : "text.primary",
                }}
              >
                {pluginDisplayName(plugin)}
              </Typography>
              {plugin.verified && (
                <Tooltip title={t("plugins:label.verified")} placement="top">
                  <VerifiedIcon
                    aria-label={t("plugins:label.verifiedShort")}
                    sx={{ fontSize: 15, flexShrink: 0, color: "primary.main" }}
                  />
                </Tooltip>
              )}
            </Box>
            <Typography
              role="gridcell"
              noWrap
              title={plugin.summary}
              sx={{ fontSize: 13, color: "text.secondary", minWidth: 0 }}
            >
              {plugin.summary}
            </Typography>
            <Typography
              role="gridcell"
              noWrap
              sx={{ fontSize: 12, color: "text.secondary", fontFamily: MONO }}
            >
              {version ? `v${version}` : ""}
            </Typography>
            <Box
              role="gridcell"
              sx={{ display: "flex", justifyContent: "flex-end", minWidth: 0 }}
            >
              <RowAction
                plugin={plugin}
                pending={pending[plugin.id]}
                onAction={onAction}
              />
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}
