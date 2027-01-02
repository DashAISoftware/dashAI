import { Box, CircularProgress, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import Plot, { usePlotReady } from "../shared/LazyPlot";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import ResultsGraphsParameters from "../../pages/results/components/ResultsGraphsParameters";
import SegmentedControl from "../shared/SegmentedControl";
import PlotActions from "../shared/PlotActions";
import { getTraceColors } from "../../utils/chartColors";
import { useStrategyMetadata } from "../../hooks/useStrategyKind";
import {
  hasValidationPartition,
  STRATEGY_KINDS,
} from "../../utils/splitsPayload";
import { useModels } from "./ModelsContext";
import { metricSummary } from "../../utils/metricSummary";
import { componentLabels } from "../../utils/componentLabel";
import EmptyStateMark from "../shared/logo/EmptyStateMark";
import { logoPatternSx } from "../shared/logo/logoPatternSx";

const SPLITS = ["TRAIN", "VALIDATION", "TEST"];

const NO_SAVED_SELECTIONS = {
  TRAIN: null,
  VALIDATION: null,
  TEST: null,
  FULL: null,
};

// Non-iterative models (e.g. plain scikit-learn ones) never call
// calculate_metrics during training, so the only row the backend ever writes
// for TRAIN/VALIDATION is a single final "LAST" value - the same story TEST
// always has, since it's only ever computed once at the end regardless of
// model. The live-metrics websocket only understands TRIAL/STEP/EPOCH levels,
// so without this fallback that single final value has nowhere to render and
// the tab just shows "no metrics available" even though the value exists.
// Used only for splits with zero real TRIAL/STEP/EPOCH data (see
// `hasAnyRealMetrics` below), so it never overwrites/mixes with a real curve.
function toFallbackBuckets(rawMetrics) {
  if (!rawMetrics) return null;
  const formatted = {};
  for (const metricName in rawMetrics) {
    const value = rawMetrics[metricName];
    formatted[metricName] = Array.isArray(value)
      ? value
      : [{ step: 1, value, timestamp: new Date().toISOString() }];
  }
  if (Object.keys(formatted).length === 0) return null;
  return { TRIAL: formatted, STEP: formatted, EPOCH: formatted };
}

// A clustering run has no curve at all: it produces one value over the whole
// dataset, which the backend writes at LAST level.
function toFallbackLastBucket(rawMetrics) {
  const buckets = toFallbackBuckets(rawMetrics);
  return buckets ? { LAST: buckets.TRIAL } : null;
}

function hasAnyRealMetrics(splitData) {
  if (!splitData) return false;
  return ["TRIAL", "STEP", "EPOCH"].some(
    (lvl) => splitData[lvl] && Object.keys(splitData[lvl]).length > 0,
  );
}

export function LiveMetricsChart({ run, modelSessionDetail = null }) {
  const { t } = useTranslation("models");
  const theme = useTheme();
  const plotReady = usePlotReady();
  const [pickedLevel, setPickedLevel] = useState(null);
  const [split, setSplit] = useState("TRAIN");
  const modelsContext = useModels();
  const selectedSession = modelsContext?.selectedSession ?? null;
  const strategyName = selectedSession?.evaluation_strategy ?? null;
  const allMetrics = modelsContext?.allMetrics;
  const metricLabels = useMemo(() => componentLabels(allMetrics), [allMetrics]);
  const strategyMetadata = useStrategyMetadata(strategyName);
  // A strategy that carves nothing (clustering) records one full-dataset score
  // per metric and nothing else, so FULL is the only split there is to show.
  const usesFullMetrics = strategyMetadata?.kind === STRATEGY_KINDS.FULL;
  const [data, setData] = useState({});
  const [loadedRunId, setLoadedRunId] = useState(null);
  const [savedSelections, setSavedSelections] = useState(NO_SAVED_SELECTIONS);

  const socketRef = useRef(null);

  // When a new training starts, clear all previous metrics. Kept separate
  // from the WebSocket effect below purely for readability — the socket
  // itself still needs to reopen on every status change (see that effect's
  // comment) so this doesn't dedupe or skip re-running.
  useEffect(() => {
    const isStarting = run.status === 1 || run.status === 2;
    if (isStarting) {
      setData({});
      setSavedSelections(NO_SAVED_SELECTIONS);
    }
  }, [run.status]);

  useEffect(() => {
    const wsOrigin = new URL(
      import.meta.env.VITE_API_URL || "/",
      window.location.origin,
    ).origin;
    let wsUrl;
    try {
      wsUrl = new URL(`/api/v1/metrics/ws/${run.id}`, wsOrigin);
    } catch (e) {
      console.error("Invalid WebSocket base URL:", wsOrigin, e);
      return;
    }
    if (wsUrl.protocol === "http:") {
      wsUrl.protocol = "ws:";
    } else if (wsUrl.protocol === "https:") {
      wsUrl.protocol = "wss:";
    }
    const ws = new WebSocket(wsUrl.toString());
    let receivedSnapshot = false;

    ws.onmessage = (event) => {
      const incoming = JSON.parse(event.data);
      const isSnapshot = !receivedSnapshot;
      receivedSnapshot = true;

      setLoadedRunId(run.id);
      setData((prev) => {
        const next = isSnapshot ? {} : structuredClone(prev);

        for (const splitKey in incoming) {
          if (splitKey === "run_status") continue;
          next[splitKey] ??= {};

          for (const levelKey in incoming[splitKey]) {
            next[splitKey][levelKey] ??= {};

            for (const metricName in incoming[splitKey][levelKey]) {
              const incomingPoints = incoming[splitKey][levelKey][metricName];

              if (!Array.isArray(next[splitKey][levelKey][metricName])) {
                next[splitKey][levelKey][metricName] = [...incomingPoints];
              } else {
                next[splitKey][levelKey][metricName].push(...incomingPoints);
              }
            }
          }
        }

        return next;
      });
    };

    ws.onerror = (error) => {
      console.error("WebSocket error:", error);
    };

    ws.onclose = () => {
      if (!receivedSnapshot) setLoadedRunId(run.id);
    };

    socketRef.current = ws;

    return () => {
      ws.onclose = null;
      try {
        if (ws.readyState === WebSocket.CONNECTING) {
          ws.onerror = null;
          ws.onopen = () => ws.close();
        } else {
          ws.close();
        }
      } catch (e) {
        console.log("WebSocket already closed");
      }
    };
  }, [run.id, run.status]);

  // The session detail (with train/validation/test metric names) is fetched
  // once by the parent (useRunResultsData) and passed down, instead of this
  // component independently re-fetching the same /model-session/{id}.
  useEffect(() => {
    if (usesFullMetrics) setSplit("FULL");
  }, [usesFullMetrics]);

  // Fallback bucket per split, built from the run's final metrics rather
  // than the websocket. Only ever read when the split has zero real
  // TRIAL/STEP/EPOCH data (see `splitHasRealData` below), so it never
  // overwrites or mixes with an actual curve.
  const fallbackBySplit = useMemo(
    () => ({
      TRAIN: toFallbackBuckets(run.train_metrics),
      VALIDATION: toFallbackBuckets(run.validation_metrics),
      TEST: toFallbackBuckets(run.test_metrics),
      FULL: toFallbackLastBucket(run.full_metrics),
    }),
    [
      run.train_metrics,
      run.validation_metrics,
      run.test_metrics,
      run.full_metrics,
    ],
  );

  const splitHasRealData = hasAnyRealMetrics(data[split]);
  const splitFallback = fallbackBySplit[split];

  // A split with no real curve at all (e.g. a non-iterative model with no
  // hyperparameter optimization) only ever has a single final value - the
  // fallback exposes it as if every level had that one point, same as the
  // three toggle buttons below already do for a real curve.
  const splitHasFallbackData =
    !splitHasRealData && Object.keys(splitFallback?.TRIAL ?? {}).length > 0;

  const hasTrialData = splitHasRealData
    ? Boolean(data[split]?.TRIAL && Object.keys(data[split].TRIAL).length > 0)
    : splitHasFallbackData;
  const hasStepData = splitHasRealData
    ? Boolean(data[split]?.STEP && Object.keys(data[split].STEP).length > 0)
    : splitHasFallbackData;
  const hasEpochData = splitHasRealData
    ? Boolean(data[split]?.EPOCH && Object.keys(data[split].EPOCH).length > 0)
    : splitHasFallbackData;
  // FULL only ever carries a single final value, which the backend writes at
  // LAST level, so this one reads its own fallback bucket.
  const hasLastData = splitHasRealData
    ? Boolean(data[split]?.LAST && Object.keys(data[split].LAST).length > 0)
    : Object.keys(splitFallback?.LAST ?? {}).length > 0;

  const level = useMemo(() => {
    if (usesFullMetrics) return hasLastData ? "LAST" : null;
    const levelsWithData = [
      hasEpochData && "EPOCH",
      hasStepData && "STEP",
      hasTrialData && "TRIAL",
    ].filter(Boolean);
    if (levelsWithData.includes(pickedLevel)) return pickedLevel;
    return levelsWithData[0] ?? null;
  }, [
    usesFullMetrics,
    hasLastData,
    hasEpochData,
    hasStepData,
    hasTrialData,
    pickedLevel,
  ]);

  const sessionDetail =
    modelSessionDetail ??
    (selectedSession?.id === run.model_session_id ? selectedSession : null);

  const availableMetrics = useMemo(
    () => ({
      TRAIN: sessionDetail?.train_metrics ?? [],
      VALIDATION: sessionDetail?.validation_metrics ?? [],
      TEST: sessionDetail?.test_metrics ?? [],
      FULL: run.full_metrics ? Object.keys(run.full_metrics) : [],
    }),
    [sessionDetail, run.full_metrics],
  );

  const filteredMetrics = useMemo(() => {
    const metrics = splitHasRealData
      ? (data[split]?.[level] ?? {})
      : (splitFallback?.[level] ?? {});
    const allowedMetrics = availableMetrics[split] ?? [];
    return Object.fromEntries(
      Object.entries(metrics).filter(([name]) => allowedMetrics.includes(name)),
    );
  }, [data, split, level, availableMetrics, splitHasRealData, splitFallback]);

  const metricNames = useMemo(
    () => Object.keys(filteredMetrics).sort(),
    [filteredMetrics],
  );

  const selectedMetrics = useMemo(() => {
    const savedSelection = savedSelections[split];
    if (savedSelection === null) return metricNames;
    return savedSelection.filter((m) => metricNames.includes(m));
  }, [savedSelections, split, metricNames]);

  // Compact final-value summary for whichever split is selected — same
  // numbers shown in the session's comparison table, scoped to the split
  // currently picked here instead of a fixed one. A metric the run could not
  // compute keeps its place, with the reason.
  const summaryMetrics = useMemo(
    () => metricSummary(run, split.toLowerCase()),
    [run, split],
  );

  // One small panel per metric — each keeps its own x/y scale instead of
  // sharing a single overlaid axis, same "small multiples" approach used for
  // the session results charts.
  const panels = useMemo(() => {
    const colors = getTraceColors(theme);
    return selectedMetrics.map((metricName, idx) => {
      const points = (filteredMetrics[metricName] ?? [])
        .slice()
        .sort((a, b) => a.step - b.step);
      return {
        metric: metricName,
        x: points.map((p) => p.step),
        y: points.map((p) => p.value),
        color: colors[idx % colors.length],
      };
    });
  }, [selectedMetrics, filteredMetrics, theme]);

  const levelLabel = useMemo(() => {
    if (!level) return "";
    return t(`models:label.${level.toLowerCase()}`);
  }, [level, t]);

  const saveSelection = (selection) => {
    setSavedSelections((prev) => ({ ...prev, [split]: selection }));
  };

  const handleToggleMetric = (metric) => {
    const canonicalOrder = Object.keys(filteredMetrics);
    const newSelection = selectedMetrics.includes(metric)
      ? selectedMetrics.filter((m) => m !== metric)
      : canonicalOrder.filter(
          (m) => m === metric || selectedMetrics.includes(m),
        );
    saveSelection(newSelection);
  };

  const handleSelectAll = () => {
    saveSelection(Object.keys(filteredMetrics));
  };

  const handleClearAll = () => {
    saveSelection([]);
  };

  const handleLevelChange = (newLevel) => {
    setPickedLevel(newLevel);
  };

  // A session only produces test metrics when it reserved rows the training
  // never saw, and its configured metric lists are what say so.
  const hasTestSplit = useMemo(() => {
    if (!sessionDetail) return true;
    return (sessionDetail.test_metrics ?? []).length > 0;
  }, [sessionDetail]);

  const availableSplits = useMemo(() => {
    const scored = strategyMetadata?.scored_splits;
    const offered = Array.isArray(scored)
      ? SPLITS.filter((name) => scored.includes(name.toLowerCase()))
      : SPLITS;
    const existing = offered.filter(
      (name) =>
        (name !== "TEST" || hasTestSplit) &&
        (name !== "VALIDATION" || hasValidationPartition(sessionDetail)),
    );
    return existing.length > 0 ? existing : SPLITS;
  }, [strategyMetadata, hasTestSplit, sessionDetail]);

  // Never leave the group pointing at a button that is no longer rendered.
  useEffect(() => {
    // FULL is never among the offered splits: a clustering run sets it on
    // purpose and it must survive this reset.
    setSplit((current) =>
      current === "FULL" || availableSplits.includes(current)
        ? current
        : availableSplits[0],
    );
  }, [availableSplits]);

  return (
    <Box
      sx={{
        p: 2,
        display: "grid",
        gridTemplateColumns: "1fr auto",
        columnGap: 2,
        rowGap: 4,
      }}
    >
      <Box sx={{ gridColumn: "1", gridRow: "1" }}>
        <ResultsGraphsParameters
          currentMetrics={Object.keys(filteredMetrics)}
          selectedMetrics={selectedMetrics}
          handleToggleMetric={handleToggleMetric}
          handleSelectAll={handleSelectAll}
          handleClearAll={handleClearAll}
          labels={metricLabels}
        />
      </Box>

      {/* Spans every row below it so its containing block covers the whole
          scrollable panel, not just this header row - otherwise it would
          stop sticking as soon as the header row itself scrolls out of view.
          Hidden on a clustering run: FULL is the only split it ever has. */}
      {!usesFullMetrics && (
        <Box
          sx={{
            gridColumn: "2",
            gridRow: "1 / -1",
            justifySelf: "end",
            alignSelf: "start",
            position: "sticky",
            top: 0,
            zIndex: 2,
          }}
        >
          <Box
            sx={{
              width: availableSplits.length * 96,
              bgcolor: "background.paper",
              borderRadius: `${theme.layout.radius.control}px`,
            }}
          >
            <SegmentedControl
              ariaLabel={t("models:label.metricSplit")}
              value={split}
              onChange={setSplit}
              options={availableSplits.map((name) => ({
                value: name,
                label: t(`models:label.${name.toLowerCase()}`),
              }))}
            />
          </Box>
        </Box>
      )}

      <Box sx={{ gridColumn: "1 / -1", gridRow: "2", minWidth: 0 }}>
        {summaryMetrics.length > 0 && (
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 4,
              mb: 4,
              px: 4,
              py: 2.5,
              border: `1px solid ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
              bgcolor: "background.paper",
            }}
          >
            {summaryMetrics.map(({ name, value, reason }) => (
              <Box
                key={name}
                sx={{ display: "flex", flexDirection: "column", gap: 0.5 }}
              >
                <Typography variant="body2" sx={{ color: "text.secondary" }}>
                  {metricLabels[name] ?? name}
                </Typography>
                {value === null ? (
                  <Tooltip title={reason} arrow>
                    <Typography
                      variant="body2"
                      aria-label={reason}
                      sx={{
                        color: "text.secondary",
                        cursor: "help",
                      }}
                    >
                      {t("models:compare.noValue")}
                    </Typography>
                  </Tooltip>
                ) : (
                  <Typography
                    variant="subtitle1"
                    sx={{
                      fontFamily: "fontFamilyMono",
                      fontWeight: 600,
                    }}
                  >
                    {value.toFixed(4)}
                  </Typography>
                )}
              </Box>
            ))}
          </Box>
        )}

        {loadedRunId !== run.id || (panels.length > 0 && !plotReady) ? (
          <Box
            sx={{
              height: 320,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <CircularProgress />
          </Box>
        ) : panels.length === 0 ? (
          <Box
            sx={{
              height: 320,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 2,
              px: 6,
              textAlign: "center",
              border: `1px dashed ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
              ...logoPatternSx(theme),
            }}
          >
            <EmptyStateMark />
            <Typography variant="subtitle1" sx={{ color: "text.secondary" }}>
              {t("models:label.noMetricsAvailableForThisView")}
            </Typography>
          </Box>
        ) : (
          <Box
            sx={{
              display: "grid",
              gap: 3,
              gridTemplateColumns: "repeat(auto-fill, minmax(420px, 1fr))",
            }}
          >
            {panels.map((panel) => {
              let containerEl = null;
              const plotData = [
                {
                  type: "scatter",
                  mode: panel.x.length > 1 ? "lines" : "markers",
                  x: panel.x,
                  y: panel.y,
                  line: {
                    color: panel.color,
                    width: 2,
                    shape: "spline",
                    smoothing: 0.7,
                  },
                  marker: { color: panel.color },
                  hovertemplate: "%{x}: %{y:.4f}<extra></extra>",
                },
              ];
              const plotLayout = {
                autosize: true,
                height: 240,
                margin: { l: 50, r: 12, t: 8, b: 55 },
                showlegend: false,
                paper_bgcolor: theme.palette.background.paper,
                plot_bgcolor: theme.palette.background.paper,
                font: {
                  color: theme.palette.text.primary,
                  family: theme.typography.fontFamily,
                  size: 11,
                },
                xaxis: {
                  title: { text: levelLabel, standoff: 10 },
                  gridcolor: theme.palette.divider,
                  zerolinecolor: theme.palette.divider,
                  tickfont: {
                    color: theme.palette.text.primary,
                    size: 10,
                  },
                },
                yaxis: {
                  gridcolor: theme.palette.divider,
                  tickfont: {
                    color: theme.palette.text.primary,
                    size: 10,
                  },
                  automargin: true,
                },
              };
              return (
                <Box
                  key={panel.metric}
                  ref={(node) => {
                    containerEl = node;
                  }}
                  sx={{
                    border: `1px solid ${theme.palette.ui.border}`,
                    borderRadius: `${theme.layout.radius.surface}px`,
                    bgcolor: "background.paper",
                    p: 2.5,
                    "& .plot-actions": {
                      opacity: 0,
                      transition: "opacity 0.15s ease",
                    },
                    "&:hover .plot-actions, &:focus-within .plot-actions": {
                      opacity: 1,
                    },
                    "@media (hover: none)": {
                      "& .plot-actions": { opacity: 1 },
                    },
                  }}
                >
                  <Box
                    sx={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      mb: 1,
                      px: 1,
                    }}
                  >
                    <Typography variant="subtitle1" sx={{ fontWeight: 650 }}>
                      {metricLabels[panel.metric] ?? panel.metric}
                    </Typography>
                    <PlotActions
                      getContainer={() => containerEl}
                      data={plotData}
                      layout={plotLayout}
                      filename={panel.metric}
                    />
                  </Box>
                  <Plot
                    data={plotData}
                    layout={plotLayout}
                    useResizeHandler
                    style={{ width: "100%", height: "240px" }}
                    config={{ responsive: true, displayModeBar: false }}
                  />
                </Box>
              );
            })}
          </Box>
        )}

        {!usesFullMetrics && (
          <Box display="flex" justifyContent="flex-end" mt={3}>
            <Box sx={{ width: 240 }}>
              <SegmentedControl
                ariaLabel={t("models:session.metricLevel")}
                value={level}
                onChange={handleLevelChange}
                options={[
                  {
                    value: "TRIAL",
                    label: t("models:label.trial"),
                    disabled: !hasTrialData,
                  },
                  {
                    value: "STEP",
                    label: t("models:label.step"),
                    disabled: !hasStepData,
                  },
                  {
                    value: "EPOCH",
                    label: t("models:label.epoch"),
                    disabled: !hasEpochData,
                  },
                ]}
              />
            </Box>
          </Box>
        )}
      </Box>
    </Box>
  );
}

export default LiveMetricsChart;
