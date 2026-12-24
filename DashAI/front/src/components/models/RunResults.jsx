import React, { useState, useEffect } from "react";
import PropTypes from "prop-types";
import { Box, Collapse, Divider } from "@mui/material";
import { useParams } from "react-router-dom";

import LiveMetricsChart from "./LiveMetricsChart";
import HyperparameterPlots from "./HyperparameterPlots";
import { checkHowManyOptimazers } from "../../utils/schema";
import { isRunActive } from "../../utils/runStatus";
import { useModels } from "./ModelsContext";
import useRunResultsData from "./runResults/useRunResultsData";
import ResultsTabsHeader, {
  FORECASTS_TAB,
  REPORTS_TAB,
} from "./runResults/ResultsTabsHeader";
import ForecastsChart from "./ForecastsChart";
import ExplainerResultsTab from "./runResults/ExplainerResultsTab";
import PredictionResultsTab from "./runResults/PredictionResultsTab";
import ReportResultsTab from "./runResults/ReportResultsTab";
import FoldMetricsChart from "./FoldMetricsChart";
import OuterFoldMetricsTable from "./OuterFoldMetricsTable";
import { getReports } from "../../api/report";
import { useStrategyKind } from "../../hooks/useStrategyKind";
import { STRATEGY_KINDS } from "../../utils/splitsPayload";
import { safeLocalStorage } from "../../utils/storage";

/**
 * Shows a run's results as two tab groups (metrics: live/hyperparameters,
 * operations: explainability/predictions). The data layer lives in
 * useRunResultsData; each tab body is its own component. This component wires
 * them together and owns only the view level state: which tab is active,
 * whether the (inline) panel is expanded, the scroll container the explainer
 * list virtualizes against, and the dataset-prediction dialog visibility.
 */
export default function RunResults({
  run,
  session,
  onRefresh,
  explainerRefreshTrigger,
  resultsVisible: controlledVisible = undefined,
  setResultsVisible: setControlledVisible = undefined,
  autoExpand = false,
  fillHeight = false,
}) {
  const isControlled = controlledVisible !== undefined;

  const {
    globalExplainers,
    localExplainers,
    predictions,
    activeExplainers,
    explainerFilter,
    setExplainerFilter,
    newExplainerKey,
    setNewExplainerKey,
    highlightedExplainerKey,
    setHighlightedExplainerKey,
    explainerDisplayNames,
    cardHeightsRef,
    getCacheEntry,
    updateCacheEntry,
    predictionDisplayNumbers,
    outputColumn,
    modelSessionDetail,
    trainingDatasetSample,
    fetchOperations,
    handlePredictionCreated,
    handleExplainerDeleted,
    handlePredictionDeleted,
  } = useRunResultsData({ run, session, onRefresh, explainerRefreshTrigger });

  // Whether the run can predict is the backend's to decide, per run
  // (run.prediction): a clustering model that only labels its fit cannot, and
  // neither can a run trained before its session stored its scaling. The tab
  // stays visible, disabled with the reason. A run object without the field
  // is treated as able: the backend refuses the request if it is not.
  const predictionUnavailableReason =
    run.prediction?.available === false ? run.prediction.detail : null;
  const canPredict = predictionUnavailableReason === null;
  // Reports score held-out rows, which a session whose strategy carves
  // nothing (clustering) does not have.
  const supportsReports =
    useStrategyKind(session?.evaluation_strategy) !== STRATEGY_KINDS.FULL;

  const [internalVisible, setInternalVisible] = useState(() => {
    if (run.status === 0) return false;
    const saved = safeLocalStorage.getItem(`run-${run.id}-results-visible`);
    return saved ? JSON.parse(saved) : false;
  });
  const resultsVisible = isControlled ? controlledVisible : internalVisible;
  const setResultsVisible = isControlled
    ? setControlledVisible
    : setInternalVisible;

  // Always land on Live Metrics (tab 0) when a run's results are shown -
  // no per-run "last tab" persistence, so opening a model card is predictable.
  const [activeTab, setActiveTab] = useState(0);

  // Detail view scroll container, kept in state so the explainer list receives
  // it as its virtualization scroll parent.
  const [explainerScrollParent, setExplainerScrollParent] = useState(null);
  const [showDatasetPanel, setShowDatasetPanel] = useState(false);

  const modelsContext = useModels();

  // Only the count is held here, for the tab chip; the tab body owns the rows.
  const [reportCount, setReportCount] = useState(0);
  const reportRefreshTrigger = modelsContext?.reportRefreshTrigger;
  useEffect(() => {
    let cancelled = false;
    getReports(run.id)
      .then((rows) => {
        if (!cancelled) setReportCount(rows.length);
      })
      .catch((error) => console.error("Error counting reports:", error));
    return () => {
      cancelled = true;
    };
  }, [run.id, reportRefreshTrigger]);

  const optimizables = checkHowManyOptimazers({ params: run.parameters });
  const isFinished = run.status === 3;
  const isRunning = isRunActive(run.status);

  useEffect(() => {
    const handleOpenDialog = (event) => {
      if (event.detail.runId === run.id && canPredict) {
        setResultsVisible(true);
        setActiveTab(2);
        setShowDatasetPanel(true);
      }
    };
    window.addEventListener("openPredictionDialog", handleOpenDialog);
    return () =>
      window.removeEventListener("openPredictionDialog", handleOpenDialog);
  }, [run.id, canPredict]);

  useEffect(() => {
    if (isRunning && autoExpand) {
      setResultsVisible(true);
      setActiveTab(0); // Live Metrics tab
    }
  }, [isRunning, autoExpand]);

  useEffect(() => {
    if (isControlled) return;
    safeLocalStorage.setItem(
      `run-${run.id}-results-visible`,
      JSON.stringify(resultsVisible),
    );
  }, [resultsVisible, run.id, isControlled]);

  // Expose the active tab while this run is shown full screen, so the right
  // sidebar can swap its content (e.g. list explainers on the explainers tab).
  const params = useParams();
  const setRunDetailTab = modelsContext?.setRunDetailTab;
  const isDetailView = String(params.runId ?? "") === String(run.id);
  useEffect(() => {
    if (
      (activeTab === 2 && !canPredict) ||
      (activeTab === REPORTS_TAB && !supportsReports)
    )
      setActiveTab(0);
  }, [activeTab, canPredict, supportsReports]);

  useEffect(() => {
    if (!isDetailView || !setRunDetailTab) return;
    setRunDetailTab(activeTab);
    return () => setRunDetailTab(null);
  }, [isDetailView, activeTab, setRunDetailTab]);

  const tabsHeader = (
    <ResultsTabsHeader
      activeTab={activeTab}
      onTabChange={setActiveTab}
      isFinished={isFinished}
      optimizables={optimizables}
      explainerCount={globalExplainers.length + localExplainers.length}
      predictionCount={predictions.length}
      predictionUnavailableReason={predictionUnavailableReason}
      supportsReports={supportsReports}
      reportCount={reportCount}
      run={run}
    />
  );

  const tabContent = (
    <>
      {activeTab === 0 && (
        <Box sx={{ pb: 4 }}>
          <LiveMetricsChart run={run} modelSessionDetail={modelSessionDetail} />
        </Box>
      )}

      {activeTab === 1 && isFinished && (
        <ExplainerResultsTab
          activeExplainers={activeExplainers}
          explainerFilter={explainerFilter}
          setExplainerFilter={setExplainerFilter}
          fillHeight={fillHeight}
          scrollParent={explainerScrollParent}
          explainerDisplayNames={explainerDisplayNames}
          cardHeightsRef={cardHeightsRef}
          getCacheEntry={getCacheEntry}
          updateCacheEntry={updateCacheEntry}
          newExplainerKey={newExplainerKey}
          setNewExplainerKey={setNewExplainerKey}
          highlightedExplainerKey={highlightedExplainerKey}
          setHighlightedExplainerKey={setHighlightedExplainerKey}
          onDelete={handleExplainerDeleted}
        />
      )}

      {activeTab === 2 && isFinished && canPredict && (
        <PredictionResultsTab
          run={run}
          session={session}
          predictions={predictions}
          predictionDisplayNumbers={predictionDisplayNumbers}
          outputColumn={outputColumn}
          trainingDatasetSample={trainingDatasetSample}
          showDatasetPanel={showDatasetPanel}
          setShowDatasetPanel={setShowDatasetPanel}
          onSaved={handlePredictionCreated}
          onDelete={handlePredictionDeleted}
          onUpdate={fetchOperations}
        />
      )}

      {activeTab === 3 && isFinished && optimizables > 0 && (
        <Box sx={{ pb: 4 }}>
          <HyperparameterPlots run={run} />
        </Box>
      )}

      {activeTab === 4 && isFinished && (
        <Box sx={{ pb: 4 }}>
          <FoldMetricsChart run={run} />
        </Box>
      )}

      {activeTab === 5 && isFinished && (
        <Box sx={{ pb: 4 }}>
          <OuterFoldMetricsTable run={run} />
        </Box>
      )}

      {activeTab === FORECASTS_TAB && isFinished && (
        <Box sx={{ pb: 4 }}>
          <ForecastsChart run={run} />
        </Box>
      )}

      {activeTab === REPORTS_TAB && isFinished && supportsReports && (
        <ReportResultsTab
          run={run}
          session={session}
          refreshTrigger={reportRefreshTrigger}
        />
      )}
    </>
  );

  // Detail view: fixed header and tabs, only the content scrolls. Card list
  // view keeps the collapsible, content sized layout.
  if (fillHeight) {
    return (
      <Box
        id={`run-results-${run.id}`}
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <Box sx={{ flexShrink: 0 }}>
          {tabsHeader}
          <Divider sx={{ my: 4 }} />
        </Box>
        <Box
          ref={setExplainerScrollParent}
          sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}
        >
          {tabContent}
        </Box>
      </Box>
    );
  }

  return (
    <Box id={`run-results-${run.id}`}>
      <Collapse in={resultsVisible} timeout="auto" unmountOnExit>
        {tabsHeader}
        <Divider sx={{ my: 4 }} />
        {tabContent}
      </Collapse>
    </Box>
  );
}

RunResults.propTypes = {
  run: PropTypes.shape({
    id: PropTypes.number.isRequired,
    name: PropTypes.string,
    model_name: PropTypes.string,
    status: PropTypes.number,
    experiment_id: PropTypes.number,
    parameters: PropTypes.object,
    model_session_id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]),
    test_metrics: PropTypes.object,
  }).isRequired,
  session: PropTypes.shape({
    id: PropTypes.number,
    name: PropTypes.string,
    task_name: PropTypes.string,
    splits: PropTypes.oneOfType([PropTypes.string, PropTypes.object]),
  }),
  onRefresh: PropTypes.func,
  explainerRefreshTrigger: PropTypes.number,
  resultsVisible: PropTypes.bool,
  setResultsVisible: PropTypes.func,
  autoExpand: PropTypes.bool,
  fillHeight: PropTypes.bool,
};
