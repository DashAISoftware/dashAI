import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

type RowKey = string | number;

interface SelectableRowListProps<T> {
  rows: T[];
  rowKey: (row: T) => RowKey;
  columns: string;
  headers: string[];
  renderCells: (row: T, selected: boolean) => ReactNode;
  selectedKey: RowKey | null;
  onSelect: (row: T) => void;
  onOpen?: (row: T) => void;
  ariaLabel: string;
  busy?: boolean;
  footer?: ReactNode;
  rowTour?: (row: T) => string | undefined;
}

export function RowListName({
  name,
  selected,
  adornment,
  detail,
}: {
  name: string;
  selected: boolean;
  adornment?: ReactNode;
  detail?: string;
}) {
  return (
    <Box role="gridcell" sx={{ minWidth: 0, py: detail ? 1.5 : 0 }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
        <Typography
          variant="subtitle1"
          noWrap
          title={name}
          sx={{
            fontWeight: 600,
            color: selected ? "primary.main" : "text.primary",
          }}
        >
          {name}
        </Typography>
        {adornment}
      </Box>
      {detail && (
        <Typography
          variant="subtitle2"
          noWrap
          title={detail}
          sx={{ color: "text.secondary" }}
        >
          {detail}
        </Typography>
      )}
    </Box>
  );
}

export function RowListText({ text }: { text?: string | null }) {
  return (
    <Typography
      variant="subtitle2"
      role="gridcell"
      noWrap
      title={text || undefined}
      sx={{ color: "text.secondary", minWidth: 0 }}
    >
      {text}
    </Typography>
  );
}

export function RowListMono({ text }: { text?: string | null }) {
  return (
    <Typography
      component="p"
      variant="code"
      role="gridcell"
      noWrap
      sx={{
        color: "text.secondary",
      }}
    >
      {text ?? ""}
    </Typography>
  );
}

export function RowListAction({ children }: { children?: ReactNode }) {
  return (
    <Box
      role="gridcell"
      sx={{ display: "flex", justifyContent: "flex-end", minWidth: 0 }}
    >
      {children}
    </Box>
  );
}

export default function SelectableRowList<T>({
  rows,
  rowKey,
  columns,
  headers,
  renderCells,
  selectedKey,
  onSelect,
  onOpen,
  ariaLabel,
  busy = false,
  footer,
  rowTour,
}: SelectableRowListProps<T>) {
  const theme = useTheme();
  const rowsRef = useRef<Array<HTMLDivElement | null>>([]);

  const focusRow = (index: number) => {
    const row = rows[index];
    if (!row) return;
    rowsRef.current[index]?.focus();
    onSelect(row);
  };

  const onKeyDown = (
    event: KeyboardEvent<HTMLDivElement>,
    row: T,
    index: number,
  ) => {
    if (event.target !== event.currentTarget) return;
    if (event.key === "Enter") {
      event.preventDefault();
      if (onOpen) onOpen(row);
      else onSelect(row);
    } else if (event.key === " ") {
      event.preventDefault();
      onSelect(row);
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      focusRow(index + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      focusRow(index - 1);
    }
  };

  return (
    <Box
      sx={{
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        bgcolor: "background.paper",
      }}
    >
      <Box
        role="grid"
        aria-label={ariaLabel}
        aria-busy={busy || undefined}
        sx={{
          opacity: busy ? 0.55 : 1,
          transition: `opacity ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
        }}
      >
        <Box
          role="row"
          sx={{
            display: "grid",
            gridTemplateColumns: columns,
            alignItems: "center",
            columnGap: 4,
            minHeight: 34,
            px: 4,
            bgcolor: "background.box",
            borderBottom: `1px solid ${theme.palette.divider}`,
          }}
        >
          {headers.map((label, index) => (
            <Typography
              key={index}
              role="columnheader"
              variant="sectionLabel"
              color="text.secondary"
              align="center"
              noWrap
            >
              {label}
            </Typography>
          ))}
        </Box>
        {rows.map((row, index) => {
          const key = rowKey(row);
          const selected = key === selectedKey;
          return (
            <Box
              key={key}
              ref={(node: HTMLDivElement | null) => {
                rowsRef.current[index] = node;
              }}
              role="row"
              tabIndex={0}
              aria-selected={selected}
              data-tour={rowTour?.(row)}
              onClick={() => onSelect(row)}
              onDoubleClick={onOpen ? () => onOpen(row) : undefined}
              onKeyDown={(event: KeyboardEvent<HTMLDivElement>) =>
                onKeyDown(event, row, index)
              }
              sx={{
                display: "grid",
                gridTemplateColumns: columns,
                alignItems: "center",
                columnGap: 4,
                minHeight: 46,
                px: 4,
                cursor: "pointer",
                userSelect: "none",
                borderTop:
                  index === 0 ? "none" : `1px solid ${theme.palette.divider}`,
                bgcolor: selected
                  ? alpha(theme.palette.primary.main, 0.08)
                  : "transparent",
                boxShadow: selected
                  ? `inset 3px 0 0 ${theme.palette.primary.main}`
                  : "none",
                transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
                "&:hover": {
                  bgcolor: selected
                    ? alpha(theme.palette.primary.main, 0.1)
                    : theme.palette.action.hover,
                },
                "&:focus-visible": {
                  outline: `2px solid ${theme.palette.primary.main}`,
                  outlineOffset: -2,
                },
              }}
            >
              {renderCells(row, selected)}
            </Box>
          );
        })}
      </Box>
      {footer}
    </Box>
  );
}
