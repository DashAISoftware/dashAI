import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";

import DatasetTableView from "../notebooks/dataset/DatasetTable";
import DatasetAutocompleteView from "../notebooks/notebookCreation/DatasetAutocomplete";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import DatasetSheet, { type SheetDataset } from "../shared/DatasetSheet";
import SpecSheet from "../shared/SpecSheet";
import SegmentedControl from "../shared/SegmentedControl";
import TagChipList from "../shared/TagChip";
import { InfoHeading } from "../models/session/InfoSheet";
import {
  getTableRows,
  getTableRowsFiltered,
  getTableTypes,
  type ITableSource,
} from "../../api/datasets";
import { getPredictionSplits } from "../../api/predict";
import { useSessionRoleColumns as useSessionRoleColumnsJs } from "../../hooks/useTaskMetadata";

export interface SelectableDataset extends SheetDataset {
  file_path: string;
}

interface RoleColumns {
  name: string;
  label: string;
  columns: string[];
}

interface FilterModel {
  items?: unknown[];
}

type FetchPage = (
  page: number,
  pageSize: number,
  filterModel?: FilterModel,
  sortModel?: object[],
) => Promise<{ rows: unknown[]; total: number }>;

const useSessionRoleColumns = useSessionRoleColumnsJs as unknown as (
  session: unknown,
) => RoleColumns[];

const DatasetTable = DatasetTableView as unknown as ComponentType<{
  fetchPage: FetchPage;
  initialPageSize: number;
  tableSource: ITableSource;
  columnTypes: object;
  showExportButton: boolean;
}>;

const DatasetAutocomplete =
  DatasetAutocompleteView as unknown as ComponentType<{
    datasets: SelectableDataset[];
    selectedDataset: SelectableDataset | null;
    setSelectedDataset: (dataset: SelectableDataset | null) => void;
    showDetails: boolean;
    compact: boolean;
  }>;

interface DatasetSelectorProps {
  experiment: unknown;
  datasets: SelectableDataset[];
  selectedDataset: SelectableDataset | null;
  setSelectedDataset: (dataset: SelectableDataset | null) => void;
  actionSlot?: ReactNode;
  runId?: number | null;
  onSplitChange?: ((split: string) => void) | null;
}

export default function DatasetSelector({
  experiment,
  datasets,
  selectedDataset,
  setSelectedDataset,
  actionSlot = null,
  runId = null,
  onSplitChange = null,
}: DatasetSelectorProps) {
  const theme = useTheme();
  const { t } = useTranslation(["prediction", "common", "datasets"]);
  const roleColumns = useSessionRoleColumns(experiment);
  const [columnTypes, setColumnTypes] = useState<object>({});
  const [splits, setSplits] = useState<{ name: string; rows?: number }[]>([]);
  const [trainingDatasetId, setTrainingDatasetId] = useState<number | null>(
    null,
  );
  const [split, setSplit] = useState("all");
  const selectedDatasetId = selectedDataset?.id ?? null;
  const selectedTable = useMemo<ITableSource | null>(
    () =>
      selectedDatasetId == null
        ? null
        : { source: "dataset", id: selectedDatasetId },
    [selectedDatasetId],
  );

  useEffect(() => {
    if (!selectedTable) return;
    getTableTypes(selectedTable)
      .then(setColumnTypes)
      .catch(() => {});
  }, [selectedTable]);

  useEffect(() => {
    if (!runId) return undefined;
    let cancelled = false;
    getPredictionSplits(runId)
      .then(({ splits: runSplits, trainingDatasetId: datasetId }) => {
        if (cancelled) return;
        setSplits(runSplits);
        setTrainingDatasetId(datasetId);
        if (!runSplits.some(({ name }) => name === "all")) {
          setSplit(runSplits[0]?.name ?? "all");
        }
      })
      .catch((error) => {
        console.error("Error fetching prediction splits", error);
      });
    return () => {
      cancelled = true;
    };
  }, [runId]);

  const isTrainingDataset =
    selectedDataset != null &&
    trainingDatasetId != null &&
    selectedDataset.id === trainingDatasetId;
  const showSplitSelector = isTrainingDataset && splits.length > 0;
  const offersWholeDataset = splits.some(({ name }) => name === "all");
  const effectiveSplit = showSplitSelector ? split : "all";
  const rowsInSplit = splits.find((s) => s.name === effectiveSplit)?.rows;

  useEffect(() => {
    onSplitChange?.(effectiveSplit);
  }, [effectiveSplit, onSplitChange]);

  const fetchDatasetPage = useCallback<FetchPage>(
    async (page, pageSize, filterModel, sortModel) => {
      if (!selectedTable) return { rows: [], total: 0 };
      const hasFilters =
        (filterModel?.items?.length ?? 0) > 0 ||
        (sortModel != null && sortModel.length > 0);
      const data = hasFilters
        ? await getTableRowsFiltered(
            selectedTable,
            page,
            pageSize,
            filterModel,
            sortModel,
          )
        : await getTableRows(selectedTable, page, pageSize);
      return { rows: data.rows ?? [], total: data.total ?? 0 };
    },
    [selectedTable],
  );

  const splitLabel = (name: string) =>
    t(`common:${name === "val" ? "validation" : name}`, {
      defaultValue: name,
    });

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
      <FormSchemaFieldCard
        label={t("prediction:label.selectDataset")}
        description={t("prediction:label.selectDatasetHint")}
      >
        <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <DatasetAutocomplete
              datasets={datasets}
              selectedDataset={selectedDataset}
              setSelectedDataset={setSelectedDataset}
              showDetails={false}
              compact
            />
          </Box>
          {actionSlot}
        </Box>
      </FormSchemaFieldCard>

      {selectedDataset && <DatasetSheet dataset={selectedDataset} />}

      {showSplitSelector && (
        <FormSchemaFieldCard
          label={t("prediction:label.datasetSplit")}
          description={
            offersWholeDataset
              ? t("prediction:label.datasetSplitDescription")
              : t("prediction:label.datasetSplitForwardOnly")
          }
        >
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 3,
            }}
          >
            <Box sx={{ width: Math.min(110 * splits.length, 440) }}>
              <SegmentedControl
                ariaLabel={t("prediction:label.datasetSplit")}
                value={split}
                onChange={setSplit}
                options={splits.map(({ name }) => ({
                  value: name,
                  label: splitLabel(name),
                }))}
              />
            </Box>
            {rowsInSplit != null && (
              <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
                {t("prediction:label.rowsToPredict", { count: rowsInSplit })}
              </Typography>
            )}
          </Box>
        </FormSchemaFieldCard>
      )}

      {selectedDataset && roleColumns.length > 0 && (
        <SpecSheet
          title={t("prediction:label.predictionInfo")}
          Icon={InfoOutlinedIcon}
          iconColor={theme.palette.primary.main}
          cells={roleColumns.map((role) => ({
            key: role.name,
            label: role.label,
            value: <TagChipList tags={role.columns} sx={{ pt: 0.5 }} />,
            wide: true,
          }))}
        />
      )}

      {selectedTable && (
        <Box>
          <InfoHeading>{t("datasets:label.datasetPreview")}</InfoHeading>
          <DatasetTable
            fetchPage={fetchDatasetPage}
            initialPageSize={5}
            tableSource={selectedTable}
            columnTypes={columnTypes}
            showExportButton={false}
          />
        </Box>
      )}
    </Box>
  );
}
