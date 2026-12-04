import React, { useState } from "react";
import {
  Grid,
  Typography,
  IconButton,
  Paper,
  Box,
  CircularProgress,
} from "@mui/material";
import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import DeleteIcon from "@mui/icons-material/Delete";
import ZoomInIcon from "@mui/icons-material/ZoomIn";
import PropTypes from "prop-types";
import ExplainersPlot from "./ExplainersPlot";
import { useNavigate } from "react-router-dom";
import {
  deleteExplainer,
  deleteExplainerPlotOverride,
  saveExplainerPlotOverride,
} from "../../api/explainer";
import { useTranslation } from "react-i18next";
import LoadingText from "../shared/LoadingText";
import OperationCard from "../models/runResults/OperationCard";

const RUNNING_STATUSES = [1, 2]; // Delivered or Started

/**
 * GlobalExplainersCard
 * @param {*} explainer
 * @returns Component that render a card for the explainer
 */
export default function ExplainersCard({
  explainer,
  scope,
  onDelete,
  compact = false,
  displayName = null,
  cacheEntry = null,
  onCacheUpdate = null,
  isHighlighted = false,
}) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [ready, setReady] = useState(false);
  const { t } = useTranslation(["explainers", "common"]);
  const isRunning = RUNNING_STATUSES.includes(explainer.status);

  function plotName(name) {
    return name.match(/[A-Z][a-z]+|[0-9]+/g).join(" ");
  }

  const navigate = useNavigate();

  const handleDeleteExplainer = () => {
    setOpen(true);
  };

  const handleClose = () => {
    setOpen(false);
  };

  const handleConfirmDelete = async () => {
    await deleteExplainer(scope, explainer.id);
    handleClose();
    if (onDelete) {
      onDelete();
    } else {
      window.location.reload();
    }
  };

  const handleSaveOverride = async (index, figure) => {
    await saveExplainerPlotOverride(scope, explainer.id, index, figure);
  };

  const handleResetOverride = async (index) => {
    await deleteExplainerPlotOverride(scope, explainer.id, index);
  };

  if (compact) {
    const title = displayName || explainer.explainer_name;
    return (
      <>
        <OperationCard
          title={title}
          status={explainer.status}
          highlighted={isHighlighted}
          canExpand={ready}
          onExpand={() => setExpanded(true)}
          onDelete={handleDeleteExplainer}
          deleteDisabled={isRunning}
        >
          {isRunning ? (
            <Box sx={{ py: 3, textAlign: "center" }}>
              <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
                <LoadingText>
                  {t("explainers:label.explainerInProgress")}
                </LoadingText>
              </Typography>
            </Box>
          ) : (
            <ExplainersPlot
              explainer={explainer}
              scope={scope}
              onSaveOverride={handleSaveOverride}
              onResetOverride={handleResetOverride}
              cacheEntry={cacheEntry}
              onCacheUpdate={onCacheUpdate}
              expanded={expanded}
              onExpandedChange={setExpanded}
              expandTitle={title}
              onReadyChange={setReady}
            />
          )}
        </OperationCard>

        <DeleteConfirmationModal
          open={open}
          onClose={handleClose}
          onConfirm={handleConfirmDelete}
          content={t("explainers:label.deleteExplainerConfirmation")}
        />
      </>
    );
  }

  // Full mode for standalone page
  return (
    <Paper elevation={3} sx={{ width: "100%" }}>
      <Grid container item p={8} gap={4}>
        <Grid
          item
          container
          direction={"row"}
          justifyContent={"space-between"}
          alignItems={"center"}
        >
          <Grid>
            <Typography variant="h6">
              {plotName(explainer.explainer_name)}
            </Typography>
          </Grid>
          <Grid sx={{ display: "flex", alignItems: "center", gap: 1 }}>
            {isRunning && <CircularProgress size={22} />}
            <IconButton
              aria-label="zoomin"
              disabled={isRunning}
              onClick={() => {
                navigate(
                  `/app/explainers/explainer/${scope}/${explainer.run_id}/${explainer.id}`,
                );
              }}
            >
              <ZoomInIcon />
            </IconButton>
            <IconButton
              aria-label="delete"
              color="error"
              onClick={handleDeleteExplainer}
              disabled={isRunning}
            >
              <DeleteIcon />
            </IconButton>
            <DeleteConfirmationModal
              open={open}
              onClose={handleClose}
              onConfirm={handleConfirmDelete}
              content={t("explainers:label.deleteExplainerConfirmation")}
            />
          </Grid>
        </Grid>
        <ExplainersPlot explainer={explainer} scope={scope} />
      </Grid>
    </Paper>
  );
}

ExplainersCard.propTypes = {
  explainer: PropTypes.shape({
    id: PropTypes.number,
    name: PropTypes.string,
    run_id: PropTypes.number,
    explainer_name: PropTypes.string,
    explanation_path: PropTypes.string,
    plot_path: PropTypes.string,
    parameters: PropTypes.objectOf(
      PropTypes.oneOfType([
        PropTypes.number,
        PropTypes.string,
        PropTypes.arrayOf(PropTypes.string),
      ]),
    ),
    created: PropTypes.string,
    status: PropTypes.number,
  }).isRequired,
  scope: PropTypes.string.isRequired,
  onDelete: PropTypes.func,
  compact: PropTypes.bool,
  displayName: PropTypes.string,
  cacheEntry: PropTypes.shape({
    items: PropTypes.array,
    selectedGroups: PropTypes.object,
  }),
  onCacheUpdate: PropTypes.func,
  isHighlighted: PropTypes.bool,
};
