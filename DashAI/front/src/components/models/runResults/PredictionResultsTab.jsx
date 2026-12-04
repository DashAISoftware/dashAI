import React, { useState, useRef, useMemo } from "react";
import PropTypes from "prop-types";
import {
  Box,
  CircularProgress,
  Typography,
  Dialog,
  DialogContent,
  DialogActions,
} from "@mui/material";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";

import SegmentedControl from "../../shared/SegmentedControl";
import { dashButtonSx } from "../../../styles/dashButton";
import { dialogSurfaceSx } from "../../../styles/surfaces";
import PredictionCard from "../PredictionCard";
import ManualPredictionsTable from "../ManualPredictionsTable";
import DatasetPredictionPanel from "../DatasetPredictionPanel";
import HorizonPredictionPanel from "../HorizonPredictionPanel";
import { useTaskMetadata } from "../../../hooks/useTaskMetadata";
import DialogHeader from "../../shared/DialogHeader";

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
  onUpdate,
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
              onUpdate={onUpdate}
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
    <Box
      sx={{
        pb: 4,
        width: "100%",
        display: "grid",
        gridTemplateColumns: "1fr auto",
        columnGap: 2,
        rowGap: 4,
      }}
    >
      {predictionFilter === "dataset" ? (
        <Box
          sx={{
            gridColumn: "1",
            gridRow: "1",
            display: "flex",
            alignItems: "flex-end",
            gap: 2,
          }}
        >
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
        </Box>
      ) : (
        <Box
          sx={{
            gridColumn: "1",
            gridRow: "1",
            display: "flex",
            alignItems: "flex-end",
            gap: 2,
          }}
        >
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
        </Box>
      )}

      {/* Spans every row below it so its containing block covers the whole
          scrollable list, not just this header row - otherwise it would stop
          sticking as soon as the header row itself scrolls out of view.
          zIndex above the Manual table's own sticky header (max z-index 2, see
          leanDatasetTable.css) so it always paints on top instead of being
          covered once both reach top:0. */}
      <Box
        sx={{
          gridColumn: "2",
          gridRow: "1 / -1",
          justifySelf: "end",
          alignSelf: "start",
          position: "sticky",
          top: 0,
          zIndex: 10,
        }}
      >
        <Box
          sx={{
            width: 320,
            bgcolor: "background.paper",
            borderRadius: `${theme.layout.radius.control}px`,
          }}
        >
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

      <Box sx={{ gridColumn: "1 / -1", gridRow: "2", minWidth: 0 }}>
        <Dialog
          open={showDatasetPanel}
          onClose={() => setShowDatasetPanel(false)}
          maxWidth="md"
          fullWidth
          slotProps={{
            paper: { sx: [dialogSurfaceSx, { minHeight: "500px" }] },
          }}
        >
          <DialogHeader
            title={t("models:button.newDatasetPrediction")}
            onClose={() => setShowDatasetPanel(false)}
          />
          <DialogContent dividers sx={{ bgcolor: "background.paper" }}>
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
          </DialogContent>
          <DialogActions
            sx={{ px: 6, py: 3, gap: 2, bgcolor: "background.paper" }}
          >
            <Box
              component="button"
              type="button"
              onClick={() => setShowDatasetPanel(false)}
              disabled={datasetRunState.isSubmitting}
              sx={dashButtonSx(theme, "secondary")}
            >
              {t("common:cancel")}
            </Box>
            <Box
              component="button"
              type="button"
              disabled={!datasetRunState.canRun || datasetRunState.isSubmitting}
              aria-busy={datasetRunState.isSubmitting}
              onClick={() => datasetRunRef.current?.()}
              sx={dashButtonSx(theme, "primary")}
            >
              {datasetRunState.isSubmitting ? (
                <CircularProgress size={14} color="inherit" />
              ) : (
                <PlayArrowRoundedIcon />
              )}
              {t("prediction:button.runPrediction")}
            </Box>
          </DialogActions>
        </Dialog>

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
          <Box
            sx={{
              minHeight: 200,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              px: 6,
              textAlign: "center",
              border: `1px dashed ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
            }}
          >
            <Typography sx={{ fontSize: 13.5, color: "text.secondary" }}>
              {t("models:label.noDatasetPredictionsYet")}
            </Typography>
          </Box>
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
                onUpdate={onUpdate}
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
  onUpdate: PropTypes.func.isRequired,
};
