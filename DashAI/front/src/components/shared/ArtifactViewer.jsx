import React, { useEffect, useMemo, useRef, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  IconButton,
  Menu,
  MenuItem,
  Tooltip,
  Dialog,
} from "@mui/material";
import DownloadIcon from "@mui/icons-material/Download";
import EditIcon from "@mui/icons-material/Edit";
import OpenInFullIcon from "@mui/icons-material/OpenInFull";
import RestartAltIcon from "@mui/icons-material/RestartAlt";
import { useTheme, alpha } from "@mui/material/styles";
import { useTranslation } from "react-i18next";

import ArtifactRenderer from "./ArtifactRenderer";
import ChartExpandDialog from "./ChartExpandDialog";
import ImagePreviewDialog from "./ImagePreviewDialog";
import DialogHeader from "./DialogHeader";
import PlotLayoutForm from "../notebooks/explorer/plotLayout/PlotLayoutForm";
import PlotlyJsonVisualizer from "../notebooks/explorer/visualizations/PlotlyJsonVisualizer";
import { hasFrames } from "../../utils/plotlyAnimation";
import { applyThemeToLayout } from "../../utils/plotlyTheme";
import { downloadArtifact } from "../../utils/downloadArtifact";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";
import { artifactTitleNode } from "./FeatureClassLabel";

const identity = (artifact) => artifact;

/**
 * Renders one typed artifact as a self contained bordered block. The actions
 * that apply to that artifact (download, plot editing, fullscreen) live in a
 * compact cluster docked to the block's top right corner, revealed on hover
 * or keyboard focus so the resting card stays uncluttered. Plot editing is
 * offered only for plotly artifacts; edits persist when onSaveEdit is given,
 * otherwise they are client side only.
 */
export default function ArtifactViewer({
  artifact,
  onSaveEdit = null,
  onResetEdit = null,
  canReset = false,
  siblingArtifacts = null,
  siblingIndex = 0,
  height = null,
  expandTitle = null,
  expanded = null,
  onExpandedChange = null,
  toDisplay = identity,
}) {
  const theme = useTheme();
  const { t } = useTranslation(["explainers", "common"]);
  const [downloadAnchor, setDownloadAnchor] = useState(null);
  const [editing, setEditing] = useState(false);
  const [localExpanded, setLocalExpanded] = useState(false);
  const [fullscreenIndex, setFullscreenIndex] = useState(siblingIndex);
  const hasSiblings = siblingArtifacts && siblingArtifacts.length > 1;
  const expandControlled = onExpandedChange != null;
  const isExpanded = expandControlled ? Boolean(expanded) : localExpanded;
  const setExpanded = expandControlled ? onExpandedChange : setLocalExpanded;

  // The parent list does not refetch after a save, so hold the edited payload
  // locally and render from it, making a save show immediately. Cleared when
  // the underlying artifact prop actually changes (e.g. a real refetch/reset).
  const [localPayload, setLocalPayload] = useState(null);
  useEffect(() => {
    setLocalPayload(null);
  }, [artifact.payload]);
  // Memoized so the renderer below can bail out on an ancestor re-render: a
  // fresh object here would defeat its memo and relayout the plot.
  const shownArtifact = useMemo(
    () =>
      localPayload != null
        ? { ...artifact, payload: localPayload, overridden: true }
        : artifact,
    [artifact, localPayload],
  );
  const cardArtifact = useMemo(
    () => ({ ...toDisplay(shownArtifact), title: null }),
    [shownArtifact, toDisplay],
  );

  const fullscreenArtifact = hasSiblings
    ? siblingArtifacts[fullscreenIndex]
    : shownArtifact;
  const expandedArtifact = useMemo(
    () => ({ ...toDisplay(fullscreenArtifact), title: null }),
    [fullscreenArtifact, toDisplay],
  );

  const expandedImage =
    !hasSiblings && fullscreenArtifact?.type === "image"
      ? (fullscreenArtifact.payload ?? {})
      : null;

  useEffect(() => {
    if (isExpanded) setFullscreenIndex(siblingIndex);
  }, [isExpanded, siblingIndex]);

  const stepFullscreen = (delta) => {
    if (!hasSiblings) return;
    setFullscreenIndex(
      (fullscreenIndex + delta + siblingArtifacts.length) %
        siblingArtifacts.length,
    );
  };
  // Working copies the form editor mutates. The preview Plot renders from these
  // directly, so edits made in the form show live; the form is the single
  // source of truth, so there is no Plotly edit-event feedback loop.
  const [editData, setEditData] = useState(null);
  const [editLayout, setEditLayout] = useState(null);
  const plotWrapRef = useRef(null);
  const isPlotly = artifact.type === "plotly";

  const figure = useMemo(() => {
    if (!isPlotly) return null;
    try {
      return typeof shownArtifact.payload === "string"
        ? JSON.parse(shownArtifact.payload)
        : shownArtifact.payload;
    } catch (error) {
      console.error("Invalid plotly payload", error);
      return null;
    }
  }, [shownArtifact, isPlotly]);

  const startEdit = () => {
    if (!figure?.data) return;
    setEditData(structuredClone(figure.data));
    // An already-overridden figure keeps its saved colors; a fresh one is
    // themed so the editor starts from the current on-screen appearance.
    setEditLayout(
      shownArtifact.overridden
        ? structuredClone(figure.layout ?? {})
        : applyThemeToLayout(figure.layout, theme),
    );
    setEditing(true);
  };

  const closeEdit = () => {
    setEditing(false);
    setEditData(null);
    setEditLayout(null);
  };

  const saveEdit = async () => {
    try {
      const edited = {
        data: editData,
        layout: editLayout,
        ...(hasFrames(figure) && { frames: figure.frames }),
      };
      if (onSaveEdit && editData) {
        await onSaveEdit(edited);
      }
      // Reflect the save immediately, since the parent list is not refetched.
      setLocalPayload(JSON.stringify(edited));
      closeEdit();
    } catch (error) {
      console.error("Failed to save plot edits", error);
    }
  };

  const findPlotEl = () =>
    plotWrapRef.current
      ? plotWrapRef.current.querySelector(".js-plotly-plot")
      : null;

  const actionButtonSx = {
    color: "text.secondary",
    "&:hover": { color: "text.primary" },
  };

  return (
    <Box
      ref={plotWrapRef}
      sx={{
        position: "relative",
        width: "100%",
        border: `1px solid ${theme.palette.ui.border}`,
        borderRadius: 1,
        bgcolor: theme.palette.ui.box,
        p: 3,
        "& .artifact-actions": {
          opacity: 0,
          transition: "opacity 0.15s ease",
        },
        "&:hover .artifact-actions, &:focus-within .artifact-actions": {
          opacity: 1,
        },
        "@media (hover: none)": {
          "& .artifact-actions": { opacity: 1 },
        },
      }}
    >
      {/* Action cluster, docked to the block corner and attached to this
          artifact's content. */}
      <Box
        className="artifact-actions"
        sx={{
          position: "absolute",
          top: 6,
          right: 6,
          zIndex: 3,
          display: "flex",
          gap: 0.5,
          p: 0.5,
          borderRadius: 1,
          bgcolor: alpha(theme.palette.background.paper, 0.85),
          backdropFilter: "blur(4px)",
          border: `1px solid ${theme.palette.ui.border}`,
        }}
      >
        <Tooltip title={t("explainers:button.download")}>
          <IconButton
            size="small"
            sx={actionButtonSx}
            onClick={(e) =>
              isPlotly
                ? setDownloadAnchor(e.currentTarget)
                : downloadArtifact(artifact)
            }
          >
            <DownloadIcon fontSize="small" />
          </IconButton>
        </Tooltip>
        {isPlotly && figure && (
          <Tooltip title={t("explainers:button.editPlot")}>
            <IconButton size="small" sx={actionButtonSx} onClick={startEdit}>
              <EditIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
        {canReset && onResetEdit && (
          <Tooltip title={t("explainers:button.resetPlot")}>
            <IconButton
              size="small"
              sx={actionButtonSx}
              onClick={() => {
                setLocalPayload(null);
                onResetEdit();
              }}
            >
              <RestartAltIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
        {!expandControlled && (
          <Tooltip title={t("common:openFullWidth")}>
            <IconButton
              size="small"
              sx={actionButtonSx}
              aria-label={t("common:openFullWidth")}
              onClick={() => {
                setFullscreenIndex(siblingIndex);
                setExpanded(true);
              }}
            >
              <OpenInFullIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
      </Box>

      <Menu
        anchorEl={downloadAnchor}
        open={Boolean(downloadAnchor)}
        onClose={() => setDownloadAnchor(null)}
      >
        <MenuItem
          onClick={() => {
            downloadArtifact(artifact, { plotEl: findPlotEl(), format: "png" });
            setDownloadAnchor(null);
          }}
        >
          {t("explainers:button.downloadPng")}
        </MenuItem>
        <MenuItem
          onClick={() => {
            downloadArtifact(artifact, { plotEl: findPlotEl(), format: "svg" });
            setDownloadAnchor(null);
          }}
        >
          {t("explainers:button.downloadSvg")}
        </MenuItem>
      </Menu>

      {/* The instance label is shown once by the parent; suppress the
          per artifact title so it is not repeated on every block. Callers
          that live in a fixed size container (an explorer card) pass an
          explicit height so the figure fits its box instead of overflowing
          it; everyone else gets the renderer's own default. */}
      <ArtifactRenderer
        artifact={cardArtifact}
        {...(height != null && { height })}
      />

      {/* Edit dialog: a live plot preview beside the shared form layout
          editor (reused from the explorer view). The form mutates editData /
          editLayout and the preview renders from them, so edits show live. */}
      <Dialog
        open={editing}
        onClose={closeEdit}
        maxWidth={false}
        slotProps={{
          paper: {
            sx: [
              dialogSurfaceSx,
              {
                width: "90vw",
                maxWidth: "none",
                height: "85vh",
                display: "flex",
                flexDirection: "column",
              },
            ],
          },
        }}
      >
        <DialogHeader
          title={t("explainers:button.editPlot")}
          icon={
            <Box sx={iconTileSx(theme, theme.palette.primary.main, 32)}>
              <EditIcon sx={{ fontSize: 17 }} />
            </Box>
          }
          onClose={closeEdit}
        />
        <Box
          sx={{
            display: "flex",
            flexDirection: { xs: "column", md: "row" },
            flex: 1,
            minHeight: 0,
            overflow: "hidden",
          }}
        >
          {/* Live preview: reuses the explorer's plot viewer so it shows the
              same overlay icon buttons (zoom, reset, fullscreen, download). */}
          <Box
            sx={{
              flex: 1,
              minWidth: 0,
              minHeight: 0,
              overflow: "auto",
              p: 4,
              borderTop: `1px solid ${theme.palette.divider}`,
            }}
          >
            {editData && (
              <PlotlyJsonVisualizer
                data={
                  toDisplay({
                    type: "plotly",
                    payload: {
                      data: editData,
                      layout: editLayout,
                      frames: figure?.frames,
                    },
                  }).payload
                }
                fillHeight
              />
            )}
          </Box>
          {/* Form layout/trace editor */}
          <Box
            sx={{
              width: { xs: "100%", md: 340 },
              flexShrink: 0,
              borderTop: `1px solid ${theme.palette.divider}`,
              borderLeft: { md: `1px solid ${theme.palette.divider}` },
              minHeight: 0,
              overflow: "hidden",
            }}
          >
            {editData && (
              <PlotLayoutForm
                data={editData}
                setData={setEditData}
                layout={editLayout}
                setLayout={setEditLayout}
                onSave={saveEdit}
              />
            )}
          </Box>
        </Box>
      </Dialog>

      {expandedImage ? (
        <ImagePreviewDialog
          open={isExpanded}
          onClose={() => setExpanded(false)}
          src={`data:${expandedImage.mime ?? "image/png"};base64,${expandedImage.data ?? ""}`}
          alt={fullscreenArtifact?.title || t("common:image")}
          title={
            expandTitle ||
            artifactTitleNode(fullscreenArtifact?.title) ||
            t("common:image")
          }
        />
      ) : (
        <ChartExpandDialog
          open={isExpanded}
          onClose={() => setExpanded(false)}
          title={
            expandTitle ||
            artifactTitleNode(fullscreenArtifact?.title) ||
            t("common:chart")
          }
          interactive={fullscreenArtifact?.type === "plotly"}
          position={
            hasSiblings
              ? {
                  index: fullscreenIndex,
                  total: siblingArtifacts.length,
                  onStep: stepFullscreen,
                }
              : null
          }
        >
          {(expandedHeight) => (
            <ArtifactRenderer
              artifact={expandedArtifact}
              height={expandedHeight}
            />
          )}
        </ChartExpandDialog>
      )}
    </Box>
  );
}

ArtifactViewer.propTypes = {
  artifact: PropTypes.shape({
    type: PropTypes.string.isRequired,
    payload: PropTypes.any,
    title: PropTypes.string,
    role: PropTypes.string,
  }).isRequired,
  onSaveEdit: PropTypes.func,
  onResetEdit: PropTypes.func,
  canReset: PropTypes.bool,
  siblingArtifacts: PropTypes.array,
  siblingIndex: PropTypes.number,
  height: PropTypes.number,
  expandTitle: PropTypes.node,
  expanded: PropTypes.bool,
  onExpandedChange: PropTypes.func,
  toDisplay: PropTypes.func,
};
