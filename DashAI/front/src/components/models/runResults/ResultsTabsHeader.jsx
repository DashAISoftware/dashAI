import React from "react";
import {
  useStrategyKind,
  useStrategyMetadata,
} from "../../../hooks/useStrategyKind";
import { STRATEGY_KINDS } from "../../../utils/splitsPayload";
import PropTypes from "prop-types";
import { Box, Typography, Tab, Tooltip } from "@mui/material";
import { useTranslation } from "react-i18next";
import PillTabs from "../../shared/PillTabs";
import SubtitleMark from "../../shared/logo/SubtitleMark";
import { SEGMENT_COUNT_SX } from "../../../styles/segmentedTrack";
import { useModels } from "../ModelsContext";
import useComponentDisplayName from "../../../hooks/useComponentDisplayName";

/**
 * Tab identity for the reports tab, shared by the tab bar, the results
 * body and the right sidebar so the three cannot drift apart.
 *
 * Values 0 to 3 are the live metrics, explainability, predictions and
 * hyperparameter tabs, and 4 and 5 the cross validation fold and nested
 * results tabs, so this one takes the next free value.
 */
export const REPORTS_TAB = 6;
/** The forecasts of every origin, for a strategy that declares them. */
export const FORECASTS_TAB = 7;

function TabGroup({ label, children }) {
  return (
    <Box sx={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 1.5 }}>
        <SubtitleMark />
        <Typography variant="sectionLabel" color="text.secondary">
          {label}
        </Typography>
      </Box>
      {children}
    </Box>
  );
}

TabGroup.propTypes = {
  label: PropTypes.string.isRequired,
  children: PropTypes.node,
};

function TabLabel({ label, count = null, tooltip = "" }) {
  const body = (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 1.25,
        px: 0.5,
        pointerEvents: "auto",
        whiteSpace: "nowrap",
      }}
    >
      <span>{label}</span>
      {count !== null && (
        <Box component="span" sx={SEGMENT_COUNT_SX}>
          {count}
        </Box>
      )}
    </Box>
  );
  return tooltip ? <Tooltip title={tooltip}>{body}</Tooltip> : body;
}

TabLabel.propTypes = {
  label: PropTypes.string.isRequired,
  count: PropTypes.number,
  tooltip: PropTypes.string,
};

/**
 * The two grouped pill tab bars (Metrics: Live/Hyperparameters, Operations:
 * Explainability/Predictions/Reports) shown above a run's results, with a
 * vertical rule between the groups. Purely presentational.
 */
export default function ResultsTabsHeader({
  activeTab,
  onTabChange,
  isFinished,
  optimizables,
  explainerCount,
  predictionCount,
  predictionUnavailableReason = null,
  supportsReports = true,
  reportCount = 0,
  run,
}) {
  const { t } = useTranslation(["models"]);
  const modelLabel = useComponentDisplayName(run?.model_name);

  // Explains *why* a tab is disabled, so it reads as a real (if currently
  // unavailable) tab rather than being confused with the static group labels.
  const notFinishedTooltip = !isFinished
    ? t("models:message.tabAvailableAfterFinish")
    : "";
  const hyperparametersTooltip = !isFinished
    ? notFinishedTooltip
    : optimizables === 0
      ? t("models:message.noOptimizableParamsForHpo")
      : "";
  const nestedCvResultsTooltip = !isFinished
    ? notFinishedTooltip
    : !run?.nested
      ? t("models:message.nestedCvResultsOnlyForNestedCv")
      : "";

  // Get session from context to check if the evaluation strategy is Cross Validation
  const { selectedSession } = useModels();
  const isCrossValidation =
    useStrategyKind(selectedSession?.evaluation_strategy) === STRATEGY_KINDS.CV;
  const isNestedCrossValidation = !!run?.nested;
  // The views a finished run offers beyond its metrics are the strategy's to
  // declare: a score per fold or origin, the forecasts of every origin.
  const resultViews =
    useStrategyMetadata(selectedSession?.evaluation_strategy)?.result_views ??
    [];
  const showsFolds = resultViews.includes("fold_metrics");
  const showsForecasts = resultViews.includes("forecasts");

  // Cross-validation runs can only be explained when the session reserved rows
  // for it: the final model is refit on everything else, so without a test set
  // there is no data the model has not already seen.
  let sessionSplits = null;
  try {
    sessionSplits = selectedSession?.splits
      ? JSON.parse(selectedSession.splits)
      : null;
  } catch {
    sessionSplits = null;
  }
  // Sessions written while the reserved proportion was still called "holdout"
  // carry that key instead, the same fallback the backend normalizer applies.
  const hasDataToExplain =
    !isCrossValidation ||
    Number(sessionSplits?.test_size ?? sessionSplits?.holdout) > 0;
  // Why a run cannot predict, in the app language from the backend's reason
  // code; the backend's own text if the code is one the front does not know.
  const predictionsTooltip = !isFinished
    ? notFinishedTooltip
    : predictionUnavailableReason === null
      ? ""
      : t(`models:message.predictionUnavailable.${run?.prediction?.reason}`, {
          model: modelLabel,
          defaultValue: predictionUnavailableReason,
        });
  const explainabilityTooltip = !isFinished
    ? notFinishedTooltip
    : !hasDataToExplain
      ? t("models:message.explainabilityNeedsHoldout")
      : "";

  const metricsValue = [0, 3, 4, 5, FORECASTS_TAB].includes(activeTab)
    ? activeTab
    : false;
  const operationsValue = [1, 2, REPORTS_TAB].includes(activeTab)
    ? activeTab
    : false;

  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "flex-end",
        flexWrap: "wrap",
        columnGap: 5,
        rowGap: 3,
      }}
    >
      <TabGroup label={t("models:label.metrics")}>
        <PillTabs
          variant="scrollable"
          scrollButtons="auto"
          value={metricsValue}
          onChange={(e, newValue) => onTabChange(newValue)}
          aria-label={t("models:label.metrics")}
        >
          <Tab
            value={0}
            label={<TabLabel label={t("models:label.liveMetrics")} />}
          />
          <Tab
            value={3}
            label={
              <TabLabel
                label={t("models:label.hyperparameters")}
                tooltip={hyperparametersTooltip}
              />
            }
            disabled={!isFinished || optimizables === 0}
          />
          {showsFolds && (
            <Tab
              value={4}
              label={<TabLabel label={t("models:label.foldGraphs")} />}
              disabled={!isFinished}
            />
          )}
          {isCrossValidation && (
            <Tab
              value={5}
              label={
                <TabLabel
                  label={t("models:label.nestedCvResults")}
                  tooltip={nestedCvResultsTooltip}
                />
              }
              disabled={!isFinished || !isNestedCrossValidation}
            />
          )}
          {showsForecasts && (
            <Tab
              value={FORECASTS_TAB}
              label={
                <TabLabel
                  label={t("models:label.forecasts")}
                  tooltip={notFinishedTooltip}
                />
              }
              disabled={!isFinished}
            />
          )}
        </PillTabs>
      </TabGroup>

      <TabGroup label={t("models:label.operations")}>
        <PillTabs
          variant="scrollable"
          scrollButtons="auto"
          value={operationsValue}
          onChange={(e, newValue) => onTabChange(newValue)}
          aria-label={t("models:label.resultTabsOperations")}
        >
          <Tab
            value={1}
            label={
              <TabLabel
                label={t("models:label.explainability")}
                count={isFinished ? explainerCount : null}
                tooltip={explainabilityTooltip}
              />
            }
            disabled={!isFinished || !hasDataToExplain}
          />
          <Tab
            value={2}
            label={
              <TabLabel
                label={t("models:label.predictions")}
                count={isFinished ? predictionCount : null}
                tooltip={predictionsTooltip}
              />
            }
            disabled={!isFinished || predictionUnavailableReason !== null}
          />
          {supportsReports && (
            <Tab
              value={REPORTS_TAB}
              label={
                <TabLabel
                  label={t("models:label.reports")}
                  count={isFinished ? reportCount : null}
                  tooltip={notFinishedTooltip}
                />
              }
              disabled={!isFinished}
            />
          )}
        </PillTabs>
      </TabGroup>
    </Box>
  );
}

ResultsTabsHeader.propTypes = {
  activeTab: PropTypes.number.isRequired,
  onTabChange: PropTypes.func.isRequired,
  isFinished: PropTypes.bool,
  optimizables: PropTypes.number,
  explainerCount: PropTypes.number,
  predictionCount: PropTypes.number,
  predictionUnavailableReason: PropTypes.string,
  supportsReports: PropTypes.bool,
  reportCount: PropTypes.number,
};
