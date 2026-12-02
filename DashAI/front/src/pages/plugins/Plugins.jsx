import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import ModuleContainer from "../../components/layout/ModuleContainer";
import LeftPanel from "../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../components/threeSectionLayout/panels/RightPanel";
import { ThreePanelLayoutContext } from "../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import { useThreePanelLayout } from "../../hooks/useThreePanelsLayout";
import { PluginStatus } from "../../types/plugin";
import usePluginsTab from "./hooks/usePluginsTab";
import PluginsLeftBar, { SEARCH_THRESHOLD } from "./components/PluginsLeftBar";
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

  const { tabs, pluginTags, loading, tabValue } = usePluginsTab({
    refreshPluginsFlag,
    setRefreshPluginsFlag,
  });

  const installed = tabs[1].plugins;
  const available = tabs[0].plugins;
  const totalCount = installed.length + available.length;

  useEffect(() => {
    if (totalCount <= SEARCH_THRESHOLD) setSearchQuery("");
  }, [totalCount]);

  const selectedId = id != null ? Number(id) : null;
  const selectedPlugin = useMemo(
    () =>
      selectedId == null
        ? null
        : ([...installed, ...available].find(
            (plugin) => plugin.id === selectedId,
          ) ?? null),
    [installed, available, selectedId],
  );

  const pathFor = (plugin) =>
    `/app/plugins/${
      plugin.status === PluginStatus.INSTALLED ? "installed" : "browse"
    }/details/${plugin.id}`;

  const handleSelect = (plugin) => navigate(pathFor(plugin));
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
            available={available.filter((p) => matchesQuery(p, searchQuery))}
            totalCount={totalCount}
            loading={loading}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            selectedId={selectedId}
            onSelect={handleSelect}
            onBack={handleBack}
          />
        </LeftPanel>
        <CenterPanel>
          {selectedPlugin ? (
            <PluginDetailView
              key={selectedPlugin.id}
              plugin={selectedPlugin}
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
            />
          )}
        </CenterPanel>
        <RightPanel toggleButtonTop="50%">
          <PluginsRightBar plugin={selectedPlugin} />
        </RightPanel>
      </ModuleContainer>
    </ThreePanelLayoutContext.Provider>
  );
}

export default PluginsPage;
