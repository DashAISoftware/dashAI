import { useMemo, type ReactNode } from "react";
import { Box, Pagination } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import type { DatasetEntry } from "../../api/hub";
import SelectableRowList, {
  RowListAction,
  RowListMono,
  RowListName,
  RowListText,
} from "../shared/SelectableRowList";
import { formatBytes } from "./hubUtils";

interface HubDatasetRowsProps {
  datasets: DatasetEntry[];
  selectedId: string | null;
  onSelect: (dataset: DatasetEntry) => void;
  onOpen?: (dataset: DatasetEntry) => void;
  renderAction: (dataset: DatasetEntry) => ReactNode;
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
  onOpen,
  renderAction,
  tourId,
  page,
  pageCount,
  onPageChange,
  busy = false,
}: HubDatasetRowsProps) {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["hub", "common"]);
  const numberFormat = useMemo(
    () => new Intl.NumberFormat(i18n.language),
    [i18n.language],
  );
  const sizeOf = ({ rows, columns, classes }: DatasetEntry) =>
    [
      rows
        ? t("hub:rowCount", { count: rows, value: numberFormat.format(rows) })
        : "",
      columns
        ? t("hub:columnCount", {
            count: columns,
            value: numberFormat.format(columns),
          })
        : "",
      classes
        ? t("hub:classCount", {
            count: classes,
            value: numberFormat.format(classes),
          })
        : "",
    ]
      .filter(Boolean)
      .join(t("hub:sizeSeparator"));

  const showSize = datasets.some((dataset) => dataset.size_bytes != null);
  const showDescription = datasets.some((dataset) => dataset.description);
  const columns = [
    "minmax(0, 1.3fr)",
    ...(showDescription ? ["minmax(0, 2fr)"] : []),
    ...(showSize ? ["72px"] : []),
    "132px",
  ].join(" ");
  const headers = [
    t("common:name"),
    ...(showDescription ? [t("hub:description")] : []),
    ...(showSize ? [t("hub:size")] : []),
    "",
  ];

  return (
    <SelectableRowList
      rows={datasets}
      rowKey={(dataset) => dataset.id}
      columns={columns}
      headers={headers}
      ariaLabel={t("hub:datasetsOnSource")}
      busy={busy}
      selectedKey={selectedId}
      onSelect={onSelect}
      onOpen={onOpen}
      rowTour={(dataset) =>
        dataset.id === tourId ? "hub-iris-card" : undefined
      }
      renderCells={(dataset, selected) => (
        <>
          <RowListName
            name={dataset.name}
            selected={selected}
            detail={sizeOf(dataset)}
          />
          {showDescription && (
            <RowListText text={oneLine(dataset.description)} />
          )}
          {showSize && (
            <RowListMono text={formatBytes(dataset.size_bytes) ?? ""} />
          )}
          <RowListAction>
            {dataset.id === tourId ? (
              <Box data-tour="hub-dataset-action" sx={{ display: "flex" }}>
                {renderAction(dataset)}
              </Box>
            ) : (
              renderAction(dataset)
            )}
          </RowListAction>
        </>
      )}
      footer={
        pageCount > 1 && (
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
        )
      }
    />
  );
}
