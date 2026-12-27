import {
  forwardRef,
  useEffect,
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
} from "react";
import { Box, Checkbox, TextField, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import ItemMenu from "./ItemMenu";

type ItemId = string | number;

export interface ItemBoxProps {
  isSelected?: boolean;
  name: string;
  description?: string;
  id: ItemId;
  onClick?: () => void;
  onDelete?: () => void;
  onEdit?: (name: string) => Promise<unknown> | unknown;
  onInfo?: () => void;
  onMove?: () => void;
  onExport?: () => void;
  deleteConfirmationContent?: string;
  deleteConfirmationWarning?: string;
  selectable?: boolean;
  checked?: boolean;
  onToggleSelect?: (id: ItemId) => void;
}

const ItemBox = forwardRef<HTMLDivElement, ItemBoxProps>(function ItemBox(
  {
    isSelected = false,
    name,
    description,
    id,
    onClick,
    onDelete,
    onEdit,
    onInfo,
    onMove,
    onExport,
    deleteConfirmationContent,
    deleteConfirmationWarning,
    selectable = false,
    checked = false,
    onToggleSelect,
  },
  ref,
) {
  const theme = useTheme();
  const [isEditing, setIsEditing] = useState(false);
  const [editedName, setEditedName] = useState(name);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!isEditing) setEditedName(name);
  }, [name, isEditing]);

  useEffect(() => {
    if (isEditing && inputRef.current) inputRef.current.focus();
  }, [isEditing]);

  const commit = async () => {
    const next = editedName.trim();
    if (next && next !== name && onEdit) {
      try {
        await onEdit(next);
      } catch {
        setEditedName(name);
      }
    } else {
      setEditedName(name);
    }
    setIsEditing(false);
  };

  const handleInputKeyDown = async (event: KeyboardEvent<HTMLDivElement>) => {
    event.stopPropagation();
    if (event.key === "Enter") await commit();
    if (event.key === "Escape") {
      setIsEditing(false);
      setEditedName(name);
    }
  };

  const handleBlur = async (event: FocusEvent<HTMLInputElement>) => {
    const next = event.relatedTarget as HTMLElement | null;
    if (
      next &&
      (next.closest("#dataset-menu") || next.closest(".MuiMenu-root"))
    )
      return;
    await commit();
  };

  const activate = () => {
    if (selectable) {
      onToggleSelect?.(id);
      return;
    }
    if (isSelected || isEditing) return;
    onClick?.();
  };

  const interactive = selectable || !(isSelected || isEditing);

  return (
    <Box
      ref={ref}
      role="button"
      tabIndex={isEditing ? -1 : 0}
      aria-current={isSelected ? "true" : undefined}
      aria-pressed={selectable ? checked : undefined}
      onClick={activate}
      onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
        if (event.target !== event.currentTarget) return;
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          activate();
        }
      }}
      sx={{
        position: "relative",
        display: "flex",
        alignItems: "center",
        gap: 1,
        minHeight: 46,
        mx: 2,
        my: 0.25,
        pl: 3,
        pr: 1,
        py: 1,
        borderRadius: `${theme.layout.radius.surface}px`,
        cursor: interactive ? "pointer" : "default",
        bgcolor: isSelected
          ? alpha(theme.palette.primary.main, 0.1)
          : "transparent",
        transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
        "&:hover": {
          bgcolor: isSelected
            ? alpha(theme.palette.primary.main, 0.12)
            : theme.palette.action.hover,
        },
        "&:focus-visible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: -2,
        },
      }}
    >
      {selectable && (
        <Checkbox
          checked={checked}
          onChange={() => onToggleSelect?.(id)}
          onClick={(event) => event.stopPropagation()}
          size="small"
          tabIndex={-1}
          sx={{ p: 0.5, ml: -1 }}
        />
      )}
      <Box sx={{ flex: 1, minWidth: 0 }}>
        {isEditing ? (
          <TextField
            inputRef={inputRef}
            value={editedName}
            onChange={(event) => setEditedName(event.target.value)}
            onKeyDown={handleInputKeyDown}
            onBlur={handleBlur}
            onClick={(event) => event.stopPropagation()}
            size="small"
            variant="outlined"
            fullWidth
            sx={{
              "& .MuiInputBase-input": {
                fontSize: "subtitle1.fontSize",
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
            sx={{
              lineHeight: 1.35,
              fontWeight: isSelected ? 500 : 400,
              color: isSelected ? "primary.main" : "text.primary",
            }}
          >
            {editedName}
          </Typography>
        )}
        {description ? (
          <Typography
            variant="body2"
            noWrap
            sx={{ lineHeight: 1.4, color: "text.secondary" }}
          >
            {description}
          </Typography>
        ) : null}
      </Box>
      {!selectable && (
        <ItemMenu
          itemId={id}
          onInfo={onInfo}
          onMove={onMove}
          onExport={onExport}
          onDelete={onDelete}
          onEdit={onEdit ? () => setIsEditing(true) : undefined}
          deleteConfirmationContent={deleteConfirmationContent}
          deleteConfirmationWarning={deleteConfirmationWarning}
        />
      )}
    </Box>
  );
});

export default ItemBox;
