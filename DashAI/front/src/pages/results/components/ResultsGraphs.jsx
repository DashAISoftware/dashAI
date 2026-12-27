import PropTypes from "prop-types";
import React, { useEffect, useMemo, useState } from "react";
import { Box, Typography } from "@mui/material";
import { useSnackbar } from "notistack";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";

import { getComponents } from "../../../api/component";
import { heatmapMaking, smallMultiplesMaking } from "../constants/graphsMaking";
import { heatmapLayout } from "../../../styles/heatmapDesign";
import ResultsGraphsLayout from "./ResultsGraphsLayout";
import EmptyStateMark from "../../../components/shared/logo/EmptyStateMark";
import { logoPatternSx } from "../../../components/shared/logo/logoPatternSx";

function ResultsGraphs({
  runs,
  selectedSplit: splitProp = undefined,
  onSplitChange = undefined,
  metrics: metricsProp = null,
}) {
  const { enqueueSnackbar } = useSnackbar();
  const theme = useTheme();
  const { t } = useTranslation(["models"]);

  // Internal split state — used only when no controlled prop is provided
  const [internalSplit, setInternalSplit] = useState("train");
  const [selectedMetrics, setSelectedMetrics] = useState([]);
  const [chartData, setChartData] = useState({});
  // { MetricName: { maximize: bool } } — fetched once on mount
  const [metricsMetadata, setMetricsMetadata] = useState({});
  const [metricLabels, setMetricLabels] = useState({});
  // Run ids the user deselected from the legend — excluded from the charts
  // but still listed (dimmed) so they can be toggled back on.
  const [hiddenRunIds, setHiddenRunIds] = useState(() => new Set());

  // Controlled or uncontrolled split
  const selectedSplit = splitProp ?? internalSplit;

  // Metric maximize direction — reused from the caller's cache when passed,
  // otherwise fetched once on mount (e.g. when used outside the models module).
  useEffect(() => {
    const applyMetrics = (components) => {
      const meta = {};
      const labels = {};
      components.forEach((c) => {
        meta[c.name] = c.metadata;
        labels[c.name] = c.display_name || c.name;
      });
      setMetricsMetadata(meta);
      setMetricLabels(labels);
    };

    if (metricsProp) {
      applyMetrics(metricsProp);
      return;
    }

    getComponents({ selectTypes: ["Metric"] })
      .then(applyMetrics)
      .catch((error) => {
        console.error(
          "Failed to fetch metric metadata for results heatmap.",
          error,
        );
        enqueueSnackbar(t("models:error.metricMetadataFetch"), {
          variant: "warning",
        });
      });
  }, [metricsProp, enqueueSnackbar, t]);

  const finishedRuns = useMemo(
    () => runs.filter((r) => r.status === 3),
    [runs],
  );

  const availableMetrics = useMemo(() => {
    const sets = {
      train: new Set(),
      validation: new Set(),
      test: new Set(),
      full: new Set(),
    };
    // A metric with no value on a run (MAPE on a zero) still has its column:
    // the run says why, under {split}_metrics_unavailable.
    finishedRuns.forEach((run) => {
      Object.entries(sets).forEach(([split, names]) => {
        [run[`${split}_metrics`], run[`${split}_metrics_unavailable`]].forEach(
          (values) => Object.keys(values ?? {}).forEach((m) => names.add(m)),
        );
      });
    });
    return {
      train: Array.from(sets.train),
      validation: Array.from(sets.validation),
      test: Array.from(sets.test),
      full: Array.from(sets.full),
    };
  }, [finishedRuns]);

  // Auto-select a split only when running in uncontrolled mode. Train is
  // always the default landing split when entering a session; only fall
  // back to another split if train genuinely has no metrics to show.
  useEffect(() => {
    if (splitProp !== undefined) return;
    if (availableMetrics.train.length > 0) setInternalSplit("train");
    else if (availableMetrics.validation.length > 0)
      setInternalSplit("validation");
    else if (availableMetrics.test.length > 0) setInternalSplit("test");
    // A clustering run has no train/validation/test metrics at all, so it
    // falls through to the split it does have.
    else if (availableMetrics.full.length > 0) setInternalSplit("full");
  }, [availableMetrics, splitProp]);

  useEffect(() => {
    setSelectedMetrics(availableMetrics[selectedSplit] ?? []);
  }, [selectedSplit, availableMetrics]);

  useEffect(() => {
    if (finishedRuns.length === 0 || selectedMetrics.length === 0) {
      setChartData({});
      return;
    }

    try {
      const metricsKey = `${selectedSplit}_metrics`;

      // Bar view: one small chart per metric (small multiples) instead of
      // one combined chart, so metrics with different scales/ranges never
      // share an axis. Every run keeps the same color across all panels.
      const { panels, legend, yaxis } = smallMultiplesMaking(
        finishedRuns,
        hiddenRunIds,
        selectedMetrics,
        metricsKey,
        theme,
        metricsMetadata,
        metricLabels,
      );

      // Heatmap is a single all-runs trace, unchanged.
      const heatmap = heatmapMaking(
        finishedRuns,
        hiddenRunIds,
        selectedMetrics,
        metricsKey,
        theme,
        metricsMetadata,
        metricLabels,
        [t("models:label.heatmapWorst"), t("models:label.heatmapBest")],
        t("common:na"),
      );

      const baseLayout = heatmapLayout(theme, heatmap[0]?.y ?? []);
      setChartData({
        heatmapLayout: {
          ...baseLayout,
          xaxis: { ...baseLayout.xaxis, showgrid: false },
          yaxis: { ...baseLayout.yaxis, showgrid: false, autorange: true },
        },
        bar: panels,
        legend,
        yaxis,
        heatmap,
      });
    } catch (error) {
      enqueueSnackbar(t("models:error.errorProcesingExperimentResults"), {
        variant: "error",
      });
      console.error(error);
    }
  }, [
    finishedRuns,
    hiddenRunIds,
    selectedSplit,
    selectedMetrics,
    theme,
    metricsMetadata,
    metricLabels,
    enqueueSnackbar,
    t,
  ]);

  // Reset deselected runs whenever the underlying run set changes (e.g. a
  // run is deleted or a new one finishes), so a stale id can't stay hidden.
  useEffect(() => {
    const validIds = new Set(finishedRuns.map((r) => r.id));
    setHiddenRunIds((prev) => {
      const next = new Set([...prev].filter((id) => validIds.has(id)));
      return next.size === prev.size ? prev : next;
    });
  }, [finishedRuns]);

  const handleToggleMetric = (metric) => {
    const canonicalOrder = availableMetrics[selectedSplit] ?? [];
    setSelectedMetrics((prev) => {
      if (prev.includes(metric)) {
        return prev.filter((m) => m !== metric);
      }
      const next = new Set([...prev, metric]);
      return canonicalOrder.filter((m) => next.has(m));
    });
  };
  const handleSelectAll = () =>
    setSelectedMetrics(availableMetrics[selectedSplit] ?? []);
  const handleClearAll = () => setSelectedMetrics([]);

  const handleToggleRun = (runId) => {
    setHiddenRunIds((prev) => {
      const next = new Set(prev);
      if (next.has(runId)) {
        next.delete(runId);
      } else {
        next.add(runId);
      }
      return next;
    });
  };

  if (finishedRuns.length === 0) {
    return (
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 2,
          py: 16,
          ...logoPatternSx(theme),
        }}
      >
        <EmptyStateMark />
        <Typography variant="body1" color="text.secondary">
          {t("models:label.noCompletedRuns")}
        </Typography>
      </Box>
    );
  }

  const currentMetrics = availableMetrics[selectedSplit] ?? [];

  return (
    <ResultsGraphsLayout
      currentMetrics={currentMetrics}
      selectedMetrics={selectedMetrics}
      handleToggleMetric={handleToggleMetric}
      handleSelectAll={handleSelectAll}
      handleClearAll={handleClearAll}
      metricLabels={metricLabels}
      chartData={chartData}
      onToggleRun={handleToggleRun}
      sessionId={finishedRuns[0]?.model_session_id}
    />
  );
}

ResultsGraphs.propTypes = {
  runs: PropTypes.array.isRequired,
  selectedSplit: PropTypes.string,
  onSplitChange: PropTypes.func,
  metrics: PropTypes.array,
};

export default ResultsGraphs;
