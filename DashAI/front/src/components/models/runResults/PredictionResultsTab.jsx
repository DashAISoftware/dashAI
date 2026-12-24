import React, { useState, useRef, useMemo } from "react";
import PropTypes from "prop-types";
import { Box, CircularProgress } from "@mui/material";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";

import SegmentedControl from "../../shared/SegmentedControl";
import { dashButtonSx } from "../../../styles/dashButton";
import PredictionCard from "../PredictionCard";
import OperationState from "./OperationState";
import ManualPredictionsTable from "../ManualPredictionsTable";
import DatasetPredictionPanel from "../DatasetPredictionPanel";
import HorizonPredictionPanel from "../HorizonPredictionPanel";
import { useTaskMetadata } from "../../../hooks/useTaskMetadata";
import ModelFormDialog from "../session/ModelFormDialog";

/**
 * The Predictions tab, as the session's task says it predicts
 * (`prediction_mode`). A task that predicts by horizon gets a horizon field
 * over the run's predictions. One that predicts rows gets a dataset / manual
 * toggle over the run's predictions.
 * Dataset predictions render as cards created through a dialog; manual ones
 * render in an editable table. Panel visibility is controlled by the parent so
 * an external "open prediction dialog" event can trigger it.
 */
export default function PredictionResultsTab({
  run,
  session,
  predictions,
  predictionDisplayNumbers,
  outputColumn,
  trainingDatasetSample,
  showDatasetPanel,
  setShowDatasetPanel,
  onSaved,
  onDelete,
}) {
  const { t } = useTranslation(["models", "common", "prediction"]);
  const theme = useTheme();
  const [predictionFilter, setPredictionFilter] = useState("dataset");
  const datasetRunRef = useRef(null);
  const [datasetRunState, setDatasetRunState] = useState({
    canRun: false,
    isSubmitting: false,
  });
  // Add Row / Run Prediction for the manual table live here (next to the
  // Dataset/Manual toggle) so both prediction types share one header layout.
  // ManualPredictionsTable exposes its actions through this ref and reports
  // button-enabled state through onStateChange.
  const manualActionsRef = useRef(null);
  const [manualRunState, setManualRunState] = useState({
    canAddRow: false,
    canRun: false,
    isRunning: false,
  });

  const predictsByHorizon =
    useTaskMetadata(session?.task_name)?.prediction_mode === "horizon";

  const visiblePredictions = useMemo(
    () =>
      predictions.filter((p) =>
        predictionFilter === "dataset" ? p.dataset_id : !p.dataset_id,
      ),
    [predictions, predictionFilter],
  );

  if (predictsByHorizon) {
    return (
      <Box sx={{ pb: 4, display: "flex", flexDirection: "column", gap: 4 }}>
        <HorizonPredictionPanel run={run} onSaved={onSaved} />
        <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
          {predictions.map((prediction) => (
            <PredictionCard
              key={prediction.id}
              prediction={prediction}
              onDelete={onDelete}
              targetColumn={outputColumn}
              datasetSample={trainingDatasetSample}
              displayNumber={predictionDisplayNumbers.get(prediction.id)}
            />
          ))}
        </Box>
      </Box>
    );
  }

  return (
    <Box sx={{ pb: 4, width: "100%" }}>
      <Box
        sx={{
          position: "sticky",
          top: 0,
          zIndex: 10,
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
          gap: 2,
          pt: 1,
          pb: 3,
          mb: 1,
          bgcolor: "background.paper",
        }}
      >
        <Box sx={{ display: "flex", alignItems: "flex-end", gap: 2 }}>
          {predictionFilter === "dataset" ? (
            <Box
              component="button"
              type="button"
              onClick={() => {
                setDatasetRunState({ canRun: false, isSubmitting: false });
                setShowDatasetPanel(true);
              }}
              sx={dashButtonSx(theme, "primary")}
            >
              <AddRoundedIcon />
              {t("models:button.addNewPrediction")}
            </Box>
          ) : (
            <>
              <Box
                component="button"
                type="button"
                onClick={() => manualActionsRef.current?.addRow()}
                disabled={!manualRunState.canAddRow}
                sx={dashButtonSx(theme, "secondary")}
              >
                <AddRoundedIcon />
                {t("common:addRow")}
              </Box>
              <Box
                component="button"
                type="button"
                onClick={() => manualActionsRef.current?.runPrediction()}
                disabled={!manualRunState.canRun || manualRunState.isRunning}
                aria-busy={manualRunState.isRunning}
                sx={dashButtonSx(theme, "primary")}
              >
                {manualRunState.isRunning ? (
                  <CircularProgress size={14} color="inherit" />
                ) : (
                  <PlayArrowRoundedIcon />
                )}
                {t("prediction:button.runPrediction")}
              </Box>
            </>
          )}
        </Box>
        <Box sx={{ width: 320, flexShrink: 0 }}>
          <SegmentedControl
            ariaLabel={t("models:label.predictions")}
            value={predictionFilter}
            onChange={setPredictionFilter}
            options={[
              { value: "dataset", label: t("models:label.datasetPredictions") },
              { value: "manual", label: t("models:label.manualPredictions") },
            ]}
          />
        </Box>
      </Box>

      <Box sx={{ minWidth: 0 }}>
        <ModelFormDialog
          open={showDatasetPanel}
          onClose={() => setShowDatasetPanel(false)}
          busy={datasetRunState.isSubmitting}
          title={t("models:button.newDatasetPrediction")}
          subtitle={run.name}
          icon={<InsightsRoundedIcon />}
          tone={theme.palette.primary.main}
          primaryLabel={
            <>
              <PlayArrowRoundedIcon sx={{ fontSize: 18 }} />
              {t("prediction:button.runPrediction")}
            </>
          }
          onPrimary={() => datasetRunRef.current?.()}
          primaryDisabled={!datasetRunState.canRun}
        >
          <DatasetPredictionPanel
            run={run}
            session={session}
            onSaved={(prediction) => {
              onSaved(prediction);
              setShowDatasetPanel(false);
            }}
            onClose={() => setShowDatasetPanel(false)}
            runRef={datasetRunRef}
            onStateChange={setDatasetRunState}
          />
        </ModelFormDialog>

        {predictionFilter === "manual" ? (
          <ManualPredictionsTable
            run={run}
            session={session}
            predictions={visiblePredictions}
            targetColumn={outputColumn}
            datasetSample={trainingDatasetSample}
            onSaved={onSaved}
            onDelete={onDelete}
            actionsRef={manualActionsRef}
            onStateChange={setManualRunState}
          />
        ) : visiblePredictions.length === 0 ? (
          <OperationState kind="empty" minHeight={200} emptyMark>
            {t("models:label.noDatasetPredictionsYet")}
          </OperationState>
        ) : (
          <Box
            sx={{
              display: "flex",
              flexDirection: "column",
              gap: 2,
            }}
          >
            {visiblePredictions.map((prediction) => (
              <PredictionCard
                key={prediction.id}
                prediction={prediction}
                onDelete={onDelete}
                targetColumn={outputColumn}
                datasetSample={trainingDatasetSample}
                displayNumber={predictionDisplayNumbers.get(prediction.id)}
              />
            ))}
          </Box>
        )}
      </Box>
    </Box>
  );
}

PredictionResultsTab.propTypes = {
  run: PropTypes.object.isRequired,
  session: PropTypes.object,
  predictions: PropTypes.array.isRequired,
  predictionDisplayNumbers: PropTypes.instanceOf(Map).isRequired,
  outputColumn: PropTypes.string,
  trainingDatasetSample: PropTypes.object,
  showDatasetPanel: PropTypes.bool.isRequired,
  setShowDatasetPanel: PropTypes.func.isRequired,
  onSaved: PropTypes.func.isRequired,
  onDelete: PropTypes.func.isRequired,
};
