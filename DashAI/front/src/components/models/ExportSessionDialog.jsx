import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  Button,
  Checkbox,
  CircularProgress,
  FormControlLabel,
  Dialog,
  Typography,
} from "@mui/material";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import {
  exportModelSession,
  getSessionExportPreview,
} from "../../api/modelSession";
import { getApiErrorMessageAsync } from "../../utils/apiError";
import { triggerDownload } from "../../utils/downloadArtifact";
import { formatBytes, sessionFilename } from "../../utils/sessionFile";
import DialogHeader from "../shared/DialogHeader";
import StepperNavigationFooter from "../shared/StepperNavigationFooter";
import LoadingText from "../shared/LoadingText";
import NoteBox from "../notebooks/NoteBox";
import { dialogSurfaceSx } from "../../styles/surfaces";
import useMetricLabel from "./useMetricLabel";

/**
 * Choose the runs of a session and download them as a .dashai file.
 */
export default function ExportSessionDialog({ open, sessionId, onClose }) {
  const { t } = useTranslation(["models", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const [preview, setPreview] = useState(null);
  const [selected, setSelected] = useState([]);
  const [includeModels, setIncludeModels] = useState(true);
  const [exporting, setExporting] = useState(false);
  const metricLabel = useMetricLabel();

  useEffect(() => {
    if (!open || sessionId == null) return;
    let cancelled = false;
    setPreview(null);
    setIncludeModels(true);
    getSessionExportPreview(sessionId)
      .then((data) => {
        if (cancelled) return;
        setPreview(data);
        setSelected(
          data.runs.filter((run) => !run.in_progress).map((run) => run.id),
        );
      })
      .catch(() => {
        if (cancelled) return;
        enqueueSnackbar(t("models:error.loadExportPreview"), {
          variant: "error",
        });
        onClose();
      });
    return () => {
      cancelled = true;
    };
    // Reload only when the target changes; onClose and t do not matter here.
  }, [open, sessionId]);

  const selectableIds = (preview?.runs || [])
    .filter((run) => !run.in_progress)
    .map((run) => run.id);

  const toggle = (id) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );

  const handleExport = async () => {
    setExporting(true);
    try {
      const blob = await exportModelSession(sessionId, selected, includeModels);
      triggerDownload(blob, sessionFilename(preview.session_name));
      onClose();
    } catch (error) {
      const reason = await getApiErrorMessageAsync(error);
      const message = t("models:error.exportSession");
      enqueueSnackbar(reason ? `${message}: ${reason}` : message, {
        variant: "error",
      });
    } finally {
      setExporting(false);
    }
  };

  const size = preview
    ? includeModels
      ? preview.size_bytes.with_models
      : preview.size_bytes.recipe_only
    : 0;

  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      onClick={(e) => e.stopPropagation()}
      slotProps={{ paper: { sx: [dialogSurfaceSx, { maxWidth: 520 }] } }}
    >
      <DialogHeader
        title={t("models:label.exportSessionTitle", {
          name: preview?.session_name || "",
        })}
        onClose={onClose}
      />

      {!preview ? (
        <Box
          sx={{
            p: 4,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 2,
            color: "text.secondary",
          }}
        >
          <CircularProgress size={20} />
          <Typography variant="body2">
            <LoadingText>{t("common:loading")}</LoadingText>
          </Typography>
        </Box>
      ) : (
        <Box
          sx={{
            p: 3,
            pt: 0,
            display: "flex",
            flexDirection: "column",
            gap: 2,
          }}
        >
          <Box sx={{ display: "flex", gap: 1 }}>
            <Button size="small" onClick={() => setSelected(selectableIds)}>
              {t("models:button.selectAll")}
            </Button>
            <Button size="small" onClick={() => setSelected([])}>
              {t("models:button.selectNone")}
            </Button>
          </Box>

          <Box
            sx={(theme) => ({
              display: "flex",
              flexDirection: "column",
              px: 2,
              py: 1,
              border: `1px solid ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
              maxHeight: 280,
              overflowY: "auto",
            })}
          >
            {preview.runs.map((run) => {
              const asRecipe = !run.with_model || !includeModels;
              const detail = run.in_progress
                ? t("models:label.waitUntilFinished")
                : asRecipe
                  ? t("models:label.recipeOnly")
                  : run.goal_metric_value != null
                    ? `${metricLabel(run.goal_metric)} ${run.goal_metric_value.toFixed(3)}`
                    : "";
              return (
                <FormControlLabel
                  key={run.id}
                  control={
                    <Checkbox
                      size="small"
                      checked={selected.includes(run.id)}
                      disabled={run.in_progress}
                      onChange={() => toggle(run.id)}
                    />
                  }
                  label={
                    <Box
                      sx={{ display: "flex", gap: 1, alignItems: "baseline" }}
                    >
                      <Typography variant="body2">{run.name}</Typography>
                      <Typography variant="caption" color="text.secondary">
                        {detail}
                      </Typography>
                    </Box>
                  }
                />
              );
            })}
          </Box>

          <Box>
            <FormControlLabel
              control={
                <Checkbox
                  checked={includeModels}
                  onChange={(e) => setIncludeModels(e.target.checked)}
                />
              }
              label={t("models:label.includeTrainedModels")}
            />
            <Typography
              variant="caption"
              color="text.secondary"
              display="block"
            >
              {t("models:label.includeTrainedModelsHelp")}
            </Typography>
          </Box>

          <NoteBox
            message={`${t("models:label.approxSize", {
              size: formatBytes(size),
            })}. ${t("models:label.includesDataset", {
              name: preview.dataset_name,
            })}`}
          />
          <StepperNavigationFooter
            onBack={onClose}
            onNext={handleExport}
            backLabel={t("common:cancel")}
            nextLabel={t("common:export")}
            nextDisabled={selected.length === 0}
            loading={exporting}
          />
        </Box>
      )}
    </Dialog>
  );
}

ExportSessionDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  sessionId: PropTypes.number,
  onClose: PropTypes.func.isRequired,
};
