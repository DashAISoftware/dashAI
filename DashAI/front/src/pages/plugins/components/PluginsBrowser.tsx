import { useMemo, useState, type ReactNode } from "react";
import { Box, ButtonBase, Menu, MenuItem, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import SwapVertRoundedIcon from "@mui/icons-material/SwapVertRounded";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import { useTranslation } from "react-i18next";
import SegmentedControl from "../../../components/shared/SegmentedControl";
import LoadingText from "../../../components/shared/LoadingText";
import { dashButtonSx } from "../../../styles/dashButton";
import type { IPlugin } from "../../../types/plugin";
import type { PluginAction } from "../pluginUtils";
import PluginRowList from "./PluginRowList";
import LoadingMark from "../../../components/shared/logo/LoadingMark";
import ModuleTitle from "../../../components/shared/logo/ModuleTitle";
import EmptyStateMark from "../../../components/shared/logo/EmptyStateMark";
import { logoPatternSx } from "../../../components/shared/logo/logoPatternSx";

export type PluginCategory = "browse" | "installed";
type SortOrder = "latest" | "oldest";

interface PluginsBrowserProps {
  category: PluginCategory;
  onCategoryChange: (category: PluginCategory) => void;
  plugins: IPlugin[];
  indexSize: number;
  loading: boolean;
  narrowing: boolean;
  onClearFilters: () => void;
  refreshing: boolean;
  onRefresh: () => void;
  selectedId: number | null;
  onSelect: (plugin: IPlugin) => void;
  onOpen: (plugin: IPlugin) => void;
  pending: Record<number, PluginAction>;
  onAction: (plugin: IPlugin, action: PluginAction) => void;
}

function SortMenu({
  value,
  onChange,
}: {
  value: SortOrder;
  onChange: (value: SortOrder) => void;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins", "common"]);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const options: { value: SortOrder; label: string }[] = [
    { value: "latest", label: t("plugins:label.latest") },
    { value: "oldest", label: t("plugins:label.oldest") },
  ];
  const current = options.find((option) => option.value === value);
  return (
    <>
      <ButtonBase
        aria-haspopup="menu"
        aria-expanded={Boolean(anchor)}
        aria-label={`${t("common:sortBy")} ${current?.label ?? ""}`}
        onClick={(event) => setAnchor(event.currentTarget)}
        sx={{
          height: 34,
          gap: 1.5,
          pl: 2.5,
          pr: 1.5,
          fontSize: "subtitle2.fontSize",
          fontWeight: 500,
          color: "text.primary",
          borderRadius: `${theme.layout.radius.control}px`,
          border: `1px solid ${
            anchor ? theme.palette.primary.main : theme.palette.ui.borderMed
          }`,
          bgcolor: "background.paper",
          "&.Mui-focusVisible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 1,
          },
        }}
      >
        <SwapVertRoundedIcon sx={{ fontSize: 17, color: "text.secondary" }} />
        {current?.label}
        <ExpandMoreRoundedIcon sx={{ fontSize: 18, color: "text.secondary" }} />
      </ButtonBase>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "left" }}
        transformOrigin={{ vertical: "top", horizontal: "left" }}
        slotProps={{
          paper: {
            sx: {
              minWidth: 168,
              borderRadius: `${theme.layout.radius.sheet - 2}px`,
            },
          },
          list: { dense: true },
        }}
      >
        {options.map((option) => (
          <MenuItem
            key={option.value}
            selected={option.value === value}
            role="menuitemradio"
            aria-checked={option.value === value}
            onClick={() => {
              onChange(option.value);
              setAnchor(null);
            }}
            sx={{ gap: 2, fontSize: "subtitle2.fontSize", minHeight: 34 }}
          >
            <Box sx={{ width: 18, display: "flex" }}>
              {option.value === value && (
                <CheckRoundedIcon
                  sx={{ fontSize: 17, color: "primary.main" }}
                />
              )}
            </Box>
            {option.label}
          </MenuItem>
        ))}
      </Menu>
    </>
  );
}

function CenterState({
  title,
  text,
  action,
  busy = false,
}: {
  title: ReactNode;
  text?: ReactNode;
  action?: ReactNode;
  busy?: boolean;
}) {
  const theme = useTheme();
  return (
    <Box
      role="status"
      aria-busy={busy || undefined}
      sx={{
        minHeight: 220,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 1.5,
        px: 6,
        py: 8,
        textAlign: "center",
        border: `1px dashed ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        ...(!busy && logoPatternSx(theme)),
      }}
    >
      {busy ? <LoadingMark /> : <EmptyStateMark sx={{ mb: 0.5 }} />}
      <Typography variant="h5" component="p">
        {title}
      </Typography>
      {text && (
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          {text}
        </Typography>
      )}
      {action && <Box sx={{ mt: 2 }}>{action}</Box>}
    </Box>
  );
}

export default function PluginsBrowser({
  category,
  onCategoryChange,
  plugins,
  indexSize,
  loading,
  narrowing,
  onClearFilters,
  refreshing,
  onRefresh,
  selectedId,
  onSelect,
  onOpen,
  pending,
  onAction,
}: PluginsBrowserProps) {
  const theme = useTheme();
  const { t } = useTranslation(["plugins", "common"]);
  const [sortOrder, setSortOrder] = useState<SortOrder>("latest");

  const sorted = useMemo(() => {
    const time = (plugin: IPlugin) => new Date(plugin.created).getTime();
    return [...plugins].sort((a, b) =>
      sortOrder === "latest" ? time(b) - time(a) : time(a) - time(b),
    );
  }, [plugins, sortOrder]);

  const refreshButton = (
    <Box
      component="button"
      type="button"
      onClick={onRefresh}
      disabled={refreshing}
      aria-busy={refreshing || undefined}
      sx={dashButtonSx(theme, "secondary")}
    >
      <RefreshRoundedIcon />
      {refreshing ? (
        <LoadingText>{t("plugins:label.refreshing")}</LoadingText>
      ) : (
        t("plugins:button.refresh")
      )}
    </Box>
  );

  const renderList = () => {
    if (loading) {
      return (
        <CenterState
          busy
          title={<LoadingText>{t("plugins:label.loadingPlugins")}</LoadingText>}
        />
      );
    }
    if (sorted.length > 0) {
      return (
        <PluginRowList
          plugins={sorted}
          selectedId={selectedId}
          onSelect={onSelect}
          onOpen={onOpen}
          pending={pending}
          onAction={onAction}
        />
      );
    }
    if (narrowing) {
      return (
        <CenterState
          title={t("plugins:label.noMatches")}
          action={
            <Box
              component="button"
              type="button"
              onClick={onClearFilters}
              sx={dashButtonSx(theme, "secondary")}
            >
              {t("common:clearFilters")}
            </Box>
          }
        />
      );
    }
    if (indexSize === 0) {
      return (
        <CenterState
          title={t("plugins:label.indexEmpty")}
          text={t("plugins:label.indexEmptyHelp")}
          action={refreshButton}
        />
      );
    }
    if (category === "installed") {
      return (
        <CenterState
          title={t("plugins:label.noInstalledPlugins")}
          action={
            <Box
              component="button"
              type="button"
              onClick={() => onCategoryChange("browse")}
              sx={dashButtonSx(theme, "secondary")}
            >
              {t("plugins:button.browsePlugins")}
            </Box>
          }
        />
      );
    }
    return <CenterState title={t("plugins:label.allInstalled")} />;
  };

  return (
    <Box sx={{ px: 6, pt: 6, pb: 8 }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 4,
        }}
      >
        <Box sx={{ minWidth: 0 }}>
          <ModuleTitle accent="purple">{t("common:plugins")}</ModuleTitle>
          <Typography
            variant="subtitle1"
            sx={{ color: "text.secondary", mt: 1.5, maxWidth: 760 }}
          >
            {t("plugins:label.pluginsModuleSubtitle")}
          </Typography>
        </Box>
        {refreshButton}
      </Box>

      <Box
        sx={{
          mt: 5,
          mb: 3,
          display: "flex",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 3,
        }}
      >
        <Box sx={{ width: 240 }}>
          <SegmentedControl
            ariaLabel={t("common:plugins")}
            value={category}
            onChange={(value) => onCategoryChange(value as PluginCategory)}
            options={[
              {
                value: "browse",
                label: t("plugins:label.browse"),
              },
              {
                value: "installed",
                label: t("plugins:label.installed"),
              },
            ]}
          />
        </Box>
        <SortMenu value={sortOrder} onChange={setSortOrder} />
        <Typography
          variant="caption"
          sx={{ ml: "auto", color: "text.secondary" }}
        >
          {t("plugins:label.rowHint")}
        </Typography>
      </Box>

      {renderList()}
    </Box>
  );
}
