import { useRef, type KeyboardEvent } from "react";
import { Box, Pagination, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import type { DatafileStatus, DatasetEntry } from "../../api/hub";
import HubDownloadStatus from "./HubDownloadStatus";
import { formatBytes } from "./hubUtils";

const COLUMNS = "minmax(0, 1.25fr) minmax(0, 2fr) 156px";
const COLUMNS_WITH_SIZE = "minmax(0, 1.25fr) minmax(0, 2fr) 72px 156px";
const MONO = '"Geist Mono", monospace';

interface HubDatasetRowsProps {
  datasets: DatasetEntry[];
  selectedId: string | null;
  onSelect: (dataset: DatasetEntry) => void;
  statusOf: (dataset: DatasetEntry) => DatafileStatus | null;
  tourId?: string;
  page: number;
  pageCount: number;
  onPageChange: (page: number) => void;
  busy?: boolean;
}

const oneLine = (text?: string) => (text ?? "").replace(/\s+/g, " ").trim();

export default function HubDatasetRows({
  datasets,
  selectedId,
  onSelect,
  statusOf,
  tourId,
  page,
  pageCount,
  onPageChange,
  busy = false,
}: HubDatasetRowsProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common"]);
  const rowsRef = useRef<Array<HTMLDivElement | null>>([]);

  const focusRow = (index: number) => {
    const dataset = datasets[index];
    if (!dataset) return;
    rowsRef.current[index]?.focus();
    onSelect(dataset);
  };

  const onKeyDown = (
    event: KeyboardEvent<HTMLDivElement>,
    dataset: DatasetEntry,
    index: number,
  ) => {
    if (event.target !== event.currentTarget) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onSelect(dataset);
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      focusRow(index + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      focusRow(index - 1);
    }
  };

  const showSize = datasets.some((dataset) => dataset.size_bytes != null);
  const columns = showSize ? COLUMNS_WITH_SIZE : COLUMNS;
  const headers = [
    t("common:name"),
    t("hub:description"),
    ...(showSize ? [t("hub:size")] : []),
    t("hub:status"),
  ];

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
        aria-label={t("hub:datasetsOnSource")}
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
          {headers.map((label) => (
            <Typography
              key={label}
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
        {datasets.map((dataset, index) => {
          const selected = dataset.id === selectedId;
          const status = statusOf(dataset);
          const description = oneLine(dataset.description);
          return (
            <Box
              key={dataset.id}
              ref={(node: HTMLDivElement | null) => {
                rowsRef.current[index] = node;
              }}
              role="row"
              tabIndex={0}
              aria-selected={selected}
              data-tour={dataset.id === tourId ? "hub-iris-card" : undefined}
              onClick={() => onSelect(dataset)}
              onKeyDown={(event: KeyboardEvent<HTMLDivElement>) =>
                onKeyDown(event, dataset, index)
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
              <Typography
                role="gridcell"
                noWrap
                title={dataset.name}
                sx={{
                  fontSize: 13.5,
                  fontWeight: 600,
                  minWidth: 0,
                  color: selected ? "primary.main" : "text.primary",
                }}
              >
                {dataset.name}
              </Typography>
              <Typography
                role="gridcell"
                noWrap
                title={description || undefined}
                sx={{ fontSize: 13, color: "text.secondary", minWidth: 0 }}
              >
                {description}
              </Typography>
              {showSize && (
                <Typography
                  role="gridcell"
                  noWrap
                  sx={{
                    fontSize: 12,
                    color: "text.secondary",
                    fontFamily: MONO,
                  }}
                >
                  {formatBytes(dataset.size_bytes) ?? ""}
                </Typography>
              )}
              <Box role="gridcell" sx={{ minWidth: 0, display: "flex" }}>
                {status && <HubDownloadStatus status={status} />}
              </Box>
            </Box>
          );
        })}
      </Box>
      {pageCount > 1 && (
        <Box
          sx={{
            display: "flex",
            justifyContent: "flex-end",
            px: 3,
            py: 2,
            borderTop: `1px solid ${theme.palette.divider}`,
            bgcolor: "background.box",
          }}
        >
          <Pagination
            size="small"
            count={pageCount}
            page={page + 1}
            disabled={busy}
            siblingCount={1}
            onChange={(_event, value) => onPageChange(value - 1)}
          />
        </Box>
      )}
    </Box>
  );
}
