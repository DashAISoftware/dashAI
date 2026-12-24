import { useEffect, useState, type ComponentType, type ReactNode } from "react";
import {
  Box,
  FormControlLabel,
  Link,
  Slider,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useSnackbar } from "notistack";
import { Link as RouterLink } from "react-router-dom";
import { Trans, useTranslation } from "react-i18next";

import {
  getDatasets as getDatasetsRequest,
  getDatasetInfo,
  getDatasetTypes,
  getDatasetSample,
  getTableRows,
  getTableTypes,
} from "../../api/datasets";
import {
  getExplainableSplits as getExplainableSplitsRequest,
  getValidDatasets as getValidDatasetsRequest,
  type IExplainableSplit,
} from "../../api/explainer";
import { getRunById } from "../../api/run";
import { getModelSessionById } from "../../api/modelSession";
import LeanDatasetTableView from "../shared/leanDatasetTable/LeanDatasetTable";
import ManualInputView from "../predictions/ManualInput";
import NoteBox from "../notebooks/NoteBox";
import DatasetAutocompleteView from "../notebooks/notebookCreation/DatasetAutocomplete";
import Callout from "../shared/Callout";
import DatasetSheet from "../shared/DatasetSheet";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import SegmentedControl from "../shared/SegmentedControl";
import { InfoHeading } from "../models/session/InfoSheet";
import ExplainerSourceToggle from "./ExplainerSourceToggle";
import RowSelectionModeToggle from "./RowSelectionModeToggle";
import ExplanationInfo from "./ExplanationInfo";
import {
  TaskMetadataError,
  fetchTaskMetadata as fetchTaskMetadataJs,
} from "../../hooks/useTaskMetadata";
import { sessionColumns as sessionColumnsJs } from "../models/modelSession/columnRoles";
import { getApiDetail as getApiDetailJs } from "../../utils/apiError";

type Source = "dataset" | "manual";
type RowMode = "percentage" | "manual";

interface ExplainDataset {
  id: number;
  name: string;
  file_path: string;
  task?: string | null;
  created?: string;
  total_rows?: number | null;
  total_columns?: number | null;
}

interface ExplainerDraft {
  run_id?: number | string;
  [key: string]: unknown;
}

interface SelectDatasetStepProps {
  newExpl: ExplainerDraft;
  setNewExpl: (update: (prev: ExplainerDraft) => ExplainerDraft) => void;
  setNextEnabled: (enabled: boolean) => void;
}

const fetchTaskMetadata = fetchTaskMetadataJs as unknown as (
  taskName: string,
) => Promise<unknown>;
const sessionColumns = sessionColumnsJs as unknown as (
  session: unknown,
  metadata: unknown,
) => { rawInputs: string[]; outputs: string[] };
const getApiDetail = getApiDetailJs as unknown as (
  error: unknown,
  fallback: string,
) => string;

const LeanDatasetTable = LeanDatasetTableView as unknown as ComponentType<{
  fetchPage: (
    page: number,
    pageSize: number,
  ) => Promise<{ rows: unknown[]; total: number }>;
  initialPageSize: number;
  columnTypes: object;
  tableSource: { source: "dataset"; id: number };
  datasetName: string;
  showExportButton: boolean;
  enableRowSelection: boolean;
  selectedRowIndices: Set<number>;
  onRowSelectionChange: (indices: Set<number>) => void;
}>;

const ManualInput = ManualInputView as unknown as ComponentType<{
  inputColumns: string[];
  loading: boolean;
  types: object;
  sample: object | null;
  manualInputData: object[];
  setManualInputData: (rows: object[]) => void;
  showTarget: boolean;
  title: string;
  subtitle: string;
}>;

const DatasetAutocomplete =
  DatasetAutocompleteView as unknown as ComponentType<{
    datasets: ExplainDataset[];
    selectedDataset: ExplainDataset | null;
    setSelectedDataset: (dataset: ExplainDataset | null) => void;
    showDetails: boolean;
    compact: boolean;
  }>;

function SubLabel({ children }: { children: ReactNode }) {
  return (
    <Typography
      variant="subtitle2"
      sx={{ fontWeight: 600, color: "text.secondary", mb: 1.5 }}
    >
      {children}
    </Typography>
  );
}

export default function SelectDatasetStep({
  newExpl,
  setNewExpl,
  setNextEnabled,
}: SelectDatasetStepProps) {
  const theme = useTheme();
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["explainers", "common", "datasets"]);

  const [source, setSource] = useState<Source>("dataset");

  const [datasets, setDatasets] = useState<ExplainDataset[]>([]);
  const [loadingDatasets, setLoadingDatasets] = useState(true);
  const [requestError, setRequestError] = useState(false);
  const [selectedDataset, setSelectedDataset] = useState<ExplainDataset | null>(
    null,
  );
  const [isValidDataset, setIsValidDataset] = useState(false);
  const [totalRows, setTotalRows] = useState(0);
  const [columnTypes, setColumnTypes] = useState<object>({});

  const [inputColumns, setInputColumns] = useState<string[]>([]);
  const [outputColumns, setOutputColumns] = useState<string[]>([]);
  const [trainingDatasetId, setTrainingDatasetId] = useState<number | null>(
    null,
  );
  const [unavailableTask, setUnavailableTask] = useState<string | null>(null);
  const [explainableSplits, setExplainableSplits] = useState<
    IExplainableSplit[]
  >([]);

  const [rowMode, setRowMode] = useState<RowMode>("percentage");
  const [split, setSplit] = useState("test");
  const [percentage, setPercentage] = useState<number | "">(20);
  const [shuffle, setShuffle] = useState(false);
  const [selectedRowIndices, setSelectedRowIndices] = useState<Set<number>>(
    () => new Set(),
  );

  const [manualTypes, setManualTypes] = useState<object>({});
  const [manualSample, setManualSample] = useState<object | null>(null);
  const [loadingManual, setLoadingManual] = useState(false);
  const [manualRows, setManualRows] = useState<object[]>([]);

  const runId = newExpl.run_id;

  useEffect(() => {
    const fetchDatasets = async () => {
      if (!runId) return;
      setLoadingDatasets(true);
      try {
        const [all, validIds] = await Promise.all([
          getDatasetsRequest(),
          getValidDatasetsRequest(Number(runId)),
        ]);
        const validIdSet = new Set(validIds.map(String));
        setDatasets(
          (all as unknown as ExplainDataset[]).filter((ds) =>
            validIdSet.has(String(ds.id)),
          ),
        );
      } catch (error) {
        enqueueSnackbar(
          getApiDetail(error, t("explainers:error.fetchDatasets")),
          { variant: "error" },
        );
        setRequestError(true);
        console.error("Error fetching datasets", error);
      } finally {
        setLoadingDatasets(false);
      }
    };
    fetchDatasets();
  }, [runId]);

  useEffect(() => {
    const fetchRunInfo = async () => {
      if (!runId) return;
      setUnavailableTask(null);
      try {
        const run = await getRunById(String(runId));
        const session = await getModelSessionById(String(run.model_session_id));
        const columns = sessionColumns(
          session,
          await fetchTaskMetadata(session.task_name),
        );
        setInputColumns(columns.rawInputs);
        setOutputColumns(columns.outputs);
        setTrainingDatasetId(
          (session as unknown as { dataset_id: number }).dataset_id,
        );
        const splits = await getExplainableSplitsRequest(Number(runId));
        setExplainableSplits(splits);
        if (splits.length > 0 && !splits.some((s) => s.name === split)) {
          setSplit(splits[0].name);
        }
      } catch (error) {
        if (error instanceof TaskMetadataError) {
          setUnavailableTask(
            (error as TaskMetadataError & { taskName: string }).taskName,
          );
        }
        console.error(`Error fetching run info for ${runId}`, error);
      }
    };
    fetchRunInfo();
  }, [runId]);

  useEffect(() => {
    const onDatasetSelected = async () => {
      setSelectedRowIndices(new Set());
      if (!selectedDataset) {
        setIsValidDataset(false);
        return;
      }
      setIsValidDataset(true);
      try {
        const [info, types] = await Promise.all([
          getDatasetInfo(selectedDataset.id),
          getTableTypes({ source: "dataset", id: selectedDataset.id }),
        ]);
        setTotalRows((info as { total_rows?: number }).total_rows ?? 0);
        setColumnTypes(types ?? {});
      } catch (error) {
        enqueueSnackbar(t("explainers:error.validateDataset"), {
          variant: "error",
        });
        console.error("Error loading dataset info", error);
      }
    };
    onDatasetSelected();
  }, [selectedDataset]);

  useEffect(() => {
    const loadManualSchema = async () => {
      if (source !== "manual" || !trainingDatasetId || manualSample) return;
      setLoadingManual(true);
      try {
        const [types, sample] = await Promise.all([
          getDatasetTypes(trainingDatasetId),
          getDatasetSample(trainingDatasetId),
        ]);
        setManualTypes(types);
        setManualSample(sample);
      } catch (error) {
        enqueueSnackbar(t("explainers:error.validateDataset"), {
          variant: "error",
        });
        console.error("Error loading manual input schema", error);
      } finally {
        setLoadingManual(false);
      }
    };
    loadManualSchema();
  }, [source, trainingDatasetId]);

  const isSessionDataset =
    selectedDataset != null && selectedDataset.id === trainingDatasetId;
  const effectiveSplit = isSessionDataset ? split : "all";

  useEffect(() => {
    if (source === "manual") {
      setNewExpl((prev) => ({
        ...prev,
        dataset_id: trainingDatasetId,
        scope: { mode: "manual" },
        manual_input: manualRows,
      }));
      return;
    }

    const scope =
      rowMode === "manual"
        ? {
            mode: "rows",
            row_indexes: [...selectedRowIndices].sort((a, b) => a - b),
          }
        : {
            mode: "split",
            split: effectiveSplit,
            percentage,
            shuffle,
          };

    setNewExpl((prev) => ({
      ...prev,
      dataset_id: selectedDataset?.id ?? null,
      scope,
      manual_input: null,
    }));
  }, [
    source,
    rowMode,
    split,
    percentage,
    shuffle,
    selectedRowIndices,
    selectedDataset,
    manualRows,
    trainingDatasetId,
    effectiveSplit,
    setNewExpl,
  ]);

  const datasetReady = Boolean(selectedDataset) && isValidDataset;
  const dataValid =
    source === "manual"
      ? Boolean(manualSample) && manualRows.length > 0
      : rowMode === "manual"
        ? datasetReady && selectedRowIndices.size > 0
        : datasetReady;

  useEffect(() => {
    setNextEnabled(dataValid);
  }, [dataValid]);

  const rowsInSplit =
    explainableSplits.find((s) => s.name === effectiveSplit)?.rows ?? totalRows;
  const percentValue = typeof percentage === "number" ? percentage : 0;
  const rowsSelectedByPercentage =
    percentValue > 0
      ? Math.max(1, Math.round((percentValue / 100) * rowsInSplit))
      : 1;

  const datasetFetchPage = async (page: number, pageSize: number) =>
    selectedDataset
      ? getTableRows(
          { source: "dataset", id: selectedDataset.id },
          page,
          pageSize,
        )
      : { rows: [], total: 0 };

  const splitLabel = (name: string) =>
    t(`common:${name === "val" ? "validation" : name}`, {
      defaultValue: name,
    });

  return (
    <Box
      sx={{ width: "100%", display: "flex", flexDirection: "column", gap: 3 }}
    >
      {unavailableTask && (
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineRoundedIcon}
          title={t("explainers:error.taskNotAvailable", {
            task: unavailableTask,
          })}
        />
      )}
      <ExplainerSourceToggle source={source} onChange={setSource} />

      {source === "manual" ? (
        <ManualInput
          inputColumns={inputColumns}
          loading={loadingManual}
          types={manualTypes}
          sample={manualSample}
          manualInputData={manualRows}
          setManualInputData={setManualRows}
          showTarget={false}
          title={t("explainers:label.enterInstancesManually")}
          subtitle={t("explainers:label.manualInputDescription")}
        />
      ) : (
        <>
          {datasets.length === 0 && !loadingDatasets && !requestError && (
            <Callout
              tone={theme.palette.warning.main}
              Icon={WarningAmberRoundedIcon}
              title={
                <Trans i18nKey="explainers:label.noDatasetsAvailable">
                  <Box component="span" sx={{ display: "block" }}>
                    There are no datasets available.
                  </Box>
                  Go to
                  <Link component={RouterLink} to="/app/data?action=upload">
                    data tab
                  </Link>
                  to upload one first.
                </Trans>
              }
            />
          )}

          <FormSchemaFieldCard
            label={t("explainers:label.selectDatasetToExplain")}
            description={t("explainers:label.selectDatasetToExplainHint")}
          >
            <DatasetAutocomplete
              datasets={datasets}
              selectedDataset={selectedDataset}
              setSelectedDataset={setSelectedDataset}
              showDetails={false}
              compact
            />
          </FormSchemaFieldCard>

          {selectedDataset && <DatasetSheet dataset={selectedDataset} />}

          {datasetReady && selectedDataset && (
            <>
              <ExplanationInfo
                inputColumns={inputColumns}
                outputColumns={outputColumns}
              />

              <FormSchemaFieldCard
                label={t("explainers:label.rowSelectionMode")}
              >
                <RowSelectionModeToggle mode={rowMode} onChange={setRowMode} />
                {rowMode === "percentage" && (
                  <Box
                    sx={{
                      display: "flex",
                      flexDirection: "column",
                      gap: 3,
                      mt: 3,
                    }}
                  >
                    {isSessionDataset && explainableSplits.length > 0 && (
                      <Box>
                        <SubLabel>
                          {t("explainers:label.datasetSplit")}
                        </SubLabel>
                        <Box
                          sx={{
                            maxWidth: Math.min(
                              110 * explainableSplits.length,
                              440,
                            ),
                          }}
                        >
                          <SegmentedControl
                            ariaLabel={t("explainers:label.datasetSplit")}
                            value={split}
                            onChange={setSplit}
                            options={explainableSplits.map(({ name }) => ({
                              value: name,
                              label: splitLabel(name),
                            }))}
                          />
                        </Box>
                      </Box>
                    )}
                    <Box>
                      <SubLabel>
                        {t("explainers:label.percentageOfSplitToUse")}
                      </SubLabel>
                      <Box
                        sx={{ display: "flex", alignItems: "center", gap: 4 }}
                      >
                        <Slider
                          value={percentValue}
                          onChange={(_e, v) => setPercentage(v as number)}
                          valueLabelDisplay="auto"
                          step={1}
                          marks={[
                            { value: 0, label: "0%" },
                            { value: 25, label: "25%" },
                            { value: 50, label: "50%" },
                            { value: 75, label: "75%" },
                            { value: 100, label: "100%" },
                          ]}
                          min={0}
                          max={100}
                          sx={{ flex: 1, mx: 2 }}
                        />
                        <TextField
                          label="%"
                          type="number"
                          size="small"
                          value={percentage}
                          onChange={(e) => {
                            const val =
                              e.target.value === ""
                                ? ""
                                : Number(e.target.value);
                            if (val === "" || (val >= 0 && val <= 100)) {
                              setPercentage(val);
                            }
                          }}
                          slotProps={{ htmlInput: { min: 0, max: 100 } }}
                          sx={{ width: 80 }}
                        />
                      </Box>
                    </Box>
                    <FormControlLabel
                      control={
                        <Switch
                          checked={shuffle}
                          onChange={(e) => setShuffle(e.target.checked)}
                        />
                      }
                      label={t("explainers:label.shuffleRows")}
                      slotProps={{ typography: { variant: "subtitle1" } }}
                    />
                  </Box>
                )}
                <Typography
                  variant="subtitle2"
                  sx={{ mt: 3, color: "text.secondary" }}
                >
                  {rowMode === "percentage"
                    ? t("explainers:label.rowsSelectedOf", {
                        selected: rowsSelectedByPercentage,
                        total: rowsInSplit,
                      })
                    : t("explainers:label.rowsSelectedOf", {
                        selected: selectedRowIndices.size,
                        total: totalRows,
                      })}
                </Typography>
              </FormSchemaFieldCard>

              <Box>
                <InfoHeading>
                  {rowMode === "manual"
                    ? t("explainers:label.markRowsToExplain")
                    : t("datasets:label.datasetPreview")}
                </InfoHeading>
                <LeanDatasetTable
                  key={selectedDataset.id}
                  fetchPage={datasetFetchPage}
                  initialPageSize={5}
                  columnTypes={columnTypes}
                  tableSource={{ source: "dataset", id: selectedDataset.id }}
                  datasetName={selectedDataset.name}
                  showExportButton={false}
                  enableRowSelection={rowMode === "manual"}
                  selectedRowIndices={selectedRowIndices}
                  onRowSelectionChange={setSelectedRowIndices}
                />
              </Box>

              <NoteBox message={t("explainers:label.datasetSelection")} />
            </>
          )}
        </>
      )}
    </Box>
  );
}
