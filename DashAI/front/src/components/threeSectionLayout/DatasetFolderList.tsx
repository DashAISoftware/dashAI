import {
  forwardRef,
  memo,
  useCallback,
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  Box,
  Checkbox,
  Collapse,
  Divider,
  IconButton,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import { LoadingButton } from "@mui/lab";
import { alpha, useTheme } from "@mui/material/styles";
import FolderIcon from "@mui/icons-material/FolderOutlined";
import FolderOpenIcon from "@mui/icons-material/FolderOpenOutlined";
import CreateNewFolderIcon from "@mui/icons-material/CreateNewFolderOutlined";
import DeleteIcon from "@mui/icons-material/Delete";
import CloseIcon from "@mui/icons-material/Close";
import EditIcon from "@mui/icons-material/Edit";
import MoreHorizIcon from "@mui/icons-material/MoreHoriz";
import ChecklistIcon from "@mui/icons-material/Checklist";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { useTranslation } from "react-i18next";
import DeleteConfirmationModal from "./DeleteConfirmationModal";
import MoveToFolderDialog from "./MoveToFolderDialog";
import ItemBox from "./ItemBox";
import SectionHeader from "./SectionHeader";

type ItemId = string | number;

export interface FolderListItem {
  id: ItemId;
  name: string;
  folder_id?: number | null;
}

export interface FolderInfo {
  id: number;
  name: string;
}

type OpenFolders = Record<number, boolean>;

interface RowActions {
  click: (id: ItemId) => void;
  remove: (id: ItemId) => void;
  edit: (id: ItemId, name: string) => Promise<unknown> | unknown;
  info: (id: ItemId) => void;
  move: (id: ItemId) => void;
}

interface RowContext<T extends FolderListItem> {
  selectedItemId?: ItemId | null;
  actions: RowActions;
  canEdit: boolean;
  canInfo: boolean;
  canMove: boolean;
  getItemDescription?: (item: T) => string;
  getDeleteConfirmationContent?: (item: T) => string;
  getDeleteConfirmationWarning?: (item: T) => string | undefined;
}

interface RowHandlers<T extends FolderListItem> {
  selectedItemId?: ItemId | null;
  onItemClick: (id: ItemId) => void;
  onItemDelete: (id: ItemId) => void;
  onItemEdit?: (id: ItemId, name: string) => Promise<unknown> | unknown;
  onItemInfo?: (id: ItemId) => void;
  getItemDescription?: (item: T) => string;
  getDeleteConfirmationContent?: (item: T) => string;
  getDeleteConfirmationWarning?: (item: T) => string | undefined;
}

interface DatasetFolderListProps<
  T extends FolderListItem,
> extends RowHandlers<T> {
  datasets?: T[];
  folders?: FolderInfo[];
  onMoveDataset: (id: ItemId, folderId: number | null) => void;
  onCreateFolder: (name: string) => Promise<unknown> | unknown;
  onRenameFolder: (id: number, name: string) => Promise<unknown> | unknown;
  onDeleteFolder: (id: number) => void;
  onBulkDelete?: (ids: ItemId[]) => Promise<boolean | void> | boolean | void;
  selectItemsTooltip?: string;
  getBulkDeleteConfirmationContent?: (count: number) => string;
  getBulkDeleteConfirmationWarning?: (ids: ItemId[]) => string | undefined;
  title?: string;
  tone?: string;
  emptyText?: string;
  openFolderIds?: OpenFolders;
  setOpenFolderIds?: (updater: (prev: OpenFolders) => OpenFolders) => void;
}

const NO_FOLDER_ID = "__no_folder__";

interface MoveDialogHandle {
  open: (id: ItemId) => void;
}

const MoveDialogHost = forwardRef<
  MoveDialogHandle,
  {
    items: FolderListItem[];
    folders: FolderInfo[];
    onMoveDataset: (id: ItemId, folderId: number | null) => void;
  }
>(function MoveDialogHost({ items, folders, onMoveDataset }, ref) {
  const [target, setTarget] = useState<{ id: ItemId; open: boolean } | null>(
    null,
  );
  useImperativeHandle(ref, () => ({
    open: (id) => setTarget({ id, open: true }),
  }));
  const item =
    target == null
      ? null
      : (items.find((entry) => String(entry.id) === String(target.id)) ?? null);

  return (
    <MoveToFolderDialog
      open={Boolean(target?.open && item)}
      itemName={item?.name ?? ""}
      folders={folders}
      currentFolderId={item?.folder_id ?? null}
      onClose={() =>
        setTarget((prev) => (prev ? { ...prev, open: false } : prev))
      }
      onMove={(folderId) => {
        if (item) onMoveDataset(item.id, folderId);
      }}
    />
  );
});

function DraggableRow({ id, children }: { id: ItemId; children: ReactNode }) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: String(id),
    data: { type: "dataset", datasetId: id },
  });
  return (
    <Box
      ref={setNodeRef}
      {...listeners}
      {...attributes}
      tabIndex={-1}
      role="presentation"
      sx={{ opacity: isDragging ? 0.4 : 1, touchAction: "none" }}
    >
      {children}
    </Box>
  );
}

function DropZone({
  id,
  isOver,
  children,
}: {
  id: string;
  isOver: boolean;
  children: ReactNode;
}) {
  const { setNodeRef } = useDroppable({ id });
  const theme = useTheme();
  return (
    <Box
      ref={setNodeRef}
      sx={{
        mx: 1,
        borderRadius: `${theme.layout.radius.surface}px`,
        transition: "background-color 0.15s",
        bgcolor: isOver
          ? alpha(theme.palette.primary.main, 0.08)
          : "transparent",
        outline: isOver ? `2px dashed ${theme.palette.primary.main}` : "none",
        minHeight: 8,
      }}
    >
      {children}
    </Box>
  );
}

interface ItemRowProps {
  id: ItemId;
  name: string;
  description: string;
  deleteConfirmationContent?: string;
  deleteConfirmationWarning?: string;
  isSelected: boolean;
  selectionMode: boolean;
  checked: boolean;
  canEdit: boolean;
  canInfo: boolean;
  canMove: boolean;
  actions: RowActions;
  onToggleSelect: (id: ItemId) => void;
}

const ItemRow = memo(function ItemRow({
  id,
  name,
  description,
  deleteConfirmationContent,
  deleteConfirmationWarning,
  isSelected,
  selectionMode,
  checked,
  canEdit,
  canInfo,
  canMove,
  actions,
  onToggleSelect,
}: ItemRowProps) {
  const row = (
    <ItemBox
      isSelected={isSelected}
      name={name}
      description={description}
      id={id}
      onClick={() => actions.click(id)}
      onDelete={() => actions.remove(id)}
      onEdit={canEdit ? (next: string) => actions.edit(id, next) : undefined}
      onInfo={canInfo ? () => actions.info(id) : undefined}
      onMove={canMove ? () => actions.move(id) : undefined}
      deleteConfirmationContent={deleteConfirmationContent}
      deleteConfirmationWarning={deleteConfirmationWarning}
      selectable={selectionMode}
      checked={checked}
      onToggleSelect={onToggleSelect}
    />
  );
  return selectionMode ? (
    <Box>{row}</Box>
  ) : (
    <DraggableRow id={id}>{row}</DraggableRow>
  );
});

function Rows<T extends FolderListItem>({
  items,
  selectionMode,
  selectedIds,
  onToggleSelect,
  handlers,
}: {
  items: T[];
  selectionMode: boolean;
  selectedIds: Set<ItemId>;
  onToggleSelect: (id: ItemId) => void;
  handlers: RowContext<T>;
}) {
  const {
    selectedItemId,
    actions,
    canEdit,
    canInfo,
    canMove,
    getItemDescription,
    getDeleteConfirmationContent,
    getDeleteConfirmationWarning,
  } = handlers;

  return (
    <>
      {items.map((item) => (
        <ItemRow
          key={item.id}
          id={item.id}
          name={item.name}
          description={getItemDescription ? getItemDescription(item) : ""}
          deleteConfirmationContent={getDeleteConfirmationContent?.(item)}
          deleteConfirmationWarning={getDeleteConfirmationWarning?.(item)}
          isSelected={item.id === selectedItemId}
          selectionMode={selectionMode}
          checked={selectedIds.has(item.id)}
          canEdit={Boolean(canEdit)}
          canInfo={Boolean(canInfo)}
          canMove={Boolean(canMove)}
          actions={actions}
          onToggleSelect={onToggleSelect}
        />
      ))}
    </>
  );
}

interface FolderSectionProps<T extends FolderListItem> {
  folder: FolderInfo;
  items: T[];
  isOver: boolean;
  open: boolean;
  onToggleOpen: (next: boolean) => void;
  onRenameFolder: (id: number, name: string) => Promise<unknown> | unknown;
  onDeleteFolder: (id: number) => void;
  selectionMode: boolean;
  selectedIds: Set<ItemId>;
  onToggleSelect: (id: ItemId) => void;
  handlers: RowContext<T>;
}

function FolderSection<T extends FolderListItem>({
  folder,
  items,
  isOver,
  open,
  onToggleOpen,
  onRenameFolder,
  onDeleteFolder,
  selectionMode,
  selectedIds,
  onToggleSelect,
  handlers,
}: FolderSectionProps<T>) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "datasets"]);
  const [isRenaming, setIsRenaming] = useState(false);
  const [renameValue, setRenameValue] = useState(folder.name);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [menuAnchorEl, setMenuAnchorEl] = useState<HTMLElement | null>(null);
  const renameInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (isRenaming && renameInputRef.current) renameInputRef.current.focus();
  }, [isRenaming]);

  const commitRename = async () => {
    const next = renameValue.trim();
    if (next && next !== folder.name) {
      try {
        await onRenameFolder(folder.id, next);
      } catch {
        setRenameValue(folder.name);
      }
    } else {
      setRenameValue(folder.name);
    }
    setIsRenaming(false);
  };

  const handleRenameKeyDown = async (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Enter") await commitRename();
    if (event.key === "Escape") {
      setIsRenaming(false);
      setRenameValue(folder.name);
    }
  };

  const FolderGlyph = open ? FolderOpenIcon : FolderIcon;

  return (
    <DropZone id={String(folder.id)} isOver={isOver}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1,
          minHeight: 38,
          mx: 1,
          pl: 1.5,
          pr: 1,
          borderRadius: `${theme.layout.radius.surface}px`,
          "&:hover": { bgcolor: theme.palette.ui.hover },
        }}
      >
        <Box
          component="button"
          type="button"
          aria-expanded={open}
          onClick={() => !isRenaming && onToggleOpen(!open)}
          sx={{
            flex: 1,
            minWidth: 0,
            display: "flex",
            alignItems: "center",
            gap: 1.5,
            p: 0,
            border: "none",
            background: "none",
            color: "inherit",
            font: "inherit",
            cursor: "pointer",
            textAlign: "left",
            "&:focus-visible": {
              outline: `2px solid ${theme.palette.primary.main}`,
              borderRadius: `${theme.layout.radius.control}px`,
            },
          }}
        >
          <FolderGlyph sx={{ fontSize: 18, color: "primary.main" }} />
          {isRenaming ? (
            <TextField
              inputRef={renameInputRef}
              value={renameValue}
              onChange={(event) => setRenameValue(event.target.value)}
              onKeyDown={handleRenameKeyDown}
              onBlur={commitRename}
              onClick={(event) => event.stopPropagation()}
              size="small"
              variant="outlined"
              sx={{
                flex: 1,
                "& .MuiInputBase-input": {
                  fontSize: "subtitle2.fontSize",
                  padding: "3px 8px",
                },
                "& .MuiOutlinedInput-root": {
                  borderRadius: `${theme.layout.radius.control}px`,
                },
              }}
            />
          ) : (
            <Typography
              variant="subtitle1"
              noWrap
              sx={{ flex: 1, minWidth: 0, fontWeight: 500 }}
            >
              {folder.name}
            </Typography>
          )}
          <Typography
            variant="code"
            component="span"
            sx={{
              color: "text.secondary",
              px: 0.5,
            }}
          >
            {items.length}
          </Typography>
        </Box>
        <IconButton
          size="small"
          aria-label={t("common:moreOptions")}
          onClick={(event) => {
            event.stopPropagation();
            setMenuAnchorEl(event.currentTarget);
          }}
          sx={{ color: "text.secondary" }}
        >
          <MoreHorizIcon fontSize="small" />
        </IconButton>
        <Menu
          anchorEl={menuAnchorEl}
          open={Boolean(menuAnchorEl)}
          onClose={() => setMenuAnchorEl(null)}
          onClick={(event) => event.stopPropagation()}
          slotProps={{ list: { dense: true } }}
        >
          <MenuItem
            onClick={() => {
              setMenuAnchorEl(null);
              setRenameValue(folder.name);
              setIsRenaming(true);
            }}
          >
            <ListItemIcon>
              <EditIcon fontSize="small" />
            </ListItemIcon>
            <ListItemText>{t("common:edit")}</ListItemText>
          </MenuItem>
          <Divider />
          <MenuItem
            onClick={() => {
              setMenuAnchorEl(null);
              setDeleteDialogOpen(true);
            }}
            sx={{
              color: "error.main",
              "& .MuiListItemIcon-root": { color: "error.main" },
            }}
          >
            <ListItemIcon>
              <DeleteIcon fontSize="small" />
            </ListItemIcon>
            <ListItemText>{t("common:delete")}</ListItemText>
          </MenuItem>
        </Menu>
      </Box>
      <Collapse in={open} timeout="auto">
        <Box sx={{ pl: 3 }}>
          {items.length ? (
            <Rows
              items={items}
              selectionMode={selectionMode}
              selectedIds={selectedIds}
              onToggleSelect={onToggleSelect}
              handlers={handlers}
            />
          ) : (
            <Typography
              variant="subtitle2"
              sx={{
                color: "text.secondary",
                py: 2,
                pl: 6,
              }}
            >
              {t("common:noItemsAvailable")}
            </Typography>
          )}
        </Box>
      </Collapse>
      <DeleteConfirmationModal
        open={deleteDialogOpen}
        onClose={() => setDeleteDialogOpen(false)}
        onConfirm={() => {
          setDeleteDialogOpen(false);
          onDeleteFolder(folder.id);
        }}
        content={t("datasets:label.confirmDeleteFolderContent", {
          name: folder.name,
        })}
      />
    </DropZone>
  );
}

export default function DatasetFolderList<T extends FolderListItem>({
  datasets = [],
  folders = [],
  selectedItemId,
  onItemClick,
  onItemDelete,
  onItemEdit,
  onItemInfo,
  onMoveDataset,
  onCreateFolder,
  onRenameFolder,
  onDeleteFolder,
  onBulkDelete,
  getItemDescription,
  getDeleteConfirmationContent,
  getDeleteConfirmationWarning,
  selectItemsTooltip,
  getBulkDeleteConfirmationContent,
  getBulkDeleteConfirmationWarning,
  title,
  tone,
  emptyText,
  openFolderIds = {},
  setOpenFolderIds,
}: DatasetFolderListProps<T>) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "datasets"]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [overId, setOverId] = useState<string | null>(null);
  const [isCreatingFolder, setIsCreatingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState("");
  const newFolderInputRef = useRef<HTMLInputElement | null>(null);
  const [selectionMode, setSelectionMode] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<ItemId>>(() => new Set());
  const [bulkDeleteOpen, setBulkDeleteOpen] = useState(false);
  const [bulkDeleting, setBulkDeleting] = useState(false);
  const moveDialogRef = useRef<MoveDialogHandle>(null);
  const openMoveDialog = useCallback(
    (id: ItemId) => moveDialogRef.current?.open(id),
    [],
  );

  useEffect(() => {
    if (isCreatingFolder && newFolderInputRef.current)
      newFolderInputRef.current.focus();
  }, [isCreatingFolder]);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
  );

  const itemById = Object.fromEntries(
    datasets.map((item) => [String(item.id), item]),
  );
  const activeItem = activeId ? itemById[activeId] : null;

  const handleDragStart = ({ active }: DragStartEvent) =>
    setActiveId(String(active.id));
  const handleDragOver = ({ over }: DragOverEvent) =>
    setOverId(over ? String(over.id) : null);
  const handleDragEnd = ({ active, over }: DragEndEvent) => {
    setActiveId(null);
    setOverId(null);
    if (!over) return;
    const targetFolderId = over.id === NO_FOLDER_ID ? null : Number(over.id);
    const item = itemById[String(active.id)];
    if (!item) return;
    if ((item.folder_id ?? null) === targetFolderId) return;
    onMoveDataset(item.id, targetFolderId);
  };

  const handleCreateFolder = async () => {
    const name = newFolderName.trim();
    if (name) {
      try {
        await onCreateFolder(name);
      } catch {
        setNewFolderName("");
      }
    }
    setIsCreatingFolder(false);
    setNewFolderName("");
  };

  const handleNewFolderKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Enter") handleCreateFolder();
    if (event.key === "Escape") {
      setIsCreatingFolder(false);
      setNewFolderName("");
    }
  };

  const looseItems = datasets.filter((item) => !item.folder_id);
  const totalCount = datasets.length;

  const toggleSelect = useCallback(
    (id: ItemId) =>
      setSelectedIds((prev) => {
        const next = new Set(prev);
        if (next.has(id)) next.delete(id);
        else next.add(id);
        return next;
      }),
    [],
  );

  const allSelected =
    totalCount > 0 && datasets.every((item) => selectedIds.has(item.id));

  const exitSelection = () => {
    setSelectionMode(false);
    setSelectedIds(new Set());
  };

  const handleBulkDeleteConfirm = async () => {
    const ids = [...selectedIds];
    if (ids.length === 0 || !onBulkDelete) {
      setBulkDeleteOpen(false);
      return;
    }
    setBulkDeleting(true);
    try {
      const success = await onBulkDelete(ids);
      setBulkDeleteOpen(false);
      if (success !== false) exitSelection();
    } finally {
      setBulkDeleting(false);
    }
  };

  const latest = useRef({ onItemClick, onItemDelete, onItemEdit, onItemInfo });
  useLayoutEffect(() => {
    latest.current = { onItemClick, onItemDelete, onItemEdit, onItemInfo };
  });
  const actions = useMemo<RowActions>(
    () => ({
      click: (id) => latest.current.onItemClick(id),
      remove: (id) => latest.current.onItemDelete(id),
      edit: (id, name) => latest.current.onItemEdit?.(id, name),
      info: (id) => latest.current.onItemInfo?.(id),
      move: (id) => openMoveDialog(id),
    }),
    [openMoveDialog],
  );
  const handlers: RowContext<T> = {
    selectedItemId,
    actions,
    canEdit: Boolean(onItemEdit),
    canInfo: Boolean(onItemInfo),
    canMove: folders.length > 0,
    getItemDescription,
    getDeleteConfirmationContent,
    getDeleteConfirmationWarning,
  };

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        flex: 1,
        minHeight: 0,
        overflow: "hidden",
        pt: 2,
        pb: 2,
      }}
    >
      {selectionMode ? (
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 0.5,
            minHeight: 36,
            pl: 3,
            pr: 2,
          }}
        >
          <Checkbox
            size="small"
            checked={allSelected}
            indeterminate={!allSelected && selectedIds.size > 0}
            onChange={() =>
              setSelectedIds(
                allSelected
                  ? new Set()
                  : new Set(datasets.map((item) => item.id)),
              )
            }
            inputProps={{ "aria-label": t("common:selectAll") }}
            sx={{ p: 0.5 }}
          />
          <Typography
            variant="body2"
            color="text.secondary"
            noWrap
            sx={{ flex: 1, minWidth: 0 }}
          >
            {t("common:selected")} ({selectedIds.size})
          </Typography>
          <Tooltip
            title={t("datasets:button.deleteSelectedDatasets", {
              count: selectedIds.size,
            })}
          >
            <span>
              <LoadingButton
                size="small"
                variant="contained"
                color="error"
                startIcon={<DeleteIcon fontSize="small" />}
                disabled={selectedIds.size === 0}
                loading={bulkDeleting}
                onClick={() => setBulkDeleteOpen(true)}
                sx={{
                  minWidth: 0,
                  borderRadius: `${theme.layout.radius.control}px`,
                }}
              >
                ({selectedIds.size})
              </LoadingButton>
            </span>
          </Tooltip>
          <Tooltip title={t("common:cancel")}>
            <IconButton
              size="small"
              aria-label={t("common:cancel")}
              onClick={exitSelection}
              sx={{ color: "text.secondary" }}
            >
              <CloseIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        </Box>
      ) : (
        <SectionHeader
          label={title || t("common:availableItems")}
          count={totalCount}
          tone={tone}
          actions={
            <>
              <Tooltip title={t("datasets:label.newFolder")}>
                <IconButton
                  size="small"
                  aria-label={t("datasets:label.newFolder")}
                  onClick={() => setIsCreatingFolder(true)}
                  sx={{ color: "text.secondary" }}
                >
                  <CreateNewFolderIcon sx={{ fontSize: 18 }} />
                </IconButton>
              </Tooltip>
              {onBulkDelete && (
                <Tooltip
                  title={
                    selectItemsTooltip ??
                    t("datasets:label.selectDatasetsToDelete")
                  }
                >
                  <span>
                    <IconButton
                      size="small"
                      aria-label={
                        selectItemsTooltip ??
                        t("datasets:label.selectDatasetsToDelete")
                      }
                      disabled={totalCount === 0}
                      onClick={() => setSelectionMode(true)}
                      sx={{ color: "text.secondary" }}
                    >
                      <ChecklistIcon sx={{ fontSize: 18 }} />
                    </IconButton>
                  </span>
                </Tooltip>
              )}
            </>
          }
        />
      )}

      {!selectionMode && isCreatingFolder && (
        <Box
          sx={{ display: "flex", alignItems: "center", gap: 1.5, px: 4, py: 1 }}
        >
          <FolderIcon sx={{ fontSize: 18, color: "primary.main" }} />
          <TextField
            inputRef={newFolderInputRef}
            value={newFolderName}
            onChange={(event) => setNewFolderName(event.target.value)}
            onKeyDown={handleNewFolderKeyDown}
            onBlur={handleCreateFolder}
            placeholder={t("datasets:label.folderName")}
            size="small"
            variant="outlined"
            sx={{
              flex: 1,
              "& .MuiInputBase-input": {
                fontSize: "subtitle2.fontSize",
                padding: "5px 8px",
              },
              "& .MuiOutlinedInput-root": {
                borderRadius: `${theme.layout.radius.control}px`,
              },
            }}
          />
        </Box>
      )}

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          pt: 0.5,
          scrollbarGutter: "stable",
        }}
      >
        {totalCount === 0 && folders.length === 0 && emptyText ? (
          <Typography
            variant="subtitle2"
            sx={{ color: "text.secondary", px: 4, py: 2 }}
          >
            {emptyText}
          </Typography>
        ) : null}
        <DndContext
          sensors={sensors}
          onDragStart={handleDragStart}
          onDragOver={handleDragOver}
          onDragEnd={handleDragEnd}
        >
          {folders.map((folder) => (
            <FolderSection
              key={folder.id}
              folder={folder}
              items={datasets.filter((item) => item.folder_id === folder.id)}
              isOver={overId === String(folder.id)}
              open={selectionMode || (openFolderIds[folder.id] ?? true)}
              onToggleOpen={(next) =>
                setOpenFolderIds?.((prev) => ({ ...prev, [folder.id]: next }))
              }
              onRenameFolder={onRenameFolder}
              onDeleteFolder={onDeleteFolder}
              selectionMode={selectionMode}
              selectedIds={selectedIds}
              onToggleSelect={toggleSelect}
              handlers={handlers}
            />
          ))}
          <DropZone id={NO_FOLDER_ID} isOver={overId === NO_FOLDER_ID}>
            <Rows
              items={looseItems}
              selectionMode={selectionMode}
              selectedIds={selectedIds}
              onToggleSelect={toggleSelect}
              handlers={handlers}
            />
          </DropZone>
          <DragOverlay>
            {activeItem ? (
              <Box
                sx={{
                  bgcolor: "background.paper",
                  border: `1px solid ${theme.palette.primary.main}`,
                  borderRadius: `${theme.layout.radius.surface}px`,
                  px: 3,
                  py: 1.5,
                  boxShadow: 4,
                  maxWidth: 220,
                }}
              >
                <Typography variant="body2" noWrap>
                  {activeItem.name}
                </Typography>
              </Box>
            ) : null}
          </DragOverlay>
        </DndContext>
      </Box>

      <MoveDialogHost
        ref={moveDialogRef}
        items={datasets}
        folders={folders}
        onMoveDataset={onMoveDataset}
      />

      <DeleteConfirmationModal
        open={bulkDeleteOpen}
        onClose={() => setBulkDeleteOpen(false)}
        onConfirm={handleBulkDeleteConfirm}
        content={
          getBulkDeleteConfirmationContent
            ? getBulkDeleteConfirmationContent(selectedIds.size)
            : t("datasets:label.confirmBulkDeleteDatasets", {
                count: selectedIds.size,
              })
        }
        warning={
          getBulkDeleteConfirmationWarning
            ? getBulkDeleteConfirmationWarning([...selectedIds])
            : t("datasets:label.confirmDeleteDatasetLinkedWarning")
        }
      />
    </Box>
  );
}
