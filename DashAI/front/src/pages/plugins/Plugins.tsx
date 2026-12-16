import { useMemo, useState, type ComponentType, type ReactNode } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import ModuleContainer from "../../components/layout/ModuleContainer";
import LeftPanel from "../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../components/threeSectionLayout/panels/RightPanel";
import { ThreePanelLayoutContext } from "../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import type {
  ActiveFilters,
  FilterGroup,
} from "../../components/threeSectionLayout/LeftBarSearch";
import BackCrumb from "../../components/shared/BackCrumb";
import Callout from "../../components/shared/Callout";
import LoadingText from "../../components/shared/LoadingText";
import { useThreePanelLayout as useThreePanelLayoutJs } from "../../hooks/useThreePanelsLayout";
import { updatePluginsDBFromPypi } from "../../api/plugins";
import { dashButtonSx } from "../../styles/dashButton";
import type { IPlugin } from "../../types/plugin";
import usePluginIndex from "./hooks/usePluginIndex";
import usePluginActions from "./hooks/usePluginActions";
import PluginsLeftBar from "./components/PluginsLeftBar";
import PluginsRightBar from "./components/PluginsRightBar";
import PluginsBrowser, {
  type PluginCategory,
} from "./components/PluginsBrowser";
import PluginDetailView from "./components/PluginDetailView";
import PluginActionDialog from "./components/PluginActionDialog";
import {
  TAG_FILTER,
  VERIFIED_FILTER,
  isPluginInstalled,
  pluginMatches,
  pluginTagNames,
  type PluginAction,
} from "./pluginUtils";

const useThreePanelLayout = useThreePanelLayoutJs as unknown as (options: {
  storageKey: string;
}) => unknown;

const LayoutProvider =
  ThreePanelLayoutContext.Provider as unknown as ComponentType<{
    value: unknown;
    children: ReactNode;
  }>;

export default function PluginsPage() {
  const theme = useTheme();
  const threePanelLayout = useThreePanelLayout({ storageKey: "plugins" });
  const navigate = useNavigate();
  const { t } = useTranslation(["plugins", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const segments = (useParams()["*"] ?? "").split("/").filter(Boolean);
  const category: PluginCategory =
    segments[0] === "installed" ? "installed" : "browse";
  const openedId =
    segments[1] === "details" && segments[2] ? Number(segments[2]) : null;

  const { installed, available, loading, reload } = usePluginIndex();
  const [searchQuery, setSearchQuery] = useState("");
  const [filters, setFilters] = useState<ActiveFilters>({});
  const [highlightedId, setHighlightedId] = useState<number | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const allPlugins = useMemo(
    () => [...installed, ...available],
    [installed, available],
  );
  const findPlugin = (pluginId: number | null) =>
    pluginId == null
      ? null
      : (allPlugins.find((plugin) => plugin.id === pluginId) ?? null);
  const openedPlugin = findPlugin(openedId);
  const highlightedPlugin = findPlugin(highlightedId);
  const shownPlugin = highlightedPlugin ?? openedPlugin;

  const narrowing =
    Boolean(searchQuery.trim()) ||
    Object.values(filters).some((values) => values.length > 0);
  const visible = (list: IPlugin[]) =>
    list.filter((plugin) => pluginMatches(plugin, searchQuery, filters));

  const filterGroups = useMemo<FilterGroup[]>(() => {
    const counts = new Map<string, number>();
    allPlugins.forEach((plugin) =>
      pluginTagNames(plugin).forEach((tag) =>
        counts.set(tag, (counts.get(tag) ?? 0) + 1),
      ),
    );
    return [
      {
        key: VERIFIED_FILTER,
        label: t("common:filterShow"),
        options: [
          {
            value: "verified",
            label: t("plugins:label.verifiedOnly"),
            count: allPlugins.filter((plugin) => plugin.verified).length,
          },
        ],
      },
      {
        key: TAG_FILTER,
        label: t("plugins:label.tags"),
        options: [...counts.keys()].sort().map((tag) => ({
          value: tag,
          label: tag,
          count: counts.get(tag),
        })),
      },
    ];
  }, [allPlugins, t]);

  const pathFor = (plugin: IPlugin) =>
    `/app/plugins/${
      isPluginInstalled(plugin) ? "installed" : "browse"
    }/details/${plugin.id}`;

  const handleOpen = (plugin: IPlugin) => {
    setHighlightedId(plugin.id);
    navigate(pathFor(plugin));
  };
  const handleBack = () => navigate(`/app/plugins/${category}`);
  const handleLeftSelect = (plugin: IPlugin) => {
    if (openedId != null && plugin.id !== openedId) handleOpen(plugin);
    else setHighlightedId(plugin.id);
  };

  const handleChanged = (plugin: IPlugin, action: PluginAction) => {
    reload();
    if (action === "update" || openedId !== plugin.id) return;
    navigate(
      `/app/plugins/${action === "install" ? "installed" : "browse"}/details/${
        plugin.id
      }`,
    );
  };
  const actions = usePluginActions({ onChanged: handleChanged });

  const handleRefresh = async () => {
    setRefreshing(true);
    let failed = false;
    try {
      await updatePluginsDBFromPypi();
    } catch {
      failed = true;
      enqueueSnackbar(t("plugins:error.updatePlugins"), { variant: "error" });
    } finally {
      await reload({ quiet: failed });
      setRefreshing(false);
    }
  };

  const clearFilters = () => {
    setSearchQuery("");
    setFilters({});
  };

  const renderMissing = () => (
    <Box sx={{ px: 5, pt: 3, pb: 8 }}>
      <BackCrumb
        onBack={handleBack}
        items={[
          { label: t("common:plugins"), onClick: handleBack },
          { label: `#${segments[2]}` },
        ]}
      />
      {loading ? (
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          <LoadingText>{t("plugins:label.loadingPlugins")}</LoadingText>
        </Typography>
      ) : (
        <Callout
          tone={theme.palette.warning.main}
          Icon={WarningAmberRoundedIcon}
          title={t("plugins:label.pluginNotFound")}
        >
          <Typography
            variant="subtitle2"
            sx={{ mt: 0.5, color: "text.secondary" }}
          >
            {t("plugins:label.pluginNotFoundHelp")}
          </Typography>
          <Box
            component="button"
            type="button"
            onClick={handleBack}
            sx={[dashButtonSx(theme, "secondary"), { mt: 2.5 }]}
          >
            {t("plugins:button.backToPlugins")}
          </Box>
        </Callout>
      )}
    </Box>
  );

  const renderCenter = () => {
    if (openedId != null) {
      return openedPlugin ? (
        <PluginDetailView
          key={openedPlugin.id}
          plugin={openedPlugin}
          onBack={handleBack}
          pending={actions.pending[openedPlugin.id]}
          onAction={actions.ask}
        />
      ) : (
        renderMissing()
      );
    }
    return (
      <PluginsBrowser
        category={category}
        onCategoryChange={(next) => navigate(`/app/plugins/${next}`)}
        plugins={visible(category === "installed" ? installed : available)}
        indexSize={allPlugins.length}
        loading={loading}
        narrowing={narrowing}
        onClearFilters={clearFilters}
        refreshing={refreshing}
        onRefresh={handleRefresh}
        selectedId={highlightedId}
        onSelect={(plugin) => setHighlightedId(plugin.id)}
        onOpen={handleOpen}
        pending={actions.pending}
        onAction={actions.ask}
      />
    );
  };

  return (
    <LayoutProvider value={threePanelLayout}>
      <ModuleContainer>
        <LeftPanel>
          <PluginsLeftBar
            plugins={visible(installed)}
            loading={loading}
            narrowing={narrowing}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            filterGroups={filterGroups}
            filters={filters}
            onFiltersChange={setFilters}
            selectedId={highlightedId ?? openedId}
            onSelect={handleLeftSelect}
            onOpen={handleOpen}
          />
        </LeftPanel>
        <CenterPanel>{renderCenter()}</CenterPanel>
        <RightPanel toggleButtonTop="50%">
          <PluginsRightBar
            plugin={shownPlugin}
            onOpen={
              shownPlugin && shownPlugin.id !== openedId
                ? handleOpen
                : undefined
            }
          />
        </RightPanel>
      </ModuleContainer>
      <PluginActionDialog
        state={actions.dialog}
        onConfirm={actions.confirm}
        onClose={actions.close}
      />
    </LayoutProvider>
  );
}
