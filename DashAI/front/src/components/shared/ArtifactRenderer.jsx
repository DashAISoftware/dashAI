import React, { useMemo } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import Plot from "./LazyPlot";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";

import {
  hasHeatmap,
  themeHeatmapLayout,
  themeHeatmapTraces,
} from "../../styles/heatmapDesign";
import { parcatsHoverSx } from "../../styles/parcatsHover";
import withClearLegend from "../../utils/plotlyLegendRoom";
import { applyThemeToLayout } from "../../utils/plotlyTheme";
import withClearParcoordsTicks from "../../utils/plotlyParcoordsTicks";
import plotlyStackedHeight from "../../utils/plotlyStackedHeight";
import themeTableTraces from "../../utils/plotlyTableTheme";
import TableArtifact from "./TableArtifact";

const keepPageScroll = (event) => {
  if (event.target.closest(".gl-container")) event.stopPropagation();
};

/**
 * Renders a single typed artifact ({type, payload, title}) returned by the
 * backend (explainer plots, explorer results). Supported types: "plotly"
 * (payload: plotly JSON string), "table" (payload: {columns, rows,
 * highlight}), "image" (payload: {data, mime}) and "text" (payload: string).
 * Unknown types fall back to preformatted text so nothing is silently lost.
 * The optional height sets the plot height and caps image/table height; it
 * lets callers render larger (for example a fullscreen view). The wheel
 * scrolls the page over a 3D plot unless wheelZoom is set.
 */
function ArtifactRenderer({ artifact, height = 380, wheelZoom = false }) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);

  const parsedFigure = useMemo(() => {
    if (artifact.type !== "plotly") return null;
    try {
      return withClearLegend(
        typeof artifact.payload === "string"
          ? JSON.parse(artifact.payload)
          : artifact.payload,
      );
    } catch (error) {
      console.error("Invalid plotly artifact payload", error);
      return null;
    }
  }, [artifact]);

  const themedLayout = useMemo(() => {
    if (!parsedFigure) return {};
    // User-edited (overridden) figures are rendered verbatim so their saved
    // colors/background survive; only strip fixed sizing. Non-overridden
    // figures follow the app light/dark theme.
    if (artifact.overridden) {
      const { width: _w, height: _h, ...rest } = parsedFigure.layout ?? {};
      return rest;
    }
    const layout = applyThemeToLayout(parsedFigure.layout, theme);
    return hasHeatmap(parsedFigure.data)
      ? themeHeatmapLayout(layout, theme)
      : layout;
  }, [parsedFigure, theme, artifact.overridden]);

  const themedData = useMemo(() => {
    if (!parsedFigure) return [];
    const data = withClearParcoordsTicks(
      parsedFigure.data,
      (artifact.overridden && parsedFigure.layout?.paper_bgcolor) ||
        theme.palette.background.paper,
    );
    if (artifact.overridden) return data;
    return themeHeatmapTraces(themeTableTraces(data, theme), theme);
  }, [parsedFigure, theme, artifact.overridden]);

  const highlightedCells = useMemo(() => {
    if (artifact.type !== "table") return new Set();
    const cells = artifact.payload?.highlight ?? [];
    return new Set(cells.map((cell) => `${cell.row}-${cell.column}`));
  }, [artifact]);

  // react-plotly.js diffs by reference, so a fresh layout object on every
  // render sends Plotly through a full relayout. Ancestors re-render often
  // (starting a drag is enough), and each one would otherwise relayout every
  // mounted plot at once.
  const plotHeight = useMemo(() => {
    const stacked = plotlyStackedHeight(parsedFigure);
    return stacked ? Math.max(height, stacked) : height;
  }, [parsedFigure, height]);

  const plotLayout = useMemo(
    () => ({ ...themedLayout, height: plotHeight, autosize: true }),
    [themedLayout, plotHeight],
  );

  const renderContent = () => {
    switch (artifact.type) {
      case "plotly":
        if (!parsedFigure) return null;
        return (
          <Plot
            data={themedData}
            layout={plotLayout}
            config={{ displayModeBar: false }}
            useResizeHandler
            style={{ width: "100%" }}
          />
        );
      case "table": {
        const { columns = [], rows = [] } = artifact.payload ?? {};
        return (
          <TableArtifact
            columns={columns}
            rows={rows}
            highlightedCells={highlightedCells}
            height={height}
          />
        );
      }
      case "image": {
        const { data = "", mime = "image/png" } = artifact.payload ?? {};
        return (
          <Box
            component="img"
            src={`data:${mime};base64,${data}`}
            alt={artifact.title || t("common:image")}
            sx={{ maxWidth: "100%", maxHeight: height, objectFit: "contain" }}
          />
        );
      }
      case "text":
      default:
        return (
          <Typography variant="body2" sx={{ whiteSpace: "pre-line", p: 1 }}>
            {typeof artifact.payload === "string"
              ? artifact.payload
              : JSON.stringify(artifact.payload, null, 2)}
          </Typography>
        );
    }
  };

  return (
    <Box
      sx={[{ width: "100%" }, parcatsHoverSx(theme)]}
      onWheelCapture={wheelZoom ? undefined : keepPageScroll}
    >
      {artifact.title && (
        <Typography variant="body1" sx={{ mb: 1 }}>
          {artifact.title}
        </Typography>
      )}
      {renderContent()}
    </Box>
  );
}

// Memoized for the same reason: an ancestor re-render must not reach Plotly
// unless the artifact or its size actually changed.
export default React.memo(ArtifactRenderer);

ArtifactRenderer.propTypes = {
  artifact: PropTypes.shape({
    type: PropTypes.string.isRequired,
    payload: PropTypes.any,
    title: PropTypes.string,
    overridden: PropTypes.bool,
  }).isRequired,
  height: PropTypes.number,
  wheelZoom: PropTypes.bool,
};
