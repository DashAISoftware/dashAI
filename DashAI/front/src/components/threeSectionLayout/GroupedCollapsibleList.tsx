import {
  useEffect,
  useRef,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import {
  Box,
  ButtonBase,
  Checkbox,
  Collapse,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { LoadingButton } from "@mui/lab";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import DeleteIcon from "@mui/icons-material/Delete";
import CloseIcon from "@mui/icons-material/Close";
import ChecklistIcon from "@mui/icons-material/Checklist";
import KeyboardArrowRightIcon from "@mui/icons-material/KeyboardArrowRight";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import { useTranslation } from "react-i18next";
import ItemBox from "./ItemBox";
import DeleteConfirmationModal from "./DeleteConfirmationModal";
import SectionHeader from "./SectionHeader";

type ItemId = string | number;

export interface GroupedListItem {
  id: ItemId;
  name: string;
  description?: string | null;
}

type OpenGroups = Record<string, boolean>;

interface GroupedCollapsibleListProps<T extends GroupedListItem> {
  groups?: Record<string, T[]>;
  selectedItemId?: ItemId | null;
  onItemClick: (id: ItemId) => void;
  onItemDelete: (id: ItemId) => void;
  onItemEdit?: (id: ItemId, name: string) => Promise<unknown> | unknown;
  onItemInfo?: (id: ItemId) => void;
  onItemExport?: (id: ItemId) => void;
  headerActions?: ReactNode;
  title?: string;
  tone?: string;
  Icon?: ComponentType<SvgIconProps>;
  getItemDescription?: (item: T) => string;
  getDeleteConfirmationContent?: (item: T) => string;
  getDeleteConfirmationWarning?: (item: T) => string | undefined;
  initialOpenGroups?: OpenGroups;
  openGroups?: OpenGroups;
  onOpenGroupsChange?: (next: OpenGroups) => void;
  forceOpen?: boolean;
  onBulkDelete?: (ids: ItemId[]) => Promise<boolean | void> | boolean | void;
  selectItemsTooltip?: string;
  getBulkDeleteConfirmationContent?: (count: number) => string;
  bulkDeleteConfirmationWarning?: string;
  emptyText?: string;
  dataTour?: string;
}

const sameGroups = (next: OpenGroups, current: OpenGroups) =>
  next === current ||
  (Object.keys(next).length === Object.keys(current).length &&
    Object.keys(next).every((key) => next[key] === current[key]));

export default function GroupedCollapsibleList<T extends GroupedListItem>({
  groups = {},
  selectedItemId,
  onItemClick,
  onItemDelete,
  onItemEdit,
  onItemInfo,
  onItemExport,
  headerActions,
  title,
  tone,
  getItemDescription,
  getDeleteConfirmationContent,
  getDeleteConfirmationWarning,
  initialOpenGroups = {},
  openGroups: controlledOpenGroups,
  onOpenGroupsChange,
  forceOpen = false,
  onBulkDelete,
  selectItemsTooltip,
  getBulkDeleteConfirmationContent,
  bulkDeleteConfirmationWarning,
  emptyText,
  dataTour,
}: GroupedCollapsibleListProps<T>) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const isControlled = controlledOpenGroups !== undefined;
  const [internalOpenGroups, setInternalOpenGroups] =
    useState<OpenGroups>(initialOpenGroups);
  const openGroups =
    (isControlled ? controlledOpenGroups : internalOpenGroups) ?? {};
  const setOpenGroups = (updater: (previous: OpenGroups) => OpenGroups) => {
    const next = updater(openGroups);
    if (sameGroups(next, openGroups)) return;
    if (isControlled) onOpenGroupsChange?.(next);
    else setInternalOpenGroups(next);
  };
  const selectedItemRef = useRef<HTMLDivElement | null>(null);
  const [selectionMode, setSelectionMode] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<ItemId>>(() => new Set());
  const [bulkDeleteOpen, setBulkDeleteOpen] = useState(false);
  const [bulkDeleting, setBulkDeleting] = useState(false);

  const groupEntries = Object.entries(groups);
  const allItems = groupEntries.flatMap(([, items]) => items ?? []);
  const showGroupHeaders = groupEntries.length > 1;
  const totalCount = allItems.length;

  useEffect(() => {
    if (selectedItemId == null || !showGroupHeaders) return;
    const owner = groupEntries.find(([, items]) =>
      items?.some((item) => item.id === selectedItemId),
    );
    if (owner) setOpenGroups((previous) => ({ ...previous, [owner[0]]: true }));
  }, [selectedItemId, groups]);

  useEffect(() => {
    if (selectedItemId == null) return undefined;
    const timer = setTimeout(() => {
      selectedItemRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }, 350);
    return () => clearTimeout(timer);
  }, [selectedItemId, openGroups]);

  const toggleGroup = (name: string) =>
    setOpenGroups((previous) => ({ ...previous, [name]: !previous[name] }));

  const toggleSelect = (id: ItemId) =>
    setSelectedIds((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const allSelected =
    totalCount > 0 && allItems.every((item) => selectedIds.has(item.id));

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

  const selectTooltip = selectItemsTooltip ?? t("common:selectItemsToDelete");

  const renderItems = (items: T[]) =>
    items.length ? (
      items.map((item) => (
        <ItemBox
          key={item.id ?? item.name}
          ref={item.id === selectedItemId ? selectedItemRef : null}
          isSelected={item.id === selectedItemId}
          name={item.name}
          description={
            getItemDescription
              ? getItemDescription(item)
              : (item.description ?? "")
          }
          id={item.id}
          onClick={() => onItemClick(item.id)}
          onDelete={() => onItemDelete(item.id)}
          onEdit={
            onItemEdit ? (name: string) => onItemEdit(item.id, name) : undefined
          }
          onInfo={onItemInfo ? () => onItemInfo(item.id) : undefined}
          onExport={onItemExport ? () => onItemExport(item.id) : undefined}
          deleteConfirmationContent={getDeleteConfirmationContent?.(item)}
          deleteConfirmationWarning={getDeleteConfirmationWarning?.(item)}
          selectable={selectionMode}
          checked={selectedIds.has(item.id)}
          onToggleSelect={toggleSelect}
        />
      ))
    ) : (
      <Typography
        sx={{ fontSize: 12.5, color: "text.secondary", px: 3, py: 2 }}
      >
        {emptyText ?? t("common:noItemsInGroup")}
      </Typography>
    );

  return (
    <Box
      data-tour={dataTour}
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
                  : new Set(allItems.map((item) => item.id)),
              )
            }
            slotProps={{ input: { "aria-label": t("common:selectAll") } }}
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
            title={t("common:deleteSelected", { count: selectedIds.size })}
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
          label={title ?? t("common:items")}
          count={totalCount}
          tone={tone}
          actions={
            <>
              {headerActions}
              {onBulkDelete && (
                <Tooltip title={selectTooltip}>
                  <span>
                    <IconButton
                      size="small"
                      aria-label={selectTooltip}
                      disabled={totalCount === 0}
                      onClick={() => {
                        setSelectionMode(true);
                        setOpenGroups((previous) => {
                          const next = { ...previous };
                          Object.keys(groups).forEach((name) => {
                            next[name] = true;
                          });
                          return next;
                        });
                      }}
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

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          px: 1,
        }}
      >
        {!showGroupHeaders && renderItems(groupEntries[0]?.[1] ?? [])}
        {showGroupHeaders &&
          groupEntries.map(([name, items]) => {
            const open = forceOpen || Boolean(openGroups[name]);
            return (
              <Box key={name} sx={{ mb: 0.5 }}>
                <ButtonBase
                  onClick={() => toggleGroup(name)}
                  disabled={forceOpen}
                  aria-expanded={open}
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    gap: 1.5,
                    width: "100%",
                    minHeight: 34,
                    px: 2.5,
                    borderRadius: `${theme.layout.radius.control}px`,
                    textAlign: "left",
                    color: "text.primary",
                    "&:hover": { bgcolor: theme.palette.ui.hover },
                    "&.Mui-disabled": { color: "text.primary" },
                    "&.Mui-focusVisible": {
                      outline: `2px solid ${theme.palette.primary.main}`,
                      outlineOffset: -2,
                    },
                  }}
                >
                  {open ? (
                    <KeyboardArrowDownIcon
                      sx={{ fontSize: 18, color: "text.secondary" }}
                    />
                  ) : (
                    <KeyboardArrowRightIcon
                      sx={{ fontSize: 18, color: "text.secondary" }}
                    />
                  )}
                  <Typography
                    noWrap
                    title={name}
                    sx={{ flex: 1, minWidth: 0, fontSize: 13, fontWeight: 600 }}
                  >
                    {name}
                  </Typography>
                  <Typography
                    component="span"
                    sx={{
                      fontFamily: '"Geist Mono", monospace',
                      fontSize: 11,
                      fontWeight: 500,
                      color: "text.secondary",
                      pr: 1,
                    }}
                  >
                    {items?.length ?? 0}
                  </Typography>
                </ButtonBase>
                <Collapse in={open} timeout="auto">
                  <Box sx={{ pl: 2.5 }}>{renderItems(items ?? [])}</Box>
                </Collapse>
              </Box>
            );
          })}
      </Box>

      {onBulkDelete && (
        <DeleteConfirmationModal
          open={bulkDeleteOpen}
          onClose={() => setBulkDeleteOpen(false)}
          onConfirm={handleBulkDeleteConfirm}
          content={
            getBulkDeleteConfirmationContent
              ? getBulkDeleteConfirmationContent(selectedIds.size)
              : t("common:confirmBulkDeleteItems", { count: selectedIds.size })
          }
          warning={bulkDeleteConfirmationWarning}
        />
      )}
    </Box>
  );
}
