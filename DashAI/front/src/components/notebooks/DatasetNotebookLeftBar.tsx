import { useMemo, useState, type ChangeEvent } from "react";
import { useLocation, useMatch, useNavigate } from "react-router-dom";
import { Box, Divider } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { DOCUMENT_STATUS } from "../../hooks/datasets/useDocuments";
import useDatasetSources from "../../hooks/datasets/useDatasetSources";
import CollapsibleList from "../threeSectionLayout/CollapsibleList";
import DatasetFolderList from "../threeSectionLayout/DatasetFolderList";
import LeftBarSearch, {
  countActive,
  isShown,
  type ActiveFilters,
  type FilterGroup,
} from "../threeSectionLayout/LeftBarSearch";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import InfoNotebookModal from "./notebook/InfoNotebookModal";
import { useDatasetsAndNotebooks } from "../custom/contexts/DatasetsAndNotebooksContext";
import {
  TASK_KEYS,
  type DataDataset,
  type DataDocument,
  type DataDownload,
  type DataModuleContext,
  type DataNotebook,
  type ItemId,
} from "./dataTypes/dataModule";

const DATASET_KIND = "dataset";
const DOCUMENT_KIND = "document";
const NOTEBOOK_KIND = "notebook";
const DATAFILE_KIND = "datafile";
const NO_FOLDER = "none";

type DataKind = typeof DATASET_KIND | typeof DOCUMENT_KIND;

interface DataItem {
  id: string;
  rawId: number;
  name: string;
  folder_id?: number | null;
  dataKind: DataKind;
  dataset?: DataDataset;
  document?: DataDocument;
}

const toDataItemId = (kind: DataKind, id: number) => `${kind}:${id}`;

const parseDataItemId = (value: ItemId) => {
  const [kind, id] = String(value).split(":");
  return { kind, id: Number(id) };
};

interface DatasetsNotebooksLeftBarProps {
  onToggle?: () => void;
  onDownloadDelete?: (id: number) => void;
}

export default function DatasetsNotebooksLeftBar({
  onDownloadDelete,
}: DatasetsNotebooksLeftBarProps) {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["datasets", "common", "hub"]);
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const isHub = pathname.startsWith("/app/data/hub");
  const datafileMatch = useMatch("/app/data/hub/import/:datafileId/*");
  const selectedDatafileId = datafileMatch
    ? Number(datafileMatch.params.datafileId)
    : null;

  const ctx = useDatasetsAndNotebooks() as unknown as DataModuleContext;
  const {
    datasets,
    notebooks,
    documents,
    downloads,
    folders,
    selectedDatasetId,
    selectedNotebookId,
    selectedDocumentId,
    openFolderIds,
    setOpenFolderIds,
  } = ctx;

  const { labelOf: sourceLabel } = useDatasetSources(isHub);
  const [searchQuery, setSearchQuery] = useState("");
  const [active, setActive] = useState<ActiveFilters>({});
  const [infoNotebook, setInfoNotebook] = useState<DataNotebook | null>(null);
  const numberFormat = useMemo(
    () => new Intl.NumberFormat(i18n.language),
    [i18n.language],
  );

  const query = searchQuery.trim().toLowerCase();
  const matchesQuery = (name?: string | null) =>
    !query || (name ?? "").toLowerCase().includes(query);
  const taskFilter = active.task ?? [];
  const folderFilter = active.folder ?? [];
  const sourceFilter = isHub ? (active.source ?? []) : [];
  const taskLabel = (task: string) =>
    TASK_KEYS[task] ? t(`datasets:task.${TASK_KEYS[task]}`) : task;
  const folderMatches = (folderId?: number | null) =>
    folderFilter.length === 0 ||
    folderFilter.includes(folderId ? String(folderId) : NO_FOLDER);
  const taskMatches = (task?: string | null) =>
    taskFilter.length === 0 || (task ? taskFilter.includes(task) : false);

  const datasetById = useMemo(
    () => new Map(datasets.map((dataset) => [dataset.id, dataset])),
    [datasets],
  );
  const documentById = useMemo(
    () => new Map(documents.map((document) => [document.id, document])),
    [documents],
  );

  const visibleDatasets = datasets.filter(
    (dataset) =>
      isShown(active, "show", DATASET_KIND) &&
      sourceFilter.length === 0 &&
      matchesQuery(dataset.name) &&
      taskMatches(dataset.task) &&
      folderMatches(dataset.folder_id),
  );
  const visibleDocuments = documents.filter(
    (document) =>
      isShown(active, "show", DOCUMENT_KIND) &&
      taskFilter.length === 0 &&
      sourceFilter.length === 0 &&
      matchesQuery(document.name) &&
      folderMatches(document.folder_id),
  );
  const visibleNotebooks = notebooks.filter((notebook) => {
    if (!isShown(active, "show", NOTEBOOK_KIND) || !matchesQuery(notebook.name))
      return false;
    const source = notebook.dataset_id
      ? datasetById.get(notebook.dataset_id)
      : undefined;
    const sourceDocument = notebook.document_id
      ? documentById.get(notebook.document_id)
      : undefined;
    if (taskFilter.length && !taskMatches(source?.task)) return false;
    if (
      folderFilter.length &&
      !folderMatches(source?.folder_id ?? sourceDocument?.folder_id)
    )
      return false;
    return true;
  });
  const visibleDownloads = downloads.filter(
    (download) =>
      isShown(active, "show", DATAFILE_KIND) &&
      taskFilter.length === 0 &&
      folderFilter.length === 0 &&
      matchesQuery(download.name) &&
      (sourceFilter.length === 0 ||
        sourceFilter.includes(download.source_name ?? "")),
  );

  const narrowing = Boolean(query) || countActive(active) > 0;

  const dataItems: DataItem[] = [
    ...visibleDatasets.map((dataset) => ({
      id: toDataItemId(DATASET_KIND, dataset.id),
      rawId: dataset.id,
      name: dataset.name,
      folder_id: dataset.folder_id ?? null,
      dataKind: DATASET_KIND as DataKind,
      dataset,
    })),
    ...visibleDocuments.map((document) => ({
      id: toDataItemId(DOCUMENT_KIND, document.id),
      rawId: document.id,
      name: document.name,
      folder_id: document.folder_id ?? null,
      dataKind: DOCUMENT_KIND as DataKind,
      document,
    })),
  ];

  const visibleFolders = folders.filter(
    (folder) =>
      folderMatches(folder.id) &&
      (!narrowing || dataItems.some((item) => item.folder_id === folder.id)),
  );

  const showDataList =
    isShown(active, "show", DATASET_KIND) ||
    isShown(active, "show", DOCUMENT_KIND);

  const downloadSources = Array.from(
    new Set(downloads.map((download) => download.source_name).filter(Boolean)),
  ) as string[];

  const tasks = Array.from(
    new Set(datasets.map((dataset) => dataset.task).filter(Boolean)),
  ) as string[];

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
          value: DOCUMENT_KIND,
          label: t("common:documents"),
          count: documents.length,
        },
        isHub
          ? {
              value: DATAFILE_KIND,
              label: t("hub:downloadedDatasets"),
              count: downloads.length,
            }
          : {
              value: NOTEBOOK_KIND,
              label: t("datasets:label.notebooks"),
              count: notebooks.length,
            },
      ],
    },
    {
      key: "task",
      label: t("common:filterTask"),
      options: tasks.map((task) => ({
        value: task,
        label: taskLabel(task),
        count: datasets.filter((dataset) => dataset.task === task).length,
      })),
    },
    ...(isHub
      ? [
          {
            key: "source",
            label: t("hub:source"),
            options: downloadSources.map((source) => ({
              value: source,
              label: sourceLabel(source),
              count: downloads.filter(
                (download) => download.source_name === source,
              ).length,
            })),
          },
        ]
      : []),
    {
      key: "folder",
      label: t("common:filterFolder"),
      options: [
        ...folders.map((folder) => ({
          value: String(folder.id),
          label: folder.name,
          count:
            datasets.filter((dataset) => dataset.folder_id === folder.id)
              .length +
            documents.filter((document) => document.folder_id === folder.id)
              .length,
        })),
        {
          value: NO_FOLDER,
          label: t("datasets:label.noFolder"),
          count:
            datasets.filter((dataset) => !dataset.folder_id).length +
            documents.filter((document) => !document.folder_id).length,
        },
      ],
    },
  ];

  const datasetDescription = (dataset: DataDataset) => {
    if (dataset.description) return dataset.description;
    const size =
      dataset.total_rows != null && dataset.total_columns != null
        ? t("datasets:label.rowsColumns", {
            rows: numberFormat.format(dataset.total_rows),
            columns: numberFormat.format(dataset.total_columns),
          })
        : "";
    const parts = [dataset.task ? taskLabel(dataset.task) : "", size].filter(
      Boolean,
    );
    return parts.join(", ");
  };

  const documentDescription = (document: DataDocument) => {
    if (document.status === DOCUMENT_STATUS.ERROR)
      return t("datasets:document.statusError");
    if (document.status === DOCUMENT_STATUS.CANCELLED)
      return t("datasets:document.statusCancelled");
    if (document.status !== DOCUMENT_STATUS.FINISHED)
      return t("datasets:document.statusProcessing");
    const counts = document.content_counts || {};
    return t("datasets:document.contentSummary", {
      text: counts.Text ?? 0,
      image: counts.Image ?? 0,
    });
  };

  const downloadDescription = (download: DataDownload) => {
    if (download.status === "downloading") return t("hub:downloading");
    if (download.status === "error") return t("hub:downloadFailed");
    if (download.status === "cancelled") return t("hub:downloadCancelled");
    return download.source_name
      ? t("hub:fromSource", { source: sourceLabel(download.source_name) })
      : "";
  };

  const notebookDescription = (notebook: DataNotebook) => {
    if (notebook.data_kind === DOCUMENT_KIND) {
      const source = notebook.document_id
        ? documentById.get(notebook.document_id)
        : undefined;
      return source?.name
        ? t("datasets:documentNotebook.fromDocument", {
            documentName: source.name,
          })
        : t("datasets:documentNotebook.noDocument");
    }
    if (notebook.dataset_id && datasets.length > 0) {
      const source = datasetById.get(notebook.dataset_id);
      return source?.name
        ? t("datasets:label.fromDataset", { datasetName: source.name })
        : t("datasets:label.noDataset");
    }
    return notebook.description || "";
  };

  const documentCascadeWarning = (items: DataDocument[]) => {
    const names = [
      ...new Set(
        items.flatMap((item) => (item.sessions ?? []).map((s) => s.name)),
      ),
    ];
    if (names.length === 0) return undefined;
    return t("datasets:document.cascadeWarning", {
      sessions: names.join(", "),
    });
  };

  const selectedDataItemId = selectedDatasetId
    ? toDataItemId(DATASET_KIND, selectedDatasetId)
    : selectedDocumentId
      ? toDataItemId(DOCUMENT_KIND, selectedDocumentId)
      : null;

  const openNotebookDocumentId = () =>
    notebooks.find((notebook) => notebook.id === selectedNotebookId)
      ?.document_id ?? null;

  const onDataItemDelete = async (itemId: ItemId) => {
    const { kind, id } = parseDataItemId(itemId);
    if (kind === DOCUMENT_KIND) {
      const openDocumentId = openNotebookDocumentId();
      const success = await ctx.deleteDocumentById(id);
      if (success && (id === selectedDocumentId || id === openDocumentId))
        navigate("/app/data");
      return;
    }
    const success = await ctx.deleteDatasetById(id);
    if (!success) return;
    if (id === selectedDatasetId) navigate("/app/data");
    ctx.removeNotebooksByDatasetId(id);
  };

  const onBulkDataDelete = async (itemIds: ItemId[]) => {
    const parsed = itemIds.map(parseDataItemId);
    const datasetIds = parsed
      .filter((item) => item.kind === DATASET_KIND)
      .map((item) => item.id);
    const documentIds = parsed
      .filter((item) => item.kind === DOCUMENT_KIND)
      .map((item) => item.id);
    const openDocumentId = openNotebookDocumentId();
    let datasetsDeleted = true;
    if (datasetIds.length > 0) {
      datasetsDeleted = await ctx.deleteDatasetsByIds(datasetIds);
      if (datasetsDeleted)
        datasetIds.forEach((id) => ctx.removeNotebooksByDatasetId(id));
    }
    const documentResults = await Promise.all(
      documentIds.map((id) => ctx.deleteDocumentById(id)),
    );
    const documentsDeleted = documentResults.every(Boolean);
    if (
      (datasetsDeleted &&
        selectedDatasetId != null &&
        datasetIds.includes(selectedDatasetId)) ||
      (documentsDeleted &&
        ((selectedDocumentId != null &&
          documentIds.includes(selectedDocumentId)) ||
          (openDocumentId != null && documentIds.includes(openDocumentId))))
    ) {
      navigate("/app/data");
    }
    return datasetsDeleted && documentsDeleted;
  };

  const bulkDataWarning = (itemIds: ItemId[]) => {
    const parsed = itemIds.map(parseDataItemId);
    const warnings: string[] = [];
    if (parsed.some((item) => item.kind === DATASET_KIND))
      warnings.push(t("datasets:label.confirmDeleteDatasetLinkedWarning"));
    const selectedDocuments = parsed
      .filter((item) => item.kind === DOCUMENT_KIND)
      .map((item) => documentById.get(item.id))
      .filter((document): document is DataDocument => Boolean(document));
    const documentWarning = documentCascadeWarning(selectedDocuments);
    if (documentWarning) warnings.push(documentWarning);
    return warnings.length > 0 ? warnings.join(" ") : undefined;
  };

  const accent = theme.palette.accent.amber;

  return (
    <SideBar>
      <LeftBarSearch
        placeholder={t("datasets:label.searchDatasetsNotebooks")}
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
        {showDataList && (
          <DatasetFolderList<DataItem>
            datasets={dataItems}
            folders={visibleFolders}
            openFolderIds={openFolderIds}
            setOpenFolderIds={setOpenFolderIds}
            selectedItemId={selectedDataItemId}
            onItemClick={(itemId) => {
              const { kind, id } = parseDataItemId(itemId);
              navigate(
                kind === DOCUMENT_KIND
                  ? `/app/data/documents/${id}`
                  : `/app/data/datasets/${id}`,
              );
            }}
            onItemDelete={onDataItemDelete}
            onItemEdit={(itemId, name) => {
              const { kind, id } = parseDataItemId(itemId);
              return kind === DOCUMENT_KIND
                ? ctx.editDocument(id, name)
                : ctx.editDataset(id, name);
            }}
            onMoveDataset={(itemId, folderId) => {
              const { kind, id } = parseDataItemId(itemId);
              return kind === DOCUMENT_KIND
                ? ctx.moveDocumentToFolder(id, folderId)
                : ctx.moveDatasetToFolder(id, folderId);
            }}
            onCreateFolder={ctx.createFolder}
            onRenameFolder={ctx.renameFolder}
            onDeleteFolder={ctx.deleteFolderById}
            onBulkDelete={onBulkDataDelete}
            title={t("datasets:label.availableData")}
            tone={accent}
            emptyText={narrowing ? t("datasets:label.noMatches") : undefined}
            getItemDescription={(item) =>
              item.document
                ? documentDescription(item.document)
                : item.dataset
                  ? datasetDescription(item.dataset)
                  : ""
            }
            getDeleteConfirmationContent={(item) =>
              item.dataKind === DOCUMENT_KIND
                ? t("datasets:document.confirmDelete", { name: item.name })
                : t("datasets:label.confirmDeleteDataset", { name: item.name })
            }
            getDeleteConfirmationWarning={(item) =>
              item.dataKind === DOCUMENT_KIND && item.document
                ? documentCascadeWarning([item.document])
                : t("datasets:label.confirmDeleteDatasetLinkedWarning")
            }
            selectItemsTooltip={t("datasets:label.selectDataToDelete")}
            getBulkDeleteConfirmationContent={(count) =>
              t("datasets:label.confirmBulkDeleteData", { count })
            }
            getBulkDeleteConfirmationWarning={bulkDataWarning}
          />
        )}

        {!isHub && isShown(active, "show", NOTEBOOK_KIND) && (
          <>
            {showDataList && <Divider sx={{ mx: 3, borderColor: "divider" }} />}
            <Box
              sx={{
                flex: "0 1 auto",
                maxHeight: "45%",
                minHeight: 0,
                display: "flex",
                flexDirection: "column",
              }}
            >
              <CollapsibleList<DataNotebook>
                items={visibleNotebooks}
                selectedItemId={selectedNotebookId}
                onItemClick={(id) => navigate(`/app/data/notebooks/${id}`)}
                onItemDelete={async (id) => {
                  const success = await ctx.deleteNotebookById(Number(id));
                  if (success && Number(id) === selectedNotebookId)
                    navigate("/app/data");
                }}
                onItemEdit={(id, name) => ctx.editNotebook(Number(id), name)}
                onItemInfo={(id) =>
                  setInfoNotebook(
                    notebooks.find((notebook) => notebook.id === Number(id)) ??
                      null,
                  )
                }
                collapsible={false}
                title={t("datasets:label.notebooks")}
                tone={accent}
                emptyText={
                  narrowing ? t("datasets:label.noMatches") : undefined
                }
                getItemDescription={notebookDescription}
                getDeleteConfirmationContent={(notebook) =>
                  t("datasets:label.confirmDeleteNotebook", {
                    name: notebook.name,
                  })
                }
                onBulkDelete={async (ids) => {
                  const numeric = ids.map(Number);
                  const success = await ctx.deleteNotebooksByIds(numeric);
                  if (!success) return false;
                  if (
                    selectedNotebookId != null &&
                    numeric.includes(selectedNotebookId)
                  )
                    navigate("/app/data");
                  return true;
                }}
                selectItemsTooltip={t("datasets:label.selectNotebooksToDelete")}
                getBulkDeleteConfirmationContent={(count) =>
                  t("datasets:label.confirmBulkDeleteNotebooks", { count })
                }
              />
            </Box>
          </>
        )}

        {isHub && isShown(active, "show", DATAFILE_KIND) && (
          <>
            {showDataList && <Divider sx={{ mx: 3, borderColor: "divider" }} />}
            <Box
              sx={{
                flex: "0 1 auto",
                maxHeight: "45%",
                minHeight: 0,
                display: "flex",
                flexDirection: "column",
              }}
            >
              <CollapsibleList
                items={visibleDownloads}
                selectedItemId={selectedDatafileId}
                onItemClick={(id) => navigate(`/app/data/hub/import/${id}`)}
                onItemDelete={async (id) => {
                  const success = await ctx.deleteDownloadById(Number(id));
                  if (success) onDownloadDelete?.(Number(id));
                }}
                title={t("hub:downloadedDatasets")}
                tone={accent}
                dataTour="hub-datafiles-list"
                getItemDescription={downloadDescription}
              />
            </Box>
          </>
        )}
      </Box>

      {infoNotebook && (
        <InfoNotebookModal
          notebookData={infoNotebook}
          datasets={datasets}
          documents={documents}
          open={Boolean(infoNotebook)}
          onClose={() => setInfoNotebook(null)}
        />
      )}
    </SideBar>
  );
}
