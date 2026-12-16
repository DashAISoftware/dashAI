import { Box, Divider } from "@mui/material";
import { useNavigate } from "react-router-dom";
import FolderIcon from "@mui/icons-material/Folder";
import SearchBar from "../threeSectionLayout/SearchBar";
import { useCallback, useEffect, useMemo, useState } from "react";
import InfoSessionModal from "./InfoSessionModal";
import GroupedCollapsibleList from "../threeSectionLayout/GroupedCollapsibleList";
import Footer from "../threeSectionLayout/Footer";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import GenerativeHubHeader from "./GenerativeHubHeader";
import { useTranslation } from "react-i18next";
import { useGenerative } from "./GenerativeContext";
import { sessionRouteFor } from "./workflowEntryPoints";
import { INFERENCE_WORKFLOW_NAME } from "../../constants/generativeWorkflows";
import ImportGenerativeSessionButton from "./ImportGenerativeSessionButton";
import ExportGenerativeSessionDialog from "./ExportGenerativeSessionDialog";

/**
 * The generative module's session list.
 *
 * @param {object} props
 * @param {Function} [props.onToggle] - Collapses the panel.
 * @param {Array} [props.sessions] - Overrides the sessions from context.
 * @param {number} [props.selectedSessionId] - Overrides the current selection.
 * @param {Function} [props.handleSessionClick] - Overrides click behaviour.
 * @param {Function} [props.handleNewSessionButton] - Overrides the new-session action.
 * @param {Function} [props.handleSessionDelete] - Overrides delete behaviour.
 * @param {boolean} [props.showSearch=true] - Whether to show the search field.
 * @param {string} [props.searchQuery] - Filters the sessions from outside, for
 *   a view that draws one search field above several lists.
 * @param {boolean} [props.showHeader=true] - Whether to render the hub header.
 *   A view that already puts the header above its own layout turns this off, so
 *   the row is not repeated part-way down the panel.
 * @param {string} [props.title] - Heading for the list. Defaults to the module
 *   name; a view scoped to one task passes that task's display name.
 * @returns {JSX.Element} The session sidebar.
 */
export default function SessionBar({
  onToggle,
  sessions: sessionsProp,
  selectedSessionId: selectedSessionIdProp,
  handleSessionClick: handleSessionClickProp,
  handleNewSessionButton: handleNewSessionButtonProp,
  handleSessionDelete: handleSessionDeleteProp,
  showSearch = true,
  searchQuery: searchQueryProp,
  showHeader = true,
  title,
}) {
  const navigate = useNavigate();
  const {
    tasks,
    workflows,
    sessions: sessionsCtx,
    selectedSessionId: selectedSessionIdCtx,
    deleteSessionById,
    deleteSessionsByIds,
    editSession,
    fetchSessions,
    openSections,
    setOpenSections,
  } = useGenerative();

  const sessions = sessionsProp ?? sessionsCtx ?? [];
  const selectedSessionId = selectedSessionIdProp ?? selectedSessionIdCtx;
  const [searchQuery, setSearchQuery] = useState("");
  const [filteredSessions, setFilteredSessions] = useState(sessions);
  const [selectedInfoSession, setSelectedInfoSession] = useState(null);
  const { t } = useTranslation(["generative", "common"]);
  const [exportSessionId, setExportSessionId] = useState(null);

  const SEARCH_THRESHOLD = 10;

  useEffect(() => {
    if (sessions.length <= SEARCH_THRESHOLD) setSearchQuery("");
  }, [sessions.length]);

  // Create a map of task_name to display_name for quick lookup
  const taskDisplayNameMap = useMemo(
    () =>
      tasks?.reduce((map, task) => {
        map[task.name] = task.display_name;
        return map;
      }, {}) || {},
    [tasks],
  );

  const workflowsByName = useMemo(
    () =>
      (workflows ?? []).reduce((map, workflow) => {
        map[workflow.name] = workflow;
        return map;
      }, {}),
    [workflows],
  );

  const groupLabelFor = useCallback(
    (session) => {
      if (session.workflow_name !== INFERENCE_WORKFLOW_NAME) {
        const workflow = workflowsByName[session.workflow_name];
        return workflow?.display_name || t("common:other");
      }
      return taskDisplayNameMap[session.task_name] || t("common:other");
    },
    [workflowsByName, taskDisplayNameMap, t],
  );

  useEffect(() => {
    // Initialize all sections as closed based on unique task display names
    const uniqueDisplayNames = [...new Set(sessions.map(groupLabelFor))];
    setOpenSections((prev) => {
      const prevKeys = Object.keys(prev).sort().join(",");
      const newKeys = uniqueDisplayNames.slice().sort().join(",");
      if (prevKeys === newKeys) return prev;
      // Preserve existing open/close state; initialize new keys as open, so
      // every group's sessions, the shared ones and a workflow's own such as
      // RAG, are visible on arrival rather than behind a closed header.
      const merged = {};
      uniqueDisplayNames.forEach((displayName) => {
        merged[displayName] = displayName in prev ? prev[displayName] : true;
      });
      return merged;
    });
  }, [sessions, groupLabelFor]);

  const activeQuery = searchQueryProp ?? searchQuery;

  useEffect(() => {
    if (activeQuery.trim() === "") {
      setFilteredSessions(sessions);
    } else {
      const filtered = sessions.filter((session) =>
        session.name.toLowerCase().includes(activeQuery.toLowerCase()),
      );
      setFilteredSessions(filtered);
    }
  }, [activeQuery, sessions]);

  const handleSearchChange = (e) => {
    setSearchQuery(e.target.value);
  };

  const handleSessionInfo = (id) => {
    // Find the session with the matching id
    const session = sessions.find((session) => session.id === id);
    if (session) {
      setSelectedInfoSession(session);
    }
  };

  const handleNewSessionButton = () => {
    if (handleNewSessionButtonProp) {
      handleNewSessionButtonProp();
      return;
    }
    navigate("/app/generative");
  };

  const handleSessionClick = (sessionId) => {
    const session = sessions.find((s) => s.id === sessionId);
    if (!session) return;

    if (handleSessionClickProp) {
      handleSessionClickProp(
        sessionId,
        session.task_name,
        groupLabelFor(session),
      );
      return;
    }

    navigate(sessionRouteFor(session.workflow_name, sessionId));
  };

  const handleSessionDelete = async (id) => {
    if (handleSessionDeleteProp) {
      await handleSessionDeleteProp(id);
      return;
    }
    const wasSelected = id === selectedSessionId;
    const ok = await deleteSessionById(id);
    if (ok && wasSelected) {
      navigate("/app/generative");
    }
  };

  const getSessionDeleteConfirmationContent = (session) =>
    t(
      "generative:label.confirmDeleteSession",
      'Are you sure you want to delete the session "{{name}}"? This action cannot be undone.',
      { name: session.name },
    );

  const getSessionBulkDeleteConfirmationContent = (count) =>
    t("generative:label.confirmBulkDeleteSessions", {
      count,
      defaultValue:
        "Are you sure you want to delete the {{count}} selected sessions? This action cannot be undone.",
    });

  const handleBulkSessionDelete = async (ids) => {
    const idSet = new Set(ids);
    const wasSelected = idSet.has(selectedSessionId);
    const ok = await deleteSessionsByIds(ids);
    if (ok && wasSelected) {
      navigate("/app/generative");
    }
    return ok;
  };

  // Group sessions by task display_name, sorted to maintain a consistent order.
  // Memoized so the object identity stays stable across renders that don't
  // change the underlying data — GroupedCollapsibleList uses `groups` as an
  // effect dependency, so a fresh literal every render would re-run it.
  const sortedGroupedSessions = useMemo(() => {
    const groupedSessions = filteredSessions?.reduce((groups, session) => {
      const displayName = groupLabelFor(session);

      if (!groups[displayName]) {
        groups[displayName] = [];
      }
      groups[displayName].push(session);
      return groups;
    }, {});

    return groupedSessions
      ? Object.keys(groupedSessions)
          .sort()
          .reduce((sorted, key) => {
            sorted[key] = groupedSessions[key];
            return sorted;
          }, {})
      : {};
  }, [filteredSessions, groupLabelFor]);

  return (
    <SideBar>
      <Box
        display="flex"
        flexDirection="column"
        flex={1}
        justifyContent={"flex-start"}
        minHeight={0}
      >
        {showHeader && (
          <GenerativeHubHeader
            showHubButton={Boolean(selectedSessionId)}
            onHubClick={handleNewSessionButton}
          />
        )}

        {/* Search Bar */}
        {showSearch && sessions.length > SEARCH_THRESHOLD && (
          <Box px={4} pb={4} flex={"0 0 auto"}>
            <SearchBar
              placeholder={t("generative:label.searchSessions")}
              value={searchQuery}
              onChange={handleSearchChange}
            />
          </Box>
        )}

        <Divider sx={{ width: "90%", bgcolor: "divider", mx: "auto" }} />

        {/* Sessions */}
        <GroupedCollapsibleList
          groups={sortedGroupedSessions}
          selectedItemId={selectedSessionId}
          onItemClick={handleSessionClick}
          onItemDelete={handleSessionDelete}
          onItemEdit={editSession}
          onItemInfo={handleSessionInfo}
          onItemExport={setExportSessionId}
          headerActions={
            <ImportGenerativeSessionButton onImported={fetchSessions} />
          }
          title={title ?? t("common:generative")}
          Icon={FolderIcon}
          openGroups={openSections}
          onOpenGroupsChange={setOpenSections}
          getItemDescription={(session) => session.model_name}
          getDeleteConfirmationContent={getSessionDeleteConfirmationContent}
          onBulkDelete={handleBulkSessionDelete}
          selectItemsTooltip={t(
            "generative:label.selectSessionsToDelete",
            "Select sessions to delete",
          )}
          getBulkDeleteConfirmationContent={
            getSessionBulkDeleteConfirmationContent
          }
        />
      </Box>

      {/* Footer */}
      <Footer />
      <ExportGenerativeSessionDialog
        open={exportSessionId != null}
        sessionId={exportSessionId}
        onClose={() => setExportSessionId(null)}
      />
      {/* Session Info Modal */}
      {selectedInfoSession && (
        <InfoSessionModal
          sessionData={selectedInfoSession}
          open={!!selectedInfoSession}
          onClose={() => setSelectedInfoSession(null)}
        />
      )}
    </SideBar>
  );
}
