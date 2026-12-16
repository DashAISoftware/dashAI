import React, { useState, useEffect } from "react";
import { useStrategyMetadata } from "../../hooks/useStrategyKind";
import PropTypes from "prop-types";
import { Box, Typography, Tooltip, Stack } from "@mui/material";
import { VpnKeyOutlined as KeyIcon } from "@mui/icons-material";
import { useSnackbar } from "notistack";
import { useParams } from "react-router-dom";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import ModelListItem from "./model/ModelListItem";
import {
  startComponentDownload,
  subscribeAnyDownloadState,
  useComponentDownloadState,
} from "./model/ComponentDownloadControl";
import ModelDownloadStatusIcon from "./model/ModelDownloadStatusIcon";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import RightBarSearch from "../threeSectionLayout/panelContainers/RightBarSearch";
import SectionHeader from "../threeSectionLayout/SectionHeader";
import SegmentedControl from "../shared/SegmentedControl";
import LoadingText from "../shared/LoadingText";
import ScienceOutlinedIcon from "@mui/icons-material/ScienceOutlined";
import FunctionsIcon from "@mui/icons-material/Functions";
import CredentialsDialog from "../credentials/CredentialsDialog";
import {
  useCredentialStatuses,
  getComponentCredentialState,
} from "../credentials/credentialStatus";

/**
 * A single model row whose disabled state and download icon both derive from
 * the shared live download state, so they never disagree. While a download is
 * in progress the row stays disabled even if the backend already reports the
 * (partially written) files as present.
 */
function ModelRow({ model, onUse, onDownload, onNeedsCredentials, dataTour }) {
  const { t } = useTranslation(["credentials"]);
  const requiresDownload = Boolean(model.metadata?.requires_download);
  const { downloaded, downloading } = useComponentDownloadState(model);
  const { statuses, loaded } = useCredentialStatuses();
  const { locked, requiredPlatforms } = getComponentCredentialState(
    model,
    statuses,
    loaded,
  );
  // Usable only when credentials are satisfied AND (if needed) downloaded.
  const ready = !locked && (!requiresDownload || (downloaded && !downloading));

  const handleClick = () => {
    if (downloading) return;
    // Credentials gate first: block the download until they are authenticated.
    if (locked) {
      onNeedsCredentials(model);
      return;
    }
    if (ready) onUse(model);
    else onDownload(model);
  };

  // A locked row shows a key; when it also needs a download, the download
  // icon sits beside the key so both requirements are visible at a glance.
  const action =
    locked || requiresDownload ? (
      <Stack direction="row" spacing={0.5} alignItems="center">
        {locked && (
          <Tooltip
            title={t("credentials:requiredTooltip", {
              platform: requiredPlatforms,
            })}
          >
            <KeyIcon sx={{ fontSize: 16 }} color="warning" />
          </Tooltip>
        )}
        {requiresDownload && (
          <ModelDownloadStatusIcon model={model} disabled={locked} />
        )}
      </Stack>
    ) : null;

  return (
    <ModelListItem
      model={model}
      disabled={!ready}
      onClick={handleClick}
      onDisabledClick={handleClick}
      data-tour={dataTour}
      action={action}
    />
  );
}

ModelRow.propTypes = {
  model: PropTypes.object.isRequired,
  onUse: PropTypes.func.isRequired,
  onDownload: PropTypes.func.isRequired,
  onNeedsCredentials: PropTypes.func.isRequired,
  dataTour: PropTypes.string,
};
import { useTranslation } from "react-i18next";
import { useTourContext } from "../tour/TourProvider";
import { useModels } from "./ModelsContext";
import AddModelDialog from "./AddModelDialog";
import ColumnInsights from "../notebooks/dataset/ColumnInsights";
import RunInfoSidebar from "./RunInfoSidebar";
import ExplainersSidebar from "../explainers/ExplainersSidebar";
import ReportsSidebar from "../reports/ReportsSidebar";
import StatisticalTestsList from "./StatisticalTestsList";
import StatisticalTestsModal from "./StatisticalTestsModal";
import { REPORTS_TAB } from "./runResults/ResultsTabsHeader";
import ModelsTaskGuide from "./ModelsTaskGuide";
import ModelsDatasetRightBar from "./ModelsDatasetRightBar";
import LoadingMark from "../shared/logo/LoadingMark";

const EXPLAINERS_TAB = 1;

export default function ModelsRightBar({ onToggle }) {
  const params = useParams();
  const isInModelDetail = Boolean(params.runId);
  const [models, setModels] = useState([]);
  const [filteredModels, setFilteredModels] = useState([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [credentialsDialogOpen, setCredentialsDialogOpen] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["models", "common"]);
  const [activeTab, setActiveTab] = useState("models");

  const {
    selectedSession: session,
    onRunCreated,
    runs: existingRuns,
    selectModel,
    configOpen,
    selectedModel,
    closeConfig,
    datasetInfo,
    datasetInfoFailed,
    setDatasetTab,
    sessionRightContent,
    step,
    selectedSessionId,
    runDetailTab,
    triggerExplainerRefresh,
    triggerReportRefresh,
    datasets,
    selectedDatasetId,
    tasks,
    openStatisticalTest,
    closeStatisticalTest,
    triggerStatisticalTestRefresh,
    selectedStatisticalTest,
    statisticalTestsModalOpen,
    getModelsForTask,
  } = useModels();

  const fetchModels = React.useCallback(async () => {
    try {
      setLoading(true);
      const response = await getModelsForTask(session.task_name);
      setModels(response);
      setFilteredModels(response);
    } catch (error) {
      console.error("Error fetching models:", error);
      enqueueSnackbar(t("models:error.fetchingModels"), {
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [session?.task_name, getModelsForTask, enqueueSnackbar, t]);

  useEffect(() => {
    if (session) {
      fetchModels();
    } else {
      setModels([]);
      setFilteredModels([]);
      setSearchQuery("");
    }
  }, [session, fetchModels]);

  // When any download finishes (or is deleted) update just that model's flag in
  // place. A full refetch would flip `loading`, swap the list for a spinner and
  // reset the scroll position; an in-place update keeps the list mounted and
  // keeps `downloaded` accurate for the model passed on to the config dialog.
  useEffect(() => {
    if (!session) return undefined;
    return subscribeAnyDownloadState((name, state) => {
      if (state.downloaded === undefined) return;
      setModels((prev) =>
        prev.map((model) =>
          model.name === name
            ? { ...model, downloaded: state.downloaded }
            : model,
        ),
      );
    });
  }, [session]);

  // Filter models based on search
  useEffect(() => {
    if (searchQuery.trim() === "") {
      setFilteredModels(models);
    } else {
      const query = searchQuery.toLowerCase();
      setFilteredModels(
        models.filter(
          (model) =>
            (model.display_name || model.name).toLowerCase().includes(query) ||
            (model.metadata?.description || "").toLowerCase().includes(query),
        ),
      );
    }
  }, [searchQuery, models]);

  const tourContext = useTourContext();

  // The statistical tests compare runs fold by fold, so they are offered when
  // the strategy declares a score per fold or origin, as the session view
  // reads it.
  const comparesFolds = (
    useStrategyMetadata(session?.evaluation_strategy)?.result_views ?? []
  ).includes("fold_metrics");

  useEffect(() => {
    if (!comparesFolds) {
      setActiveTab("models");
      closeStatisticalTest();
    }
  }, [comparesFolds, closeStatisticalTest]);

  const handleUseModel = (model) => {
    if (!session) {
      enqueueSnackbar(t("models:error.selectSessionFirst"), {
        variant: "warning",
      });
      return;
    }
    selectModel(model);
    if (tourContext?.run && tourContext?.stepIndex === 2) {
      const waitForElement = () => {
        const element = document.querySelector('[data-tour="model-config"]');
        if (element) {
          tourContext.nextStep();
        } else {
          setTimeout(waitForElement, 100);
        }
      };
      setTimeout(waitForElement, 300);
    }
  };

  const handleDownloadModel = (model) => {
    if (!session) {
      enqueueSnackbar(t("models:error.selectSessionFirst"), {
        variant: "warning",
      });
      return;
    }
    // Completion is reflected by the shared download-state subscription above,
    // which updates the model's flag in place without a scroll-resetting
    // refetch.
    startComponentDownload({ component: model, enqueueSnackbar, t });
  };

  const activeRun = isInModelDetail
    ? existingRuns.find((r) => String(r.id) === params.runId)
    : null;

  if (isInModelDetail && activeRun) {
    // On the explainers tab of a finished run, offer the compatible
    // explainers to add, mirroring how the session view offers models.
    if (runDetailTab === EXPLAINERS_TAB && activeRun.status === 3) {
      return (
        <ExplainersSidebar
          run={activeRun}
          session={session}
          onCreated={triggerExplainerRefresh}
        />
      );
    }
    // Same idea on the reports tab: offer the reports compatible with
    // the session's task, one click away from being computed.
    if (runDetailTab === REPORTS_TAB && activeRun.status === 3) {
      return (
        <ReportsSidebar
          run={activeRun}
          session={session}
          onCreated={triggerReportRefresh}
        />
      );
    }
    const activeModel = models.find((m) => m.name === activeRun.model_name);
    const datasetName = datasets.find(
      (d) => d.id === session?.dataset_id,
    )?.name;
    return (
      <RunInfoSidebar
        run={activeRun}
        model={activeModel}
        datasetName={datasetName}
        session={session}
        datasets={datasets}
        tasks={tasks}
      />
    );
  }

  const onModelsRoot = !session && !selectedSessionId && !sessionRightContent;
  const routeOpensItem = Boolean(params.id || params.taskName);

  if (onModelsRoot && step === 0 && !routeOpensItem) {
    return <ModelsTaskGuide />;
  }

  if (onModelsRoot && step === 2) {
    const viewed = datasets.find((dataset) => dataset.id === selectedDatasetId);
    const barState = !viewed
      ? datasets.length > 0
        ? "missing"
        : "loading"
      : viewed.status === 5
        ? "cancelled"
        : viewed.status === 4 || datasetInfoFailed
          ? "failed"
          : viewed.status !== 3
            ? "processing"
            : "loading";
    return (
      <ModelsDatasetRightBar
        datasetInfo={datasetInfo}
        state={barState}
        onNavigateTab={setDatasetTab}
      />
    );
  }

  if (sessionRightContent) {
    return <SideBar>{sessionRightContent}</SideBar>;
  }

  return (
    <SideBar>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          height: "100%",
          width: "100%",
        }}
      >
        <RightBarHeader
          title={
            activeTab === "models"
              ? t("models:label.availableModels")
              : t("models:label.statisticalTests")
          }
          Icon={activeTab === "models" ? ScienceOutlinedIcon : FunctionsIcon}
        />
        {comparesFolds && (
          <Box sx={{ px: 3, pt: 3, flexShrink: 0 }}>
            <SegmentedControl
              ariaLabel={t("models:label.rightBarView")}
              value={activeTab}
              onChange={setActiveTab}
              options={[
                { value: "models", label: t("models:label.availableModels") },
                { value: "tests", label: t("models:label.statisticalTests") },
              ]}
            />
          </Box>
        )}

        {!session ? (
          datasetInfo ? (
            <Box sx={{ flex: 1, overflowY: "auto" }}>
              <ColumnInsights
                numericStats={datasetInfo?.numeric_stats}
                textStats={datasetInfo?.text_stats}
                onNavigateTab={setDatasetTab}
              />
            </Box>
          ) : (
            <Box
              sx={{
                flex: 1,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                p: 2,
              }}
            >
              <Typography
                variant="body2"
                sx={{ color: "text.secondary", textAlign: "center" }}
              >
                {t("models:label.selectSessionToViewModels")}
              </Typography>
            </Box>
          )
        ) : isInModelDetail ? (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              p: 2,
            }}
          >
            <Typography
              sx={{
                fontSize: 12.5,
                color: "text.secondary",
                textAlign: "center",
              }}
            >
              {t("models:label.exitModelDetailToAddModels")}
            </Typography>
          </Box>
        ) : activeTab === "models" ? (
          <>
            <RightBarSearch
              value={searchQuery}
              onChange={setSearchQuery}
              placeholder={t("models:label.searchModels")}
            />

            <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", py: 1.5 }}>
              {loading ? (
                <Box
                  sx={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    gap: 2,
                    px: 4,
                    py: 6,
                  }}
                >
                  <LoadingMark />
                  <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
                    <LoadingText>{t("common:loading")}</LoadingText>
                  </Typography>
                </Box>
              ) : filteredModels.length === 0 ? (
                <Box sx={{ px: 4, py: 6 }}>
                  <Typography
                    sx={{
                      fontSize: 12.5,
                      color: "text.secondary",
                      textAlign: "center",
                    }}
                  >
                    {searchQuery
                      ? t("models:label.noModelsMatchSearch")
                      : t("models:label.noCompatibleModelsFound")}
                  </Typography>
                </Box>
              ) : (
                <Box component="section">
                  <SectionHeader
                    label={t("models:label.compatibleModels")}
                    count={filteredModels.length}
                  />
                  <Box
                    component="ul"
                    sx={{
                      listStyle: "none",
                      m: 0,
                      px: 2,
                      pt: 0.5,
                      display: "flex",
                      flexDirection: "column",
                      gap: 0.5,
                    }}
                  >
                    {filteredModels.map((model, index) => (
                      <ModelRow
                        key={model.name}
                        model={model}
                        onUse={handleUseModel}
                        onDownload={handleDownloadModel}
                        onNeedsCredentials={() =>
                          setCredentialsDialogOpen(true)
                        }
                        dataTour={index === 0 ? "first-model" : undefined}
                      />
                    ))}
                  </Box>
                </Box>
              )}
            </Box>
          </>
        ) : (
          /* Statistical Tests Tab */
          <StatisticalTestsList onTestSelect={openStatisticalTest} />
        )}
      </Box>

      {/* Modals */}
      <AddModelDialog
        open={configOpen}
        onClose={closeConfig}
        preselectedModel={selectedModel?.name}
        preselectedModelObject={selectedModel}
        session={session}
        existingRuns={existingRuns}
        onRunCreated={onRunCreated}
      />
      <StatisticalTestsModal
        test={selectedStatisticalTest}
        runs={existingRuns}
        models={models}
        session={session}
        open={statisticalTestsModalOpen && comparesFolds}
        onClose={closeStatisticalTest}
        onSaved={triggerStatisticalTestRefresh}
      />
      <CredentialsDialog
        open={credentialsDialogOpen}
        onClose={() => setCredentialsDialogOpen(false)}
      />
    </SideBar>
  );
}

ModelsRightBar.propTypes = {
  onToggle: PropTypes.func.isRequired,
};
