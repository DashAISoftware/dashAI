import React, { useState, useCallback, memo, useMemo } from "react";
import { Box, Divider, Stack, Chip, alpha } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import DashButton from "../../../shared/DashButton";
import { InfoHeading } from "../../../models/session/InfoSheet";
import GeneralForm from "./forms/GeneralForm";
import TraceForm from "./forms/TraceForm";
import XAxisForm from "./forms/XAxisForm";
import YAxisForm from "./forms/YAxisForm";
import LegendForm from "./forms/LegendForm";
import DimensionsForm from "./forms/DimensionsForm";
import { useTranslation } from "react-i18next";

const WITHOUT_X_AND_Y = new Set([
  "pie",
  "sankey",
  "scatter3d",
  "scatterpolar",
  "scatterternary",
  "sunburst",
  "surface",
  "treemap",
]);

const PlotLayoutForm = memo(function PlotLayoutForm({
  data,
  setData,
  layout,
  setLayout,
  onSave,
  sx = {},
}) {
  const { t } = useTranslation(["datasets", "common"]);
  const theme = useTheme();
  const [modified, setModified] = useState(false);
  const [localLayout, setLocalLayout] = useState(() => structuredClone(layout));
  const [localData, setLocalData] = useState(() => structuredClone(data));
  const [activeSection, setActiveSection] = useState("general");

  const hasDimensions = data?.[0]?.dimensions;
  const hasXAndY =
    !Array.isArray(data) ||
    data.length === 0 ||
    data.some((trace) => !WITHOUT_X_AND_Y.has(trace.type));
  const sections = useMemo(
    () => [
      { key: "general", label: t("datasets:label.generalSettings") },
      ...(Array.isArray(data)
        ? data.map((trace, i) => ({
            key: `trace-${i}`,
            label: t("datasets:label.traceIdx", {
              index: i + 1,
              trace:
                (trace.name || "")
                  .replace(/_<br>/g, "_")
                  .replace(/<br>/g, " ") || trace.type,
            }),
          }))
        : []),
      ...(hasDimensions
        ? [{ key: "dimensions", label: t("datasets:label.dimensionsLabels") }]
        : hasXAndY
          ? [
              { key: "xaxis", label: t("datasets:label.xAxis") },
              { key: "yaxis", label: t("datasets:label.yAxis") },
            ]
          : []),
      { key: "legend", label: t("datasets:label.legend", "Legend") },
    ],
    [data, t, hasDimensions, hasXAndY],
  );

  // Ensure activeSection is valid when data changes
  const validSection = sections.find((s) => s.key === activeSection)
    ? activeSection
    : "general";

  const handleTraceChange = useCallback(
    (index, path, value) => {
      const newData = [...data];
      const newTrace = structuredClone(newData[index]);
      const keys = path.split(".");
      let obj = newTrace;
      for (let i = 0; i < keys.length - 1; i++) {
        const k = keys[i];
        obj[k] = obj[k] || {};
        obj = obj[k];
      }
      obj[keys[keys.length - 1]] = value;
      newData[index] = newTrace;
      setData(newData);
      setModified(true);
    },
    [data, setData],
  );

  const handleChange = useCallback(
    (field, value) => {
      setLayout({ ...layout, [field]: value });
      setModified(true);
    },
    [layout, setLayout],
  );

  const handleCancel = useCallback(() => {
    setLayout(structuredClone(localLayout));
    setData(structuredClone(localData));
    setModified(false);
  }, [localLayout, localData, setLayout, setData]);

  const handleSave = useCallback(() => {
    setLocalData(structuredClone(data));
    setLocalLayout(structuredClone(layout));
    setModified(false);
    onSave();
  }, [data, layout, onSave]);

  const handleAxisChange = useCallback(
    (axis, field, value) => {
      setLayout({
        ...layout,
        [axis]: { ...layout[axis], [field]: value },
      });
      setModified(true);
    },
    [layout, setLayout],
  );

  if (!layout) return null;

  const renderActiveTrace = () => {
    const idx = parseInt(validSection.split("-")[1], 10);
    const trace = Array.isArray(data) ? data[idx] : null;
    return trace ? (
      <TraceForm
        layout={layout}
        trace={trace}
        index={idx}
        handleTraceChange={handleTraceChange}
        handleChange={handleChange}
      />
    ) : null;
  };

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        bgcolor: "background.paper",
        color: "text.primary",
        ...sx,
      }}
    >
      {/* Header */}
      <Box sx={{ px: 4, pt: 3, flexShrink: 0 }}>
        <InfoHeading>{t("datasets:label.editPlotLayout")}</InfoHeading>
      </Box>

      {/* Pill tab bar */}
      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          gap: 1.5,
          px: 4,
          pb: 3,
          borderBottom: `1px solid ${theme.palette.divider}`,
          flexShrink: 0,
        }}
      >
        {sections.map((section) => {
          const isActive = validSection === section.key;
          return (
            <Chip
              key={section.key}
              label={section.label}
              size="small"
              onClick={() => setActiveSection(section.key)}
              aria-pressed={isActive}
              sx={{
                fontSize: "body2.fontSize",
                fontWeight: isActive ? 650 : 500,
                height: 26,
                bgcolor: isActive
                  ? alpha(theme.palette.primary.main, 0.12)
                  : "transparent",
                color: isActive ? "primary.main" : "text.secondary",
                border: "1px solid",
                borderColor: isActive
                  ? alpha(theme.palette.primary.main, 0.5)
                  : theme.palette.ui.borderMed,
                borderRadius: "11px",
                cursor: "pointer",
                "& .MuiChip-label": { px: 2.5 },
                "&:hover": {
                  bgcolor: isActive
                    ? alpha(theme.palette.primary.main, 0.2)
                    : alpha(theme.palette.primary.main, 0.04),
                  borderColor: "primary.light",
                },
              }}
            />
          );
        })}
      </Box>

      {/* Active section content */}
      <Box
        sx={{
          flex: 1,
          overflowY: "auto",
          p: 4,
          "& .MuiInputBase-root": {
            minHeight: 34,
            fontSize: "subtitle2.fontSize",
            borderRadius: `${theme.layout.radius.control}px`,
          },
          "& .MuiInputBase-input": {
            paddingTop: "4px",
            paddingBottom: "4px",
          },
          "& .MuiInputLabel-root": {
            position: "static",
            transform: "none",
            maxWidth: "none",
            whiteSpace: "normal",
            mb: 1,
            fontSize: "body2.fontSize",
            lineHeight: 1.35,
            color: "text.secondary",
          },
          "& .MuiInputLabel-root.Mui-focused": { color: "primary.main" },
          "& .MuiOutlinedInput-notchedOutline": { top: 0 },
          "& .MuiOutlinedInput-notchedOutline legend": { display: "none" },
        }}
      >
        {validSection === "general" && (
          <GeneralForm layout={layout} handleChange={handleChange} />
        )}
        {validSection.startsWith("trace-") && renderActiveTrace()}
        {validSection === "dimensions" && (
          <DimensionsForm data={data} handleTraceChange={handleTraceChange} />
        )}
        {validSection === "xaxis" && (
          <XAxisForm
            data={data}
            layout={layout}
            handleAxisChange={handleAxisChange}
            handleTraceChange={handleTraceChange}
          />
        )}
        {validSection === "yaxis" && (
          <YAxisForm
            data={data}
            layout={layout}
            handleAxisChange={handleAxisChange}
            handleTraceChange={handleTraceChange}
          />
        )}
        {validSection === "legend" && (
          <LegendForm layout={layout} handleChange={handleChange} />
        )}
      </Box>

      <Divider sx={{ flexShrink: 0 }} />

      {/* Save / Cancel footer */}
      <Stack
        direction="row"
        spacing={2}
        justifyContent="flex-end"
        sx={{ p: 4, flexShrink: 0 }}
      >
        <DashButton onClick={handleCancel} disabled={!modified}>
          {t("common:cancel")}
        </DashButton>
        <DashButton tone="primary" onClick={handleSave} disabled={!modified}>
          {t("common:save")}
        </DashButton>
      </Stack>
    </Box>
  );
});

export default PlotLayoutForm;
