import { useEffect, useRef, useState } from "react";
import {
  Box,
  Checkbox,
  Collapse,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { LoadingButton } from "@mui/lab";
import { useTheme } from "@mui/material/styles";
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

export interface CollapsibleListItem {
  id: ItemId;
  name: string;
  description?: string;
}

interface CollapsibleListProps<T extends CollapsibleListItem> {
  items?: T[];
  selectedItemId?: ItemId | null;
  onItemClick: (id: ItemId) => void;
  onItemDelete: (id: ItemId) => void;
  onItemEdit?: (id: ItemId, name: string) => Promise<unknown> | unknown;
  onItemInfo?: (id: ItemId) => void;
  defaultOpen?: boolean;
  collapsible?: boolean;
  title?: string;
  tone?: string;
  getItemDescription?: (item: T) => string;
  getDeleteConfirmationContent?: (item: T) => string;
  getDeleteConfirmationWarning?: (item: T) => string | undefined;
  onBulkDelete?: (ids: ItemId[]) => Promise<boolean | void> | boolean | void;
  selectItemsTooltip?: string;
  getBulkDeleteConfirmationContent?: (count: number) => string;
  bulkDeleteConfirmationWarning?: string;
  emptyText?: string;
  dataTour?: string;
}

export default function CollapsibleList<T extends CollapsibleListItem>({
  items = [],
  selectedItemId,
  onItemClick,
  onItemDelete,
  onItemEdit,
  onItemInfo,
  defaultOpen = true,
  collapsible = true,
  title,
  tone,
  getItemDescription,
  getDeleteConfirmationContent,
  getDeleteConfirmationWarning,
  onBulkDelete,
  selectItemsTooltip,
  getBulkDeleteConfirmationContent,
  bulkDeleteConfirmationWarning,
  emptyText,
  dataTour,
}: CollapsibleListProps<T>) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const [open, setOpen] = useState(defaultOpen);
  const count = items.length;
  const prevCountRef = useRef(count);
  const lastItemRef = useRef<HTMLDivElement | null>(null);
  const [selectionMode, setSelectionMode] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<ItemId>>(() => new Set());
  const [bulkDeleteOpen, setBulkDeleteOpen] = useState(false);
  const [bulkDeleting, setBulkDeleting] = useState(false);

  useEffect(() => {
    const prevCount = prevCountRef.current;
    if (count > prevCount && prevCount > 0) {
      setOpen(true);
      setTimeout(() => {
        lastItemRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "nearest",
        });
      }, 300);
    }
    prevCountRef.current = count;
  }, [count]);

  const toggleSelect = (id: ItemId) =>
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const allSelected =
    count > 0 && items.every((item) => selectedIds.has(item.id));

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
  const shown = collapsible ? open : true;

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
                allSelected ? new Set() : new Set(items.map((item) => item.id)),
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
          label={title ?? t("common:availableItems")}
          count={count}
          tone={tone}
          onClick={collapsible ? () => setOpen((value) => !value) : undefined}
          expanded={collapsible ? open : undefined}
          actions={
            <>
              {onBulkDelete && (
                <Tooltip title={selectTooltip}>
                  <span>
                    <IconButton
                      size="small"
                      aria-label={selectTooltip}
                      disabled={count === 0}
                      onClick={() => setSelectionMode(true)}
                      sx={{ color: "text.secondary" }}
                    >
                      <ChecklistIcon sx={{ fontSize: 18 }} />
                    </IconButton>
                  </span>
                </Tooltip>
              )}
              {collapsible && (
                <IconButton
                  size="small"
                  aria-label={title}
                  aria-expanded={open}
                  onClick={() => setOpen((value) => !value)}
                  sx={{ color: "text.secondary" }}
                >
                  {open ? (
                    <KeyboardArrowDownIcon sx={{ fontSize: 18 }} />
                  ) : (
                    <KeyboardArrowRightIcon sx={{ fontSize: 18 }} />
                  )}
                </IconButton>
              )}
            </>
          }
        />
      )}

      <Collapse
        in={shown}
        timeout="auto"
        sx={{
          minHeight: 0,
          overflowY: "auto",
        }}
      >
        <Box sx={{ pt: 0.5, px: 1 }}>
          {count ? (
            items.map((item, index) => (
              <ItemBox
                key={item.id ?? item.name}
                ref={index === count - 1 ? lastItemRef : null}
                isSelected={item.id === selectedItemId}
                name={item.name}
                description={
                  getItemDescription
                    ? getItemDescription(item)
                    : item.description || ""
                }
                id={item.id}
                onClick={() => onItemClick(item.id)}
                onDelete={() => onItemDelete(item.id)}
                onEdit={
                  onItemEdit
                    ? (name: string) => onItemEdit(item.id, name)
                    : undefined
                }
                onInfo={onItemInfo ? () => onItemInfo(item.id) : undefined}
                deleteConfirmationContent={getDeleteConfirmationContent?.(item)}
                deleteConfirmationWarning={getDeleteConfirmationWarning?.(item)}
                selectable={selectionMode}
                checked={selectedIds.has(item.id)}
                onToggleSelect={toggleSelect}
              />
            ))
          ) : (
            <Typography
              variant="subtitle2"
              sx={{ color: "text.secondary", px: 3, py: 2 }}
            >
              {emptyText ?? t("common:noItemsAvailable")}
            </Typography>
          )}
        </Box>
      </Collapse>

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
