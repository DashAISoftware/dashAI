import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ChangeEvent,
} from "react";
import { Box, Divider } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import GroupedCollapsibleList from "../threeSectionLayout/GroupedCollapsibleList";
import LeftBarSearch, {
  countActive,
  type ActiveFilters,
  type FilterGroup,
} from "../threeSectionLayout/LeftBarSearch";
import InfoSessionModal from "./InfoSessionModal";
import ImportGenerativeSessionButton from "./ImportGenerativeSessionButton";
import ExportGenerativeSessionDialog from "./ExportGenerativeSessionDialog";
import { sessionRouteFor } from "./workflowEntryPoints";
import { INFERENCE_WORKFLOW_NAME } from "../../constants/generativeWorkflows";
import {
  useGenerativeSlice,
  type GenerativeSession,
  type SessionId,
} from "./generativeTypes";

type ItemId = string | number;

interface SessionBarProps {
  sessions?: GenerativeSession[];
  selectedSessionId?: SessionId | null;
  handleSessionClick?: (
    id: SessionId,
    taskName: string,
    groupLabel: string,
  ) => void;
  handleSessionDelete?: (id: SessionId) => Promise<unknown> | unknown;
  embedded?: boolean;
  searchQuery?: string;
  title?: string;
  homeRoute?: string;
}

export default function SessionBar({
  sessions: sessionsProp,
  selectedSessionId: selectedSessionIdProp,
  handleSessionClick: handleSessionClickProp,
  handleSessionDelete: handleSessionDeleteProp,
  embedded = false,
  searchQuery: searchQueryProp,
  title,
  homeRoute = "/app/generative",
}: SessionBarProps) {
  const theme = useTheme();
  const navigate = useNavigate();
  const { t } = useTranslation(["generative", "datasets", "common"]);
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
    modelLabel,
  } = useGenerativeSlice();

  const sessions = useMemo(
    () => sessionsProp ?? sessionsCtx ?? [],
    [sessionsProp, sessionsCtx],
  );
  const selectedSessionId = selectedSessionIdProp ?? selectedSessionIdCtx;
  const [searchQuery, setSearchQuery] = useState("");
  const [active, setActive] = useState<ActiveFilters>({});
  const [infoSession, setInfoSession] = useState<GenerativeSession | null>(
    null,
  );
  const [exportSessionId, setExportSessionId] = useState<SessionId | null>(
    null,
  );

  const taskLabels = useMemo(
    () =>
      new Map(
        (tasks ?? []).map((task) => [
          task.name,
          task.display_name || task.name,
        ]),
      ),
    [tasks],
  );
  const workflowLabels = useMemo(
    () =>
      new Map(
        (workflows ?? []).map((workflow) => [
          workflow.name,
          workflow.display_name || workflow.name,
        ]),
      ),
    [workflows],
  );

  const groupLabelFor = useCallback(
    (session: GenerativeSession) => {
      if (session.workflow_name !== INFERENCE_WORKFLOW_NAME) {
        return (
          (session.workflow_name &&
            workflowLabels.get(session.workflow_name)) ||
          t("common:other")
        );
      }
      return taskLabels.get(session.task_name) || t("common:other");
    },
    [workflowLabels, taskLabels, t],
  );

  useEffect(() => {
    const names = [...new Set(sessions.map(groupLabelFor))];
    setOpenSections((previous) => {
      const previousKeys = Object.keys(previous).sort().join(",");
      const nextKeys = names.slice().sort().join(",");
      if (previousKeys === nextKeys) return previous;
      const merged: Record<string, boolean> = {};
      names.forEach((name) => {
        merged[name] = name in previous ? previous[name] : true;
      });
      return merged;
    });
  }, [sessions, groupLabelFor, setOpenSections]);

  const query = (searchQueryProp ?? searchQuery).trim().toLowerCase();
  const narrowing = Boolean(query) || (!embedded && countActive(active) > 0);

  const visibleSessions = useMemo(() => {
    const groupFilter = embedded ? [] : (active.group ?? []);
    const modelFilter = embedded ? [] : (active.model ?? []);
    return sessions.filter(
      (session) =>
        (!query || session.name.toLowerCase().includes(query)) &&
        (groupFilter.length === 0 ||
          groupFilter.includes(groupLabelFor(session))) &&
        (modelFilter.length === 0 ||
          (session.model_name != null &&
            modelFilter.includes(session.model_name))),
    );
  }, [sessions, query, active, embedded, groupLabelFor]);

  const filterGroups: FilterGroup[] = useMemo(() => {
    const groupCounts = new Map<string, number>();
    const modelCounts = new Map<string, number>();
    sessions.forEach((session) => {
      const group = groupLabelFor(session);
      groupCounts.set(group, (groupCounts.get(group) ?? 0) + 1);
      if (session.model_name)
        modelCounts.set(
          session.model_name,
          (modelCounts.get(session.model_name) ?? 0) + 1,
        );
    });
    return [
      {
        key: "group",
        label: t("generative:filter.group"),
        options: [...groupCounts.entries()]
          .sort(([a], [b]) => a.localeCompare(b))
          .map(([value, count]) => ({ value, label: value, count })),
      },
      {
        key: "model",
        label: t("generative:filter.model"),
        options: [...modelCounts.entries()]
          .map(([value, count]) => ({
            value,
            label: modelLabel(value),
            count,
          }))
          .sort((a, b) => a.label.localeCompare(b.label)),
      },
    ];
  }, [sessions, groupLabelFor, modelLabel, t]);

  const groupedSessions = useMemo(() => {
    const grouped: Record<string, GenerativeSession[]> = {};
    visibleSessions.forEach((session) => {
      const name = groupLabelFor(session);
      (grouped[name] ??= []).push(session);
    });
    return Object.fromEntries(
      Object.keys(grouped)
        .sort()
        .map((name) => [name, grouped[name]]),
    );
  }, [visibleSessions, groupLabelFor]);

  const handleSessionClick = (id: ItemId) => {
    const session = sessions.find((item) => item.id === id);
    if (!session) return;
    if (handleSessionClickProp) {
      handleSessionClickProp(
        session.id,
        session.task_name,
        groupLabelFor(session),
      );
      return;
    }
    navigate(sessionRouteFor(session.workflow_name, session.id));
  };

  const handleSessionDelete = async (id: ItemId) => {
    const sessionId = Number(id);
    if (handleSessionDeleteProp) {
      await handleSessionDeleteProp(sessionId);
      return;
    }
    const wasSelected = sessionId === selectedSessionId;
    const ok = await deleteSessionById(sessionId);
    if (ok && wasSelected) navigate(homeRoute);
  };

  const handleBulkDelete = async (ids: ItemId[]) => {
    const sessionIds = ids.map(Number);
    const wasSelected =
      selectedSessionId != null && sessionIds.includes(selectedSessionId);
    const ok = await deleteSessionsByIds(sessionIds);
    if (ok && wasSelected) navigate(homeRoute);
    return ok;
  };

  const Root = embedded ? Box : SideBar;
  const rootSx = embedded
    ? {
        display: "flex",
        flexDirection: "column",
        flex: 1,
        minHeight: 0,
        width: "100%",
      }
    : undefined;

  return (
    <Root sx={rootSx}>
      {!embedded && (
        <>
          <LeftBarSearch
            placeholder={t("generative:label.searchSessions")}
            value={searchQuery}
            onChange={(event: ChangeEvent<HTMLInputElement>) =>
              setSearchQuery(event.target.value)
            }
            groups={filterGroups}
            active={active}
            onActiveChange={setActive}
          />
          <Divider sx={{ mx: 3, borderColor: "divider" }} />
        </>
      )}
      <Box
        sx={{ display: "flex", flexDirection: "column", flex: 1, minHeight: 0 }}
      >
        <GroupedCollapsibleList<GenerativeSession>
          groups={groupedSessions}
          selectedItemId={selectedSessionId}
          onItemClick={handleSessionClick}
          onItemDelete={handleSessionDelete}
          onItemEdit={(id, name) => editSession(Number(id), name)}
          onItemInfo={(id) =>
            setInfoSession(sessions.find((item) => item.id === id) ?? null)
          }
          onItemExport={(id) => setExportSessionId(Number(id))}
          headerActions={
            <ImportGenerativeSessionButton onImported={fetchSessions} />
          }
          title={title ?? t("common:sessions")}
          tone={theme.palette.primary.main}
          openGroups={openSections}
          onOpenGroupsChange={setOpenSections}
          forceOpen={narrowing}
          getItemDescription={(session) => modelLabel(session.model_name)}
          getDeleteConfirmationContent={(session) =>
            t("generative:label.confirmDeleteSession", { name: session.name })
          }
          onBulkDelete={handleBulkDelete}
          selectItemsTooltip={t("generative:label.selectSessionsToDelete")}
          getBulkDeleteConfirmationContent={(count) =>
            t("generative:label.confirmBulkDeleteSessions", { count })
          }
          emptyText={narrowing ? t("datasets:label.noMatches") : undefined}
        />
      </Box>

      <ExportGenerativeSessionDialog
        open={exportSessionId != null}
        sessionId={exportSessionId}
        onClose={() => setExportSessionId(null)}
      />
      {infoSession && (
        <InfoSessionModal
          sessionData={infoSession}
          open
          onClose={() => setInfoSession(null)}
        />
      )}
    </Root>
  );
}
