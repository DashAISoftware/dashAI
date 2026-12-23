import React, { useCallback, useEffect, useState } from "react";
import PropTypes from "prop-types";
import { CircularProgress, Box, Typography } from "@mui/material";
import { enqueueSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import {
  deleteRunPlotOverride,
  getRunPlots,
  saveRunPlotOverride,
} from "../../api/run";
import { patchArtifactPayload } from "../../utils/artifactOverrides";
import ArtifactList from "../shared/ArtifactList";

const VIEW = "hyperparameter";

function HyperparameterPlots({ run }) {
  const { t } = useTranslation(["models"]);
  const [plots, setPlots] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchPlots = useCallback(async () => {
    try {
      setPlots(await getRunPlots(run.id, VIEW));
    } catch (error) {
      setPlots([]);
      if (error?.response?.status !== 404) {
        enqueueSnackbar(t("models:error.fetchingHyperparameterPlots"), {
          variant: "error",
        });
        console.error("Error loading hyperparameter plots:", error);
      }
    }
  }, [run.id, t]);

  useEffect(() => {
    if (run.status === 3) {
      setLoading(true);
      fetchPlots().finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [run.id, run.status, fetchPlots]);

  const handleSaveOverride = async (index, figure) => {
    try {
      await saveRunPlotOverride(run.id, VIEW, index, figure);
      setPlots((prev) =>
        patchArtifactPayload(prev, index, JSON.stringify(figure)),
      );
    } catch (error) {
      console.error("Error saving hyperparameter plot override:", error);
    }
  };

  const handleResetOverride = async (index) => {
    try {
      await deleteRunPlotOverride(run.id, VIEW, index);
      await fetchPlots();
    } catch (error) {
      console.error("Error resetting hyperparameter plot override:", error);
    }
  };

  if (loading) {
    return (
      <Box
        sx={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          minHeight: 400,
        }}
      >
        <CircularProgress />
      </Box>
    );
  }

  if (run.status === 2 || run.status === 1) {
    return (
      <Box
        sx={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          minHeight: 400,
        }}
      >
        <Typography color="textSecondary">
          {t("models:label.hyperparameterPlotsInProgress")}
        </Typography>
      </Box>
    );
  }

  if (run.status === 4) {
    return (
      <Box
        sx={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          minHeight: 400,
        }}
      >
        <Typography color="error">
          {t("models:label.runFailedNoHyperparameterPlots")}
        </Typography>
      </Box>
    );
  }

  if (run.status === 0) {
    return (
      <Box
        sx={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          minHeight: 400,
        }}
      >
        <Typography color="textSecondary">
          {t("models:label.runNotStartedNoHyperparameterPlots")}
        </Typography>
      </Box>
    );
  }

  if (plots.length === 0) {
    return (
      <Box
        sx={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          minHeight: 400,
        }}
      >
        <Typography color="textSecondary">
          {t("models:label.noHyperparameterPlotsAvailable")}
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 4 }}>
      <ArtifactList
        items={plots}
        ctx={{
          onSaveOverride: handleSaveOverride,
          onResetOverride: handleResetOverride,
        }}
      />
    </Box>
  );
}

HyperparameterPlots.propTypes = {
  run: PropTypes.shape({
    id: PropTypes.number.isRequired,
    status: PropTypes.number.isRequired,
  }).isRequired,
};

export default HyperparameterPlots;
