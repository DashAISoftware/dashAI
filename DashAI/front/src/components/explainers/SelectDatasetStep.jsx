import React, { useState, useEffect } from "react";
import PropTypes from "prop-types";

import {
  Alert,
  AlertTitle,
  Box,
  Divider,
  FormControl,
  FormControlLabel,
  Link,
  Radio,
  RadioGroup,
  Slider,
  Stack,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import { useSnackbar } from "notistack";
import { Link as RouterLink } from "react-router-dom";
import { Trans, useTranslation } from "react-i18next";

import {
  getDatasets as getDatasetsRequest,
  getDatasetInfo,
  getTableRows,
  getDatasetTypes,
  getTableTypes,
  getDatasetSample,
} from "../../api/datasets";
import {
  getExplainableSplits as getExplainableSplitsRequest,
  getValidDatasets as getValidDatasetsRequest,
} from "../../api/explainer";
import { getRunById } from "../../api/run";
import { getModelSessionById } from "../../api/modelSession";
import LeanDatasetTable from "../shared/leanDatasetTable/LeanDatasetTable";
import ManualInput from "../predictions/ManualInput";
import NoteBox from "../notebooks/NoteBox";
import DatasetAutocomplete from "../notebooks/notebookCreation/DatasetAutocomplete";
import ExplainerSourceToggle from "./ExplainerSourceToggle";
import RowSelectionModeToggle from "./RowSelectionModeToggle";
import ExplanationInfo from "./ExplanationInfo";
import {
  TaskMetadataError,
  fetchTaskMetadata,
} from "../../hooks/useTaskMetadata";
import { sessionColumns } from "../models/modelSession/columnRoles";
import { getApiDetail } from "../../utils/apiError";
import { tableOf } from "../../utils/tableSource";

export default function SelectDatasetStep({
  newExpl,
  setNewExpl,
  setNextEnabled,
}) {
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["explainers", "common", "datasets"]);

  // Where the instances to explain come from.
  const [source, setSource] = useState("dataset");

  // Dataset source state.
  const [datasets, setDatasets] = useState([]);
  const [loadingDatasets, setLoadingDatasets] = useState(true);
  const [requestError, setRequestError] = useState(false);
  const [selectedDataset, setSelectedDataset] = useState(null);
  const [isValidDataset, setIsValidDataset] = useState(false);
  const [totalRows, setTotalRows] = useState(0);
  const [columnTypes, setColumnTypes] = useState({});

  // Model session metadata (drives the explanation info and the manual form).
  const [inputColumns, setInputColumns] = useState([]);
  const [outputColumns, setOutputColumns] = useState([]);
  const [trainingDatasetId, setTrainingDatasetId] = useState(null);
  // The session's task when it cannot be read: nothing can be explained then.
  const [unavailableTask, setUnavailableTask] = useState(null);
  // Which partitions this run can be explained on, and how many rows each has.
  // The backend decides the list, so a new partition needs no change here.
  const [explainableSplits, setExplainableSplits] = useState([]);

  // Row selection controls (dataset source).
  const [rowMode, setRowMode] = useState("percentage");
  const [split, setSplit] = useState("test");
  const [percentage, setPercentage] = useState(20);
  const [shuffle, setShuffle] = useState(false);
  const [selectedRowIndices, setSelectedRowIndices] = useState(() => new Set());

  // Manual input source state.
  const [manualTypes, setManualTypes] = useState({});
  const [manualSample, setManualSample] = useState(null);
  const [loadingManual, setLoadingManual] = useState(false);
  const [manualRows, setManualRows] = useState([]);

  // ----- data fetching -------------------------------------------------

  // Only datasets compatible with the run's model (same input/output columns)
  // can be explained. A single endpoint validates them all server-side and
  // returns the valid ids, which we use to filter the dataset list.
  useEffect(() => {
    const fetchDatasets = async () => {
      if (!newExpl.run_id) return;
      setLoadingDatasets(true);
      try {
        const [all, validIds] = await Promise.all([
          getDatasetsRequest(),
          getValidDatasetsRequest(newExpl.run_id),
        ]);
        const validIdSet = new Set(validIds.map(String));
        setDatasets(all.filter((ds) => validIdSet.has(String(ds.id))));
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
  }, [newExpl.run_id]);

  // Run -> model session metadata (input/target columns, splits, training id).
  useEffect(() => {
    const fetchRunInfo = async () => {
      if (!newExpl.run_id) return;
      setUnavailableTask(null);
      try {
        const run = await getRunById(newExpl.run_id);
        const session = await getModelSessionById(run.model_session_id);
        const columns = sessionColumns(
          session,
          await fetchTaskMetadata(session.task_name),
        );
        // The rows typed by hand carry dataset columns; the backend runs
        // the session's fitted preprocessor over them.
        setInputColumns(columns.rawInputs);
        setOutputColumns(columns.outputs);
        setTrainingDatasetId(session.dataset_id);
        const splits = await getExplainableSplitsRequest(newExpl.run_id);
        setExplainableSplits(splits);
        if (splits.length > 0 && !splits.some((s) => s.name === split)) {
          setSplit(splits[0].name);
        }
      } catch (error) {
        if (error instanceof TaskMetadataError) {
          setUnavailableTask(error.taskName);
        }
        console.error(`Error fetching run info for ${newExpl.run_id}`, error);
      }
    };
    fetchRunInfo();
  }, [newExpl.run_id]);

  // The list only contains valid datasets, so on selection just load the row
  // count and column types needed by the rows table.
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
          getTableTypes(tableOf("dataset", selectedDataset.id)),
        ]);
        setTotalRows(info.total_rows ?? 0);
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

  // Load types + sample for the manual-input form (from the training dataset).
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

  // The session's split only describes the dataset it was trained on. Pointing
  // it at another dataset would apply partition boundaries that mean nothing
  // there, so any other dataset is explained as a whole.
  const isSessionDataset =
    selectedDataset != null && selectedDataset.id === trainingDatasetId;
  const effectiveSplit = isSessionDataset ? split : "all";

  // ----- write the scope / dataset_id / manual_input into newExpl ------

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

  // ----- gate the Next button ------------------------------------------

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

  // ----- handlers ------------------------------------------------------

  const rowsInSplit =
    explainableSplits.find((s) => s.name === effectiveSplit)?.rows ?? totalRows;

  const rowsSelectedByPercentage =
    percentage > 0
      ? Math.max(1, Math.round((percentage / 100) * rowsInSplit))
      : 1;

  const datasetFetchPage = (page, pageSize) =>
    getTableRows(tableOf("dataset", selectedDataset.id), page, pageSize);

  // ----- render --------------------------------------------------------

  return (
    <Box sx={{ width: "100%" }}>
      {unavailableTask && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {t("explainers:error.taskNotAvailable", { task: unavailableTask })}
        </Alert>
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
        <Box sx={{ width: "100%" }}>
          <Typography variant="subtitle1" component="h3" sx={{ mb: 3 }}>
            {t("explainers:label.selectDatasetToExplain")}
          </Typography>

          {datasets.length === 0 && !loadingDatasets && !requestError && (
            <Alert severity="warning" sx={{ mb: 4 }}>
              <Trans i18nKey="explainers:label.noDatasetsAvailable">
                <AlertTitle>There are no datasets available.</AlertTitle>
                Go to
                <Link component={RouterLink} to="/app/data?action=upload">
                  data tab
                </Link>
                to upload one first.
              </Trans>
            </Alert>
          )}

          <DatasetAutocomplete
            datasets={datasets}
            selectedDataset={selectedDataset}
            setSelectedDataset={setSelectedDataset}
            showDetails={false}
          />

          {datasetReady && (
            <Stack spacing={4} sx={{ mt: 4 }}>
              <ExplanationInfo
                inputColumns={inputColumns}
                outputColumns={outputColumns}
              />
              <Box>
                {rowMode === "manual" && (
                  <Typography variant="subtitle2" sx={{ mb: 2 }}>
                    {t("explainers:label.markRowsToExplain")}
                  </Typography>
                )}
                <LeanDatasetTable
                  key={selectedDataset.id}
                  fetchPage={datasetFetchPage}
                  initialPageSize={5}
                  columnTypes={columnTypes}
                  tableSource={tableOf("dataset", selectedDataset.id)}
                  datasetName={selectedDataset.name}
                  showExportButton={false}
                  enableRowSelection={rowMode === "manual"}
                  selectedRowIndices={selectedRowIndices}
                  onRowSelectionChange={setSelectedRowIndices}
                />
              </Box>
            </Stack>
          )}

          {datasetReady && (
            <Box sx={{ mt: 6 }}>
              <Typography variant="subtitle2" sx={{ mb: 2 }}>
                {t("explainers:label.rowSelectionMode")}
              </Typography>
              <RowSelectionModeToggle mode={rowMode} onChange={setRowMode} />

              {rowMode === "percentage" ? (
                <Box sx={{ mt: 4 }}>
                  {isSessionDataset && (
                    <FormControl
                      component="fieldset"
                      sx={{ width: "100%", mb: 4 }}
                    >
                      <Typography gutterBottom>
                        {t("explainers:label.datasetSplit")}
                      </Typography>
                      <RadioGroup
                        row
                        value={split}
                        onChange={(e) => setSplit(e.target.value)}
                        sx={{ mt: 2 }}
                      >
                        {explainableSplits.map(({ name: value }) => (
                          <FormControlLabel
                            key={value}
                            value={value}
                            control={<Radio />}
                            label={t(
                              `common:${
                                value === "val" ? "validation" : value
                              }`,
                              { defaultValue: value },
                            )}
                          />
                        ))}
                      </RadioGroup>
                    </FormControl>
                  )}
                  <Typography gutterBottom>
                    {t("explainers:label.percentageOfSplitToUse")}
                  </Typography>
                  <Stack direction="row" spacing={4} alignItems="center">
                    <Slider
                      value={typeof percentage === "number" ? percentage : 0}
                      onChange={(_e, v) => setPercentage(v)}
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
                      sx={{ flex: 1 }}
                    />
                    <TextField
                      label="%"
                      type="number"
                      size="small"
                      value={percentage}
                      onChange={(e) => {
                        const val =
                          e.target.value === "" ? "" : Number(e.target.value);
                        if (val === "" || (val >= 0 && val <= 100)) {
                          setPercentage(val);
                        }
                      }}
                      inputProps={{ min: 0, max: 100 }}
                      sx={{ width: "80px" }}
                    />
                  </Stack>
                  <FormControlLabel
                    sx={{ mt: 4 }}
                    control={
                      <Switch
                        checked={shuffle}
                        onChange={(e) => setShuffle(e.target.checked)}
                      />
                    }
                    label={t("explainers:label.shuffleRows")}
                  />
                  <Divider sx={{ my: 3 }} />
                  <Typography variant="caption" color="text.secondary">
                    <Trans i18nKey="explainers:label.splitSelectionSummary">
                      Percentage: {{ percentage }}% | Rows selected:
                      {{ rowsSelected: rowsSelectedByPercentage }}/{" "}
                      {{ totalRows: rowsInSplit }}
                    </Trans>
                  </Typography>
                </Box>
              ) : (
                <Box sx={{ mt: 4 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t("explainers:label.rowsSelectedManually", {
                      selected: selectedRowIndices.size,
                      total: totalRows,
                    })}
                  </Typography>
                </Box>
              )}

              <Box sx={{ mt: 4 }}>
                <NoteBox message={t("explainers:label.datasetSelection")} />
              </Box>
            </Box>
          )}
        </Box>
      )}
    </Box>
  );
}

SelectDatasetStep.propTypes = {
  newExpl: PropTypes.shape({
    run_id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]),
    explainer_name: PropTypes.string,
    dataset_id: PropTypes.number,
    parameters: PropTypes.object,
    fit_parameters: PropTypes.object,
  }),
  setNewExpl: PropTypes.func.isRequired,
  setNextEnabled: PropTypes.func.isRequired,
};
