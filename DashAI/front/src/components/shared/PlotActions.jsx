import { useState } from "react";
import PropTypes from "prop-types";
import { Box, IconButton, Tooltip, Menu, MenuItem } from "@mui/material";
import Plot from "react-plotly.js";
import DownloadIcon from "@mui/icons-material/Download";
import OpenInFullIcon from "@mui/icons-material/OpenInFull";
import { alpha } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { downloadArtifact } from "../../utils/downloadArtifact";
import ChartExpandDialog from "./ChartExpandDialog";

/**
 * Download + fullscreen affordance for a plain (non artifact) Plotly chart -
 * Live Metrics panels and session comparison graphs build their `data`/
 * `layout` client side from raw metrics, so they have no backend artifact to
 * hand ArtifactViewer. This reuses the same PNG/SVG export plumbing
 * (`downloadArtifact`) and the same lightbox look, without the edit chrome
 * those charts don't need.
 */
export default function PlotActions({
  getContainer,
  data,
  layout,
  filename,
  sx,
}) {
  const { t } = useTranslation(["explainers", "common"]);
  const [anchorEl, setAnchorEl] = useState(null);
  const [fullscreen, setFullscreen] = useState(false);

  const actionButtonSx = {
    color: "text.secondary",
    "&:hover": { color: "text.primary" },
  };

  const handleDownload = (format) => {
    setAnchorEl(null);
    const container = getContainer();
    const plotEl = container?.querySelector(".js-plotly-plot");
    if (!plotEl) return;
    downloadArtifact({ type: "plotly", title: filename }, { plotEl, format });
  };

  return (
    <>
      <Box
        className="plot-actions"
        sx={{
          display: "flex",
          gap: 0.5,
          p: 0.5,
          borderRadius: 1,
          bgcolor: (theme) => alpha(theme.palette.background.paper, 0.85),
          backdropFilter: "blur(4px)",
          border: (theme) => `1px solid ${theme.palette.ui.border}`,
          ...sx,
        }}
      >
        <Tooltip title={t("explainers:button.download")}>
          <IconButton
            size="small"
            onClick={(e) => setAnchorEl(e.currentTarget)}
            sx={actionButtonSx}
          >
            <DownloadIcon fontSize="small" />
          </IconButton>
        </Tooltip>
        <Tooltip title={t("common:openFullWidth")}>
          <IconButton
            size="small"
            aria-label={t("common:openFullWidth")}
            onClick={() => setFullscreen(true)}
            sx={actionButtonSx}
          >
            <OpenInFullIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>

      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={() => setAnchorEl(null)}
      >
        <MenuItem onClick={() => handleDownload("png")}>
          {t("explainers:button.downloadPng")}
        </MenuItem>
        <MenuItem onClick={() => handleDownload("svg")}>
          {t("explainers:button.downloadSvg")}
        </MenuItem>
      </Menu>

      <ChartExpandDialog
        open={fullscreen}
        onClose={() => setFullscreen(false)}
        title={filename || t("common:chart")}
      >
        {(height) => (
          <Plot
            data={data}
            layout={{ ...layout, autosize: true, height }}
            useResizeHandler
            style={{ width: "100%" }}
            config={{ responsive: true, displayModeBar: false }}
          />
        )}
      </ChartExpandDialog>
    </>
  );
}

PlotActions.propTypes = {
  getContainer: PropTypes.func.isRequired,
  data: PropTypes.array.isRequired,
  layout: PropTypes.object,
  filename: PropTypes.string,
  sx: PropTypes.object,
};
