import { useState, type ChangeEvent, type KeyboardEvent } from "react";
import { Box, Collapse, Divider, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import VerifiedIcon from "@mui/icons-material/Verified";
import { useTranslation } from "react-i18next";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import LeftBarSearch, {
  type ActiveFilters,
  type FilterGroup,
} from "../../../components/threeSectionLayout/LeftBarSearch";
import SectionHeader from "../../../components/threeSectionLayout/SectionHeader";
import LoadingText from "../../../components/shared/LoadingText";
import type { IPlugin } from "../../../types/plugin";
import { pluginDisplayName } from "../pluginUtils";
import LoadingMark from "../../../components/shared/logo/LoadingMark";

interface PluginLeftRowProps {
  plugin: IPlugin;
  selected: boolean;
  onSelect: (plugin: IPlugin) => void;
  onOpen: (plugin: IPlugin) => void;
}

function PluginLeftRow({
  plugin,
  selected,
  onSelect,
  onOpen,
}: PluginLeftRowProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins"]);
  return (
    <Box
      role="button"
      tabIndex={0}
      aria-current={selected ? "true" : undefined}
      onClick={() => onSelect(plugin)}
      onDoubleClick={() => onOpen(plugin)}
      onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
        if (event.key === "Enter") {
          event.preventDefault();
          onOpen(plugin);
        } else if (event.key === " ") {
          event.preventDefault();
          onSelect(plugin);
        }
      }}
      sx={{
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        minHeight: 46,
        mx: 2,
        my: 0.25,
        px: 3,
        py: 1,
        borderRadius: `${theme.layout.radius.surface}px`,
        cursor: "pointer",
        bgcolor: selected
          ? alpha(theme.palette.primary.main, 0.1)
          : "transparent",
        transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
        "&:hover": {
          bgcolor: selected
            ? alpha(theme.palette.primary.main, 0.12)
            : theme.palette.action.hover,
        },
        "&:focus-visible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: -2,
        },
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
        <Typography
          noWrap
          sx={{
            fontSize: 13.5,
            lineHeight: 1.35,
            fontWeight: selected ? 500 : 400,
            color: selected ? "primary.main" : "text.primary",
          }}
        >
          {pluginDisplayName(plugin)}
        </Typography>
        {plugin.verified && (
          <Tooltip title={t("plugins:label.verified")} placement="top">
            <VerifiedIcon
              aria-label={t("plugins:label.verifiedShort")}
              sx={{ fontSize: 14, flexShrink: 0, color: "primary.main" }}
            />
          </Tooltip>
        )}
      </Box>
      <Box
        sx={{
          display: "flex",
          alignItems: "baseline",
          gap: 1.5,
          minWidth: 0,
          color: "text.secondary",
        }}
      >
        <Typography noWrap sx={{ fontSize: 12, lineHeight: 1.4, minWidth: 0 }}>
          {plugin.author}
        </Typography>
        {plugin.installed_version && (
          <Typography
            noWrap
            sx={{
              flexShrink: 0,
              fontSize: 11.5,
              fontFamily: '"Geist Mono", monospace',
            }}
          >
            {`v${plugin.installed_version}`}
          </Typography>
        )}
      </Box>
    </Box>
  );
}

interface PluginsLeftBarProps {
  plugins: IPlugin[];
  loading: boolean;
  narrowing: boolean;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  filterGroups: FilterGroup[];
  filters: ActiveFilters;
  onFiltersChange: (next: ActiveFilters) => void;
  selectedId: number | null;
  onSelect: (plugin: IPlugin) => void;
  onOpen: (plugin: IPlugin) => void;
}

export default function PluginsLeftBar({
  plugins,
  loading,
  narrowing,
  searchQuery,
  onSearchChange,
  filterGroups,
  filters,
  onFiltersChange,
  selectedId,
  onSelect,
  onOpen,
}: PluginsLeftBarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins", "common"]);
  const [open, setOpen] = useState(true);

  const renderBody = () => {
    if (loading) {
      return (
        <Box
          sx={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 2,
            px: 5,
            py: 6,
          }}
        >
          <LoadingMark />
          <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
            <LoadingText>{t("plugins:label.loadingPlugins")}</LoadingText>
          </Typography>
        </Box>
      );
    }
    if (plugins.length === 0) {
      return (
        <Typography
          sx={{ px: 5, py: 3, fontSize: 13, color: "text.secondary" }}
        >
          {narrowing
            ? t("plugins:label.noMatches")
            : t("plugins:label.noInstalledPlugins")}
        </Typography>
      );
    }
    return plugins.map((plugin) => (
      <PluginLeftRow
        key={plugin.id}
        plugin={plugin}
        selected={plugin.id === selectedId}
        onSelect={onSelect}
        onOpen={onOpen}
      />
    ));
  };

  return (
    <SideBar>
      <LeftBarSearch
        placeholder={t("plugins:label.searchPlugins")}
        value={searchQuery}
        onChange={(event: ChangeEvent<HTMLInputElement>) =>
          onSearchChange(event.target.value)
        }
        groups={filterGroups}
        active={filters}
        onActiveChange={onFiltersChange}
      />
      <Divider sx={{ mx: 3, borderColor: "divider" }} />
      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          pt: 2,
          pb: 2,
        }}
      >
        <SectionHeader
          label={t("plugins:label.installed")}
          count={loading ? undefined : plugins.length}
          tone={theme.palette.primary.main}
          onClick={() => setOpen((value) => !value)}
          expanded={open || narrowing}
        />
        <Collapse in={open || narrowing}>
          <Box sx={{ mt: 0.5 }}>{renderBody()}</Box>
        </Collapse>
      </Box>
    </SideBar>
  );
}
