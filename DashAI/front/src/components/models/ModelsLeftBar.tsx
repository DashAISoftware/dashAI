import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ChangeEvent,
  type ComponentType,
} from "react";
import { useNavigate } from "react-router-dom";
import { Box, Divider } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import DatasetFolderList from "../threeSectionLayout/DatasetFolderList";
import GroupedCollapsibleList from "../threeSectionLayout/GroupedCollapsibleList";
import LeftBarSearch, {
  countActive,
  isShown,
  type ActiveFilters,
  type FilterGroup,
} from "../threeSectionLayout/LeftBarSearch";
import InfoSessionModalView from "./InfoSessionModal";
import ExportSessionDialogView from "./ExportSessionDialog";
import ImportSessionButtonView from "./ImportSessionButton";
import { useModels } from "./ModelsContext";
import { TASK_KEYS } from "../notebooks/dataTypes/dataModule";
import {
  taskDisplayName,
  type ModelSession,
  type ModelTask,
  type ModelsDataset,
} from "./modelsTypes";

type ItemId = string | number;
type OpenMap = Record<string, boolean>;
type OpenFolders = Record<string, boolean>;

interface FolderInfo {
  id: number;
  name: string;
}

interface LeftBarContext {
  datasets: ModelsDataset[];
  sessions: ModelSession[];
  tasks: ModelTask[];
  folders: FolderInfo[];
  selectedDatasetId: number | null;
  selectedSessionId: number | null;
  openSections: OpenMap;
  setOpenSections: (
    updater: OpenMap | ((previous: OpenMap) => OpenMap),
  ) => void;
  openFolderIds: OpenFolders;
  setOpenFolderIds: (updater: (previous: OpenFolders) => OpenFolders) => void;
  deleteSessionById: (id: ItemId) => Promise<boolean>;
  deleteSessionsByIds: (ids: ItemId[]) => Promise<boolean>;
  editSession: (id: ItemId, name: string) => Promise<unknown>;
  replaceDatasets: (
    updater: (previous: ModelsDataset[]) => ModelsDataset[],
  ) => void;
  setSessions: (updater: (previous: ModelSession[]) => ModelSession[]) => void;
  deleteDataset: (id: ItemId) => void;
  deleteDatasetsByIds: (ids: ItemId[]) => Promise<boolean>;
  editDataset: (id: ItemId, name: string) => Promise<unknown>;
  createFolder: (name: string) => Promise<unknown>;
  renameFolder: (id: number, name: string) => Promise<unknown>;
  deleteFolderById: (id: number) => void;
  moveDatasetToFolder: (id: ItemId, folderId: number | null) => void;
  fetchSessions: () => Promise<unknown>;
  fetchDatasets: () => Promise<unknown>;
}

const InfoSessionModal = InfoSessionModalView as unknown as ComponentType<{
  sessionData: ModelSession;
  datasets: ModelsDataset[];
  tasks: ModelTask[];
  open: boolean;
  onClose: () => void;
}>;

const ExportSessionDialog =
  ExportSessionDialogView as unknown as ComponentType<{
    open: boolean;
    sessionId: ItemId | null;
    onClose: () => void;
  }>;

const ImportSessionButton =
  ImportSessionButtonView as unknown as ComponentType<{
    onImported?: () => Promise<unknown> | unknown;
  }>;

const DATASET_KIND = "dataset";
const SESSION_KIND = "session";

export default function ModelsLeftBar() {
  const theme = useTheme();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation(["models", "datasets", "common"]);
  const ctx = useModels() as unknown as LeftBarContext;
  const {
    datasets,
    sessions,
    tasks,
    folders,
    selectedDatasetId,
    selectedSessionId,
    openSections,
    setOpenSections,
    openFolderIds,
    setOpenFolderIds,
  } = ctx;

  const [searchQuery, setSearchQuery] = useState("");
  const [active, setActive] = useState<ActiveFilters>({});
  const [infoSession, setInfoSession] = useState<ModelSession | null>(null);
  const [exportSessionId, setExportSessionId] = useState<ItemId | null>(null);
  const numbers = useMemo(
    () => new Intl.NumberFormat(i18n.language),
    [i18n.language],
  );

  const taskByName = useMemo(
    () => new Map(tasks.map((task) => [task.name, task])),
    [tasks],
  );
  const groupName = useCallback(
    (taskName?: string | null) =>
      taskName
        ? taskDisplayName(taskByName.get(taskName), taskName)
        : t("common:other"),
    [taskByName, t],
  );
  const datasetTaskName = useCallback(
    (dataset: ModelsDataset) =>
      dataset.task
        ? tasks.find((task) => taskDisplayName(task) === dataset.task)?.name
        : undefined,
    [tasks],
  );

  const query = searchQuery.trim().toLowerCase();
  const matchesQuery = (name?: string | null) =>
    !query || (name ?? "").toLowerCase().includes(query);
  const taskFilter = active.task ?? [];
  const taskMatches = (taskName?: string | null) =>
    taskFilter.length === 0 ||
    (taskName ? taskFilter.includes(taskName) : false);
  const narrowing = Boolean(query) || countActive(active) > 0;

  const showDatasets = isShown(active, "show", DATASET_KIND);
  const showSessions = isShown(active, "show", SESSION_KIND);

  const visibleDatasets = datasets.filter(
    (dataset) =>
      matchesQuery(dataset.name) && taskMatches(datasetTaskName(dataset)),
  );
  const visibleSessions = sessions.filter(
    (session) => matchesQuery(session.name) && taskMatches(session.task_name),
  );
  const visibleFolders = folders.filter(
    (folder) =>
      !narrowing ||
      visibleDatasets.some((dataset) => dataset.folder_id === folder.id),
  );

  const filterTasks = tasks.filter(
    (task) =>
      sessions.some((session) => session.task_name === task.name) ||
      datasets.some((dataset) => datasetTaskName(dataset) === task.name),
  );

  const filterGroups: FilterGroup[] = [
    {
      key: "show",
      label: t("common:filterShow"),
      options: [
        {
          value: DATASET_KIND,
          label: t("common:datasets"),
          count: datasets.length,
        },
        {
          value: SESSION_KIND,
          label: t("common:sessions"),
          count: sessions.length,
        },
      ],
    },
    {
      key: "task",
      label: t("common:filterTask"),
      options: filterTasks.map((task) => ({
        value: task.name,
        label: taskDisplayName(task),
        count:
          sessions.filter((session) => session.task_name === task.name).length +
          datasets.filter((dataset) => datasetTaskName(dataset) === task.name)
            .length,
      })),
    },
  ];

  const groupedSessions = useMemo(() => {
    const grouped: Record<string, ModelSession[]> = {};
    visibleSessions.forEach((session) => {
      const name = groupName(session.task_name);
      (grouped[name] ??= []).push(session);
    });
    return Object.fromEntries(
      Object.keys(grouped)
        .sort()
        .map((name) => [name, grouped[name]]),
    );
  }, [visibleSessions, groupName]);

  useEffect(() => {
    const names = [
      ...new Set(sessions.map((session) => groupName(session.task_name))),
    ];
    setOpenSections((previous) => {
      const previousKeys = Object.keys(previous).sort().join(",");
      const nextKeys = names.slice().sort().join(",");
      if (previousKeys === nextKeys) return previous;
      const merged: OpenMap = {};
      names.forEach((name) => {
        merged[name] = name in previous ? previous[name] : false;
      });
      return merged;
    });
  }, [sessions, groupName, setOpenSections]);

  const taskLabel = (task: string) =>
    TASK_KEYS[task] ? t(`datasets:task.${TASK_KEYS[task]}`) : task;

  const datasetDescription = (dataset: ModelsDataset) => {
    const size =
      dataset.total_rows != null && dataset.total_columns != null
        ? t("datasets:label.rowsColumns", {
            rows: numbers.format(dataset.total_rows),
            columns: numbers.format(dataset.total_columns),
          })
        : "";
    return [dataset.task ? taskLabel(dataset.task) : "", size]
      .filter(Boolean)
      .join(", ");
  };

  const sessionDescription = (session: ModelSession) => {
    if (session.dataset_id && datasets.length > 0) {
      const source = datasets.find(
        (dataset) => dataset.id === session.dataset_id,
      );
      return source?.name
        ? t("models:label.sessionFromDataset", { name: source.name })
        : t("models:label.noDataset");
    }
    return session.description || "";
  };

  const onSessionDelete = async (id: ItemId) => {
    const success = await ctx.deleteSessionById(id);
    if (success && id === selectedSessionId) navigate("/app/models");
  };

  const onDatasetDelete = (id: ItemId) => {
    if (id === selectedDatasetId) navigate("/app/models");
    ctx.replaceDatasets((previous) =>
      previous.filter((dataset) => dataset.id !== id),
    );
    ctx.setSessions((previous) => {
      if (
        selectedSessionId &&
        previous.some(
          (session) =>
            session.id === selectedSessionId && session.dataset_id === id,
        )
      )
        navigate("/app/models");
      return previous.filter((session) => session.dataset_id !== id);
    });
    ctx.deleteDataset(id);
  };

  const onBulkDatasetDelete = async (ids: ItemId[]) => {
    const idSet = new Set(ids);
    const success = await ctx.deleteDatasetsByIds(ids);
    if (!success) return false;
    const sessionAffected =
      selectedSessionId != null &&
      sessions.some(
        (session) =>
          session.id === selectedSessionId &&
          session.dataset_id != null &&
          idSet.has(session.dataset_id),
      );
    ctx.setSessions((previous) =>
      previous.filter(
        (session) =>
          session.dataset_id == null || !idSet.has(session.dataset_id),
      ),
    );
    if (
      (selectedDatasetId != null && idSet.has(selectedDatasetId)) ||
      sessionAffected
    )
      navigate("/app/models");
    return true;
  };

  const onBulkSessionDelete = async (ids: ItemId[]) => {
    const success = await ctx.deleteSessionsByIds(ids);
    if (!success) return false;
    if (selectedSessionId != null && ids.includes(selectedSessionId))
      navigate("/app/models");
    return true;
  };

  const datasetTone = theme.palette.accent.amber;

  return (
    <SideBar>
      <LeftBarSearch
        placeholder={t("models:label.searchDatasetsSessions")}
        value={searchQuery}
        onChange={(event: ChangeEvent<HTMLInputElement>) =>
          setSearchQuery(event.target.value)
        }
        groups={filterGroups}
        active={active}
        onActiveChange={setActive}
      />
      <Divider sx={{ mx: 3, borderColor: "divider" }} />
      <Box
        sx={{ display: "flex", flexDirection: "column", flex: 1, minHeight: 0 }}
      >
        {showDatasets && (
          <DatasetFolderList<ModelsDataset & { id: ItemId }>
            datasets={visibleDatasets}
            folders={visibleFolders}
            openFolderIds={openFolderIds}
            setOpenFolderIds={setOpenFolderIds}
            selectedItemId={selectedDatasetId}
            onItemClick={(id) => navigate(`/app/models/datasets/${id}`)}
            onItemDelete={onDatasetDelete}
            onItemEdit={(id, name) => ctx.editDataset(id, name)}
            onBulkDelete={onBulkDatasetDelete}
            onMoveDataset={(id, folderId) =>
              ctx.moveDatasetToFolder(id, folderId)
            }
            onCreateFolder={ctx.createFolder}
            onRenameFolder={ctx.renameFolder}
            onDeleteFolder={ctx.deleteFolderById}
            title={t("datasets:label.availableData")}
            tone={datasetTone}
            emptyText={narrowing ? t("datasets:label.noMatches") : undefined}
            getItemDescription={datasetDescription}
            getDeleteConfirmationContent={(dataset) =>
              t("datasets:label.confirmDeleteDataset", { name: dataset.name })
            }
            getDeleteConfirmationWarning={() =>
              t("datasets:label.confirmDeleteDatasetLinkedWarning")
            }
          />
        )}

        {showDatasets && showSessions && (
          <Divider sx={{ mx: 3, borderColor: "divider" }} />
        )}

        {showSessions && (
          <Box
            sx={{
              flex: showDatasets ? "0 1 auto" : 1,
              maxHeight: showDatasets ? "50%" : "none",
              minHeight: 0,
              display: "flex",
              flexDirection: "column",
            }}
          >
            <GroupedCollapsibleList<ModelSession>
              groups={groupedSessions}
              selectedItemId={selectedSessionId}
              onItemClick={(id) => navigate(`/app/models/sessions/${id}`)}
              onItemDelete={onSessionDelete}
              onItemEdit={(id, name) => ctx.editSession(id, name)}
              onItemInfo={(id) =>
                setInfoSession(
                  sessions.find((session) => session.id === id) ?? null,
                )
              }
              onItemExport={setExportSessionId}
              headerActions={
                <ImportSessionButton
                  onImported={() =>
                    Promise.all([ctx.fetchSessions(), ctx.fetchDatasets()])
                  }
                />
              }
              title={t("common:sessions")}
              tone={theme.palette.primary.main}
              getItemDescription={sessionDescription}
              getDeleteConfirmationContent={(session) =>
                t("models:label.confirmDeleteSession", { name: session.name })
              }
              openGroups={openSections}
              onOpenGroupsChange={setOpenSections}
              forceOpen={narrowing}
              onBulkDelete={onBulkSessionDelete}
              selectItemsTooltip={t("models:label.selectSessionsToDelete")}
              getBulkDeleteConfirmationContent={(count) =>
                t("models:label.confirmBulkDeleteSessions", { count })
              }
              emptyText={narrowing ? t("datasets:label.noMatches") : undefined}
            />
          </Box>
        )}
      </Box>

      <ExportSessionDialog
        open={exportSessionId != null}
        sessionId={exportSessionId}
        onClose={() => setExportSessionId(null)}
      />
      {infoSession && (
        <InfoSessionModal
          sessionData={infoSession}
          datasets={datasets}
          tasks={tasks}
          open
          onClose={() => setInfoSession(null)}
        />
      )}
    </SideBar>
  );
}
