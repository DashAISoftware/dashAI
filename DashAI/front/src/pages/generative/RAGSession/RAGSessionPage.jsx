import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Box, CircularProgress, Divider, Typography } from "@mui/material";
import ModuleContainer from "../../../components/layout/ModuleContainer";
import LeftPanel from "../../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../../components/threeSectionLayout/panels/RightPanel";
import SessionBar from "../../../components/generative/SessionBar";
import GenerativeHubHeader from "../../../components/generative/GenerativeHubHeader";
import SearchBar from "../../../components/threeSectionLayout/SearchBar";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import GenerativeChat from "../../../components/generative/GenerativeChat";
import DocumentsBar from "../../../components/generative/RAG/DocumentsBar";
import RAGConfigPanel from "../../../components/generative/RAG/RAGConfigPanel";
import { getGenerativeSession } from "../../../api/generativeTask";
import { getSessionIndexStatus, startSessionIndexing } from "../../../api/rag";
import { RAG_WORKFLOW_NAME } from "../../../constants/generativeWorkflows";
import { useGenerative } from "../../../components/generative/GenerativeContext";
import { useTaskDisplayName } from "../../../hooks/generative/useTaskDisplayName";
import { useThreePanelLayout } from "../../../hooks/useThreePanelsLayout";
import { ThreePanelLayoutContext } from "../../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import { FormSchemaProvider } from "../../../contexts/schema";
import { TourProvider } from "../../../components/tour/TourProvider";
import { TOUR_KEYS } from "../../../constants/tours";

const SEARCH_THRESHOLD = 10;

/**
 * A RAG session: documents on the left, the chat in the centre, configuration
 * on the right.
 *
 * The chat is the default — and only — content of the centre column, so opening
 * a session lands straight in the conversation, and adjusting the retrieval or
 * the model never takes it off screen.
 *
 * @returns {JSX.Element} The three-panel RAG session page.
 */
export default function RAGSessionPage() {
  const navigate = useNavigate();
  const { id: urlSessionId } = useParams();
  const threePanelLayout = useThreePanelLayout({ storageKey: "rag" });
  const { t } = useTranslation(["generative"]);

  const {
    sessions,
    selectedSessionId,
    setSelectedSessionId,
    setSelectedTaskName,
    setSelectedWorkflowName,
    setSelectedDisplayName,
    deleteSessionById,
    fetchSessions,
    setParamsVersion,
  } = useGenerative();

  const ragTitle = useTaskDisplayName(RAG_WORKFLOW_NAME);

  const [notFound, setNotFound] = useState(false);
  const [indexStatus, setIndexStatus] = useState(null);
  const [generatorName, setGeneratorName] = useState(null);
  const [searchQuery, setSearchQuery] = useState("");

  const totalItems = sessions.length + (indexStatus?.documents?.length ?? 0);
  const showSearch = totalItems > SEARCH_THRESHOLD;

  useEffect(() => {
    if (!showSearch) setSearchQuery("");
  }, [showSearch]);

  const sessionId = Number(urlSessionId);
  const isValidId = Number.isFinite(sessionId) && sessionId > 0;

  // Point the shared generative context at this session so the chat, which is
  // the same component every generative task uses, knows what it is talking to.
  useEffect(() => {
    if (!isValidId) {
      setNotFound(true);
      return;
    }
    let cancelled = false;
    setNotFound(false);
    getGenerativeSession(sessionId)
      .then((session) => {
        if (cancelled || !session) return;
        setSelectedSessionId?.(sessionId);
        setSelectedTaskName?.(session.task_name);
        setSelectedWorkflowName?.(session.workflow_name);
        setSelectedDisplayName?.(session.display_name ?? null);
      })
      .catch(() => {
        if (!cancelled) setNotFound(true);
      });
    return () => {
      cancelled = true;
    };
  }, [
    sessionId,
    isValidId,
    setSelectedSessionId,
    setSelectedTaskName,
    setSelectedWorkflowName,
    setSelectedDisplayName,
  ]);

  const refreshIndexStatus = useCallback(() => {
    if (!isValidId) return;
    getSessionIndexStatus(sessionId)
      .then(setIndexStatus)
      .catch((error) =>
        console.error("Failed to load RAG index status:", error),
      );
  }, [sessionId, isValidId]);

  useEffect(() => {
    refreshIndexStatus();
  }, [refreshIndexStatus]);

  // Indexing runs up front rather than on the first message, so every change
  // that could invalidate it ends here. The backend decides whether there is
  // actually anything to do, and answers with the resulting status.
  const startIndexing = useCallback(() => {
    if (!isValidId) return;
    startSessionIndexing(sessionId)
      .then(setIndexStatus)
      .catch((error) => {
        console.error("Failed to start RAG indexing:", error);
        // Fall back to reading the status: the user still needs to see where
        // the session stands, even if starting the run failed.
        refreshIndexStatus();
      });
  }, [sessionId, isValidId, refreshIndexStatus]);

  const reindexRequested = useRef(false);

  useEffect(() => {
    reindexRequested.current = false;
    setGeneratorName(null);
  }, [sessionId]);

  useEffect(() => {
    if (!indexStatus?.needs_reindex || reindexRequested.current) return;
    if (["indexing", "no_documents"].includes(indexStatus.status)) return;
    reindexRequested.current = true;
    startIndexing();
  }, [indexStatus, startIndexing]);

  // Poll only while a job is actually running, so this stops on its own. The
  // status is recomputed against the queue on every call, which is what lets
  // it recover from a job that was cancelled or killed.
  useEffect(() => {
    if (indexStatus?.status !== "indexing") return undefined;
    const interval = setInterval(refreshIndexStatus, 1500);
    return () => clearInterval(interval);
  }, [indexStatus?.status, refreshIndexStatus]);

  const handleSessionClick = useCallback(
    (clickedId) => navigate(`/app/generative/rag/sessions/${clickedId}`),
    [navigate],
  );

  const handleSessionDelete = useCallback(
    async (deletedId) => {
      await deleteSessionById?.(deletedId);
      if (deletedId === sessionId) navigate("/app/generative/rag");
    },
    [deleteSessionById, navigate, sessionId],
  );

  const handleConfigurationSaved = useCallback(() => {
    setParamsVersion?.((version) => version + 1);
    fetchSessions?.();
    startIndexing();
  }, [setParamsVersion, fetchSessions, startIndexing]);

  const handleSessionRenamed = useCallback(() => {
    fetchSessions?.();
  }, [fetchSessions]);

  if (notFound) {
    return (
      <Box
        display="flex"
        alignItems="center"
        justifyContent="center"
        height="100%"
        minHeight="60vh"
      >
        <Typography variant="h6" color="text.secondary">
          {t("generative:rag.session.notFound")}
        </Typography>
      </Box>
    );
  }

  if (selectedSessionId !== sessionId) {
    return (
      <Box
        display="flex"
        alignItems="center"
        justifyContent="center"
        height="100%"
        minHeight="60vh"
      >
        <CircularProgress aria-label={t("generative:rag.common.loading")} />
      </Box>
    );
  }

  return (
    <TourProvider tourKey={TOUR_KEYS.RAG_SESSION}>
      <FormSchemaProvider>
        <ThreePanelLayoutContext.Provider value={threePanelLayout}>
          <ModuleContainer>
            <LeftPanel data-tour="sessions-left-panel">
              <SideBar>
                {/* Above the split, so the way out of a session sits where it
                  does on every other screen in the module. */}
                <GenerativeHubHeader
                  showHubButton
                  onHubClick={() => navigate("/app/generative")}
                />
                {showSearch && (
                  <Box px={4} pb={4} flex={"0 0 auto"}>
                    <SearchBar
                      placeholder={t(
                        "generative:documentsBar.searchDocumentsAndSessions",
                      )}
                      value={searchQuery}
                      onChange={(event) => setSearchQuery(event.target.value)}
                    />
                  </Box>
                )}
                <Divider
                  sx={{ width: "90%", bgcolor: "divider", mx: "auto" }}
                />
                {/* Both halves may shrink, and each scrolls its own content:
                  a fixed basis with an outer scroll pushed the header out of
                  view as the lists grew. */}
                <Box
                  data-tour="rag-documents"
                  sx={{ flex: "1 1 55%", minHeight: 0, display: "flex" }}
                >
                  <DocumentsBar
                    sessionId={sessionId}
                    indexStatus={indexStatus}
                    onDocumentChange={startIndexing}
                    searchQuery={searchQuery}
                  />
                </Box>
                <Box sx={{ flex: "1 1 45%", minHeight: 0, display: "flex" }}>
                  <SessionBar
                    sessions={sessions}
                    selectedSessionId={sessionId}
                    handleSessionClick={handleSessionClick}
                    handleSessionDelete={handleSessionDelete}
                    onToggle={threePanelLayout.handleToggleLeft}
                    showSearch={false}
                    searchQuery={searchQuery}
                    showHeader={false}
                    title={ragTitle}
                  />
                </Box>
              </SideBar>
            </LeftPanel>

            <CenterPanel>
              <GenerativeChat
                key={sessionId}
                indexStatus={indexStatus}
                generatorName={generatorName}
                onProcessSettled={refreshIndexStatus}
              />
            </CenterPanel>

            <RightPanel
              toggleButtonTop="50%"
              data-tour="parameters-right-panel"
            >
              <RAGConfigPanel
                sessionId={sessionId}
                indexStatus={indexStatus}
                onSaved={handleConfigurationSaved}
                onRetryIndexing={startIndexing}
                onSessionRenamed={handleSessionRenamed}
                onGeneratorChange={setGeneratorName}
                sessionName={sessions.find((s) => s.id === sessionId)?.name}
              />
            </RightPanel>
          </ModuleContainer>
        </ThreePanelLayoutContext.Provider>
      </FormSchemaProvider>
    </TourProvider>
  );
}
