import { useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import ModuleContainer from "../../components/layout/ModuleContainer";
import LeftPanel from "../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../components/threeSectionLayout/panels/RightPanel";
import { ThreePanelLayoutContext } from "../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import { useThreePanelLayout } from "../../hooks/useThreePanelsLayout";
import { PluginStatus } from "../../types/plugin";
import usePluginsTab from "./hooks/usePluginsTab";
import PluginsLeftBar from "./components/PluginsLeftBar";
import PluginsRightBar from "./components/PluginsRightBar";
import PluginsTab from "./components/PluginsTab";
import PluginDetailView from "./components/PluginDetailView";

const matchesQuery = (plugin, query) =>
  plugin.name
    .toLowerCase()
    .replace(/-/g, " ")
    .includes(query.toLowerCase().replace(/-/g, " "));

function PluginsPage() {
  const threePanelLayout = useThreePanelLayout({ storageKey: "plugins" });
  const navigate = useNavigate();
  const segments = (useParams()["*"] ?? "").split("/").filter(Boolean);
  const category = segments[0] === "installed" ? "installed" : "browse";
  const id = segments[1] === "details" ? segments[2] : undefined;
  const [refreshPluginsFlag, setRefreshPluginsFlag] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [highlightedId, setHighlightedId] = useState(null);

  const { tabs, pluginTags, loading, tabValue } = usePluginsTab({
    refreshPluginsFlag,
    setRefreshPluginsFlag,
  });

  const installed = tabs[1].plugins;
  const available = tabs[0].plugins;
  const allPlugins = useMemo(
    () => [...installed, ...available],
    [installed, available],
  );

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
  const handleChanged = (plugin, nowInstalled) => {
    setRefreshPluginsFlag(true);
    navigate(
      `/app/plugins/${nowInstalled ? "installed" : "browse"}/details/${
        plugin.id
      }`,
    );
  };

  return (
    <ThreePanelLayoutContext.Provider value={threePanelLayout}>
      <ModuleContainer>
        <LeftPanel>
          <PluginsLeftBar
            installed={installed.filter((p) => matchesQuery(p, searchQuery))}
            loading={loading}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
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
              onChanged={handleChanged}
            />
          ) : (
            <PluginsTab
              tabs={tabs}
              pluginTags={pluginTags}
              loading={loading}
              tabValue={tabValue}
              searchQuery={searchQuery}
              refreshPluginsFlag={refreshPluginsFlag}
              setRefreshPluginsFlag={setRefreshPluginsFlag}
              selectedId={highlightedId}
              onSelect={handleHighlight}
              onOpen={handleOpen}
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
    </ThreePanelLayoutContext.Provider>
  );
}

export default PluginsPage;
