import { useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import ModuleContainer from "../../components/layout/ModuleContainer";
import LeftPanel from "../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../components/threeSectionLayout/panels/RightPanel";
import { ThreePanelLayoutContext } from "../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import { useThreePanelLayout } from "../../hooks/useThreePanelsLayout";
import { PluginStatus } from "../../types/plugin";
import { updatePluginsDBFromPypi } from "../../api/plugins";
import usePluginsTab from "./hooks/usePluginsTab";
import PluginsLeftBar from "./components/PluginsLeftBar";
import PluginsRightBar from "./components/PluginsRightBar";
import PluginsBrowser from "./components/PluginsBrowser";
import PluginDetailView from "./components/PluginDetailView";
import PluginActionDialog from "./components/PluginActionDialog";
import usePluginActions from "./hooks/usePluginActions";
import {
  TAG_FILTER,
  VERIFIED_FILTER,
  pluginMatches,
  pluginTagNames,
} from "./pluginUtils";

function PluginsPage() {
  const threePanelLayout = useThreePanelLayout({ storageKey: "plugins" });
  const navigate = useNavigate();
  const segments = (useParams()["*"] ?? "").split("/").filter(Boolean);
  const category = segments[0] === "installed" ? "installed" : "browse";
  const id = segments[1] === "details" ? segments[2] : undefined;
  const [refreshPluginsFlag, setRefreshPluginsFlag] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [filters, setFilters] = useState({});
  const [highlightedId, setHighlightedId] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const { t } = useTranslation(["plugins", "common"]);
  const { enqueueSnackbar } = useSnackbar();

  const { tabs, loading } = usePluginsTab({
    refreshPluginsFlag,
    setRefreshPluginsFlag,
  });

  const installed = tabs[1].plugins;
  const available = tabs[0].plugins;
  const allPlugins = useMemo(
    () => [...installed, ...available],
    [installed, available],
  );

  const narrowing =
    Boolean(searchQuery.trim()) ||
    Object.values(filters).some((values) => values.length > 0);
  const visibleInstalled = installed.filter((plugin) =>
    pluginMatches(plugin, searchQuery, filters),
  );
  const visibleAvailable = available.filter((plugin) =>
    pluginMatches(plugin, searchQuery, filters),
  );

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await updatePluginsDBFromPypi();
    } catch (error) {
      enqueueSnackbar(t("plugins:error.updatePlugins"), { variant: "error" });
    } finally {
      setRefreshing(false);
      setRefreshPluginsFlag(true);
    }
  };
  const clearFilters = () => {
    setSearchQuery("");
    setFilters({});
  };

  const filterGroups = useMemo(() => {
    const counts = new Map();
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

  const openedId = id != null ? Number(id) : null;
  const openedPlugin = useMemo(
    () =>
      openedId == null
        ? null
        : (allPlugins.find((plugin) => plugin.id === openedId) ?? null),
    [allPlugins, openedId],
  );
  const highlightedPlugin = useMemo(
    () =>
      highlightedId == null
        ? null
        : (allPlugins.find((plugin) => plugin.id === highlightedId) ?? null),
    [allPlugins, highlightedId],
  );

  const pathFor = (plugin) =>
    `/app/plugins/${
      plugin.status === PluginStatus.INSTALLED ? "installed" : "browse"
    }/details/${plugin.id}`;

  const handleHighlight = (plugin) => setHighlightedId(plugin.id);
  const handleOpen = (plugin) => {
    setHighlightedId(plugin.id);
    navigate(pathFor(plugin));
  };
  const handleBack = () => navigate(`/app/plugins/${category}`);
  const handleChanged = (plugin, action) => {
    setRefreshPluginsFlag(true);
    if (action === "update" || openedId !== plugin.id) return;
    navigate(
      `/app/plugins/${action === "install" ? "installed" : "browse"}/details/${
        plugin.id
      }`,
    );
  };
  const actions = usePluginActions({ onChanged: handleChanged });

  return (
    <ThreePanelLayoutContext.Provider value={threePanelLayout}>
      <ModuleContainer sheets>
        <LeftPanel>
          <PluginsLeftBar
            plugins={visibleInstalled}
            loading={loading}
            narrowing={narrowing}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            filterGroups={filterGroups}
            filters={filters}
            onFiltersChange={setFilters}
            selectedId={openedId}
            onSelect={handleOpen}
          />
        </LeftPanel>
        <CenterPanel>
          {openedPlugin ? (
            <PluginDetailView
              key={openedPlugin.id}
              plugin={openedPlugin}
              onBack={handleBack}
              pending={actions.pending[openedPlugin.id]}
              onAction={actions.ask}
            />
          ) : (
            <PluginsBrowser
              category={category}
              onCategoryChange={(next) => navigate(`/app/plugins/${next}`)}
              plugins={
                category === "installed" ? visibleInstalled : visibleAvailable
              }
              indexSize={allPlugins.length}
              loading={loading}
              narrowing={narrowing}
              onClearFilters={clearFilters}
              refreshing={refreshing}
              onRefresh={handleRefresh}
              selectedId={highlightedId}
              onSelect={handleHighlight}
              onOpen={handleOpen}
              pending={actions.pending}
              onAction={actions.ask}
            />
          )}
        </CenterPanel>
        <RightPanel toggleButtonTop="50%">
          <PluginsRightBar
            plugin={openedPlugin ?? highlightedPlugin}
            onOpen={openedPlugin ? undefined : handleOpen}
          />
        </RightPanel>
      </ModuleContainer>
      <PluginActionDialog
        state={actions.dialog}
        onConfirm={actions.confirm}
        onClose={actions.close}
      />
    </ThreePanelLayoutContext.Provider>
  );
}

export default PluginsPage;
