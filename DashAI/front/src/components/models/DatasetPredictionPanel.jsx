import React, { useEffect, useRef, useState } from "react";
import PropTypes from "prop-types";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import { useNavigate } from "react-router-dom";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import DatasetSelector from "../predictions/DatasetSelector";
import {
  createPrediction,
  filterDatasets,
  getPredictions,
} from "../../api/predict";
import { enqueuePredictionJob } from "../../api/job";
import { getDatasets } from "../../api/datasets";
import { getModelSessionById } from "../../api/modelSession";
import { startJobPolling } from "../../utils/jobPoller";
import { getApiDetail } from "../../utils/apiError";
import { dashButtonSx } from "../../styles/dashButton";
import OperationState from "./runResults/OperationState";
import LoadingText from "../shared/LoadingText";
import DashButton from "../shared/DashButton";
import ExpandableDetail from "../shared/ExpandableDetail";
import redactPaths from "../../utils/redactPaths";

/**
 * DatasetPredictionPanel
 */
export default function DatasetPredictionPanel({
  run,
  session,
  onSaved,
  onClose,
  runRef = null,
  onStateChange = null,
  onCreated = null,
}) {
  const [datasets, setDatasets] = useState([]);
  const [selectedDataset, setSelectedDataset] = useState(null);
  const [selectedSplit, setSelectedSplit] = useState("all");
  const [modelSession, setModelSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { enqueueSnackbar, closeSnackbar } = useSnackbar();
  const { t } = useTranslation(["prediction", "common", "models"]);
  const theme = useTheme();
  const navigate = useNavigate();

  const handleUploadNewDataset = () => {
    onClose();
    navigate("/app/data/new");
  };

  const handleRunRef = useRef(null);
  useEffect(() => {
    if (runRef) runRef.current = () => handleRunRef.current?.();
  }, [runRef]);

  useEffect(() => {
    onStateChange?.({
      canRun: !!selectedDataset && !isSubmitting,
      isSubmitting,
      datasetId: selectedDataset?.id ?? null,
    });
  }, [selectedDataset, isSubmitting, onStateChange]);

  useEffect(() => {
    const fetchData = async () => {
      if (!run?.id) return;
      setLoading(true);
      setLoadError(null);
      try {
        // Only datasets compatible with the run's model (matching input
        // columns) can be used. A single endpoint validates them all
        // server-side and returns just the valid ids, which we use to filter
        // the already-cheap full dataset list instead of fetching per-dataset
        // info for every candidate up front.
        const [allDatasets, validIds, sessionData] = await Promise.all([
          getDatasets(),
          filterDatasets({ run_id: run.id }),
          getModelSessionById(run.model_session_id || session?.id),
        ]);

        const validIdSet = new Set(validIds.map(String));
        setDatasets(allDatasets.filter((ds) => validIdSet.has(String(ds.id))));
        setModelSession(sessionData);
      } catch (error) {
        console.error("Error loading dataset prediction data:", error);
        setLoadError({ detail: getApiDetail(error) });
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [run, session, t, reloadKey]);

  const handleRunDatasetPrediction = async () => {
    if (!selectedDataset) return;

    setIsSubmitting(true);
    try {
      const prediction = await createPrediction(
        run.id,
        selectedDataset.id,
        selectedSplit !== "all" ? selectedSplit : null,
      );
      // What POST /predict/ answered, its warnings included, for a form
      // that shows them.
      onCreated?.(prediction);
      const jobResponse = await enqueuePredictionJob(prediction.id);

      if (!jobResponse || !jobResponse.id) {
        throw new Error("Failed to enqueue prediction job");
      }

      const submittedKey = enqueueSnackbar(
        t("prediction:message.predictionJobSubmitted"),
        {
          variant: "success",
        },
      );

      let optimisticPrediction = prediction;
      try {
        const predictionsAfterEnqueue = await getPredictions(run.id);
        const freshlyCreated = predictionsAfterEnqueue.find(
          (p) => p.id === prediction.id,
        );
        optimisticPrediction = freshlyCreated || prediction;
      } catch (refreshError) {
        console.error(
          "Error refreshing prediction after enqueueing job:",
          refreshError,
        );
      }

      optimisticPrediction = {
        ...optimisticPrediction,
        dataset: optimisticPrediction.dataset || selectedDataset,
        status: optimisticPrediction.status ?? 1,
      };

      if (onSaved) onSaved(optimisticPrediction);
      onClose();

      startJobPolling(
        jobResponse.id,
        async () => {
          const updatedPredictions = await getPredictions(run.id);
          const updatedPrediction = updatedPredictions.find(
            (p) => p.id === prediction.id,
          );
          closeSnackbar(submittedKey);
          enqueueSnackbar(t("prediction:message.predictionCompleted"), {
            variant: "success",
          });
          if (onSaved) onSaved(updatedPrediction || prediction);
        },
        async (result) => {
          console.error("Prediction job failed:", result);
          const wasCancelled = result?.status === "cancelled";
          closeSnackbar(submittedKey);
          enqueueSnackbar(
            wasCancelled
              ? t("common:jobQueue.jobCancelled")
              : t("prediction:error.predictionFailed", {
                  error:
                    redactPaths(result.error || "") || t("common:unknownError"),
                }),
            { variant: wasCancelled ? "info" : "error" },
          );

          try {
            const updatedPredictions = await getPredictions(run.id);
            const updatedPrediction = updatedPredictions.find(
              (p) => p.id === prediction.id,
            );
            if (onSaved) onSaved(updatedPrediction || prediction);
          } catch (refreshError) {
            console.error(
              "Error refreshing prediction after job failure:",
              refreshError,
            );
          }
        },
      );
    } catch (error) {
      console.error("Error creating dataset prediction:", error);
      enqueueSnackbar(
        getApiDetail(error, t("prediction:error.creatingPrediction")),
        { variant: "error" },
      );
    } finally {
      setIsSubmitting(false);
    }
  };
  handleRunRef.current = handleRunDatasetPrediction;

  if (loading) {
    return (
      <OperationState kind="loading" minHeight={220}>
        <LoadingText>{t("common:loading")}</LoadingText>
      </OperationState>
    );
  }

  if (loadError) {
    return (
      <OperationState
        kind="failed"
        minHeight={220}
        detail={
          <Box
            sx={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 2,
              width: "100%",
            }}
          >
            <ExpandableDetail text={loadError.detail} align="center" />
            <DashButton
              tone="secondary"
              onClick={() => setReloadKey((key) => key + 1)}
            >
              {t("common:retry")}
            </DashButton>
          </Box>
        }
      >
        {t("prediction:error.loadingPredictionData")}
      </OperationState>
    );
  }

  if (!modelSession) {
    return null;
  }

  return (
    <Box>
      <DatasetSelector
        experiment={modelSession}
        datasets={datasets}
        selectedDataset={selectedDataset}
        setSelectedDataset={setSelectedDataset}
        runId={run.id}
        onSplitChange={setSelectedSplit}
        actionSlot={
          <Box
            component="button"
            type="button"
            onClick={handleUploadNewDataset}
            sx={[dashButtonSx(theme, "secondary"), { flexShrink: 0 }]}
          >
            {t("models:button.uploadNewDataset")}
            <ArrowForwardRoundedIcon sx={{ fontSize: 17 }} />
          </Box>
        }
      />
    </Box>
  );
}

DatasetPredictionPanel.propTypes = {
  run: PropTypes.shape({
    id: PropTypes.number.isRequired,
    model_session_id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]),
  }).isRequired,
  session: PropTypes.shape({
    id: PropTypes.number,
  }),
  onSaved: PropTypes.func,
  onClose: PropTypes.func.isRequired,
  runRef: PropTypes.shape({ current: PropTypes.any }),
  onStateChange: PropTypes.func,
  onCreated: PropTypes.func,
};
