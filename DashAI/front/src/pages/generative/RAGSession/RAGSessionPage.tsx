import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type Context,
  type ReactNode,
} from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Box, CircularProgress, Divider, Typography } from "@mui/material";
import ModuleContainer from "../../../components/layout/ModuleContainer";
import LeftPanel from "../../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../../components/threeSectionLayout/panels/RightPanel";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import LeftBarSearch, {
  isShown,
  type ActiveFilters,
  type FilterGroup,
} from "../../../components/threeSectionLayout/LeftBarSearch";
import SessionBar from "../../../components/generative/SessionBar";
import RAGBackCrumb from "../../../components/generative/RAG/RAGBackCrumb";
import GenerativeChat from "../../../components/generative/GenerativeChat";
import DocumentsSection from "../../../components/generative/RAG/DocumentsSection";
import RAGConfigPanel from "../../../components/generative/RAG/RAGConfigPanel";
import LoadingText from "../../../components/shared/LoadingText";
import { getGenerativeSession } from "../../../api/generativeTask";
import { getSessionIndexStatus, startSessionIndexing } from "../../../api/rag";
import { RAG_WORKFLOW_NAME } from "../../../constants/generativeWorkflows";
import { useGenerative } from "../../../components/generative/GenerativeContext";
import { useGenerativeSlice } from "../../../components/generative/generativeTypes";
import { useTaskDisplayName } from "../../../hooks/generative/useTaskDisplayName";
import { useThreePanelLayout } from "../../../hooks/useThreePanelsLayout";
import { ThreePanelLayoutContext } from "../../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import { FormSchemaProvider } from "../../../contexts/schema";
import { TourProvider } from "../../../components/tour/TourProvider";
import { TOUR_KEYS } from "../../../constants/tours";
import type { IRAGIndexStatus } from "../../../types/ragConfiguration";

const SHOW_DOCUMENTS = "documents";
const SHOW_SESSIONS = "sessions";

const LayoutContext = ThreePanelLayoutContext as unknown as Context<
  ReturnType<typeof useThreePanelLayout>
>;

interface SessionSelection {
  setSelectedSessionId?: (id: number | null) => void;
  setSelectedTaskName?: (name: string | null) => void;
  setSelectedWorkflowName?: (name: string | null) => void;
  setSelectedDisplayName?: (name: string | null) => void;
}

function CenteredState({ children }: { children: ReactNode }) {
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 2,
        height: "100%",
        minHeight: "60vh",
        width: "100%",
        color: "text.secondary",
      }}
    >
      {children}
    </Box>
  );
}

export default function RAGSessionPage() {
  const navigate = useNavigate();
  const { id: urlSessionId } = useParams();
  const threePanelLayout = useThreePanelLayout({ storageKey: "generative" });
  const { t } = useTranslation(["generative", "common"]);

  const {
    sessions,
    selectedSessionId,
    deleteSessionById,
    fetchSessions,
    setParamsVersion,
    modelLabel,
  } = useGenerativeSlice();
  const {
    setSelectedSessionId,
    setSelectedTaskName,
    setSelectedWorkflowName,
    setSelectedDisplayName,
  } = (useGenerative() ?? {}) as SessionSelection;

  const ragTitle = useTaskDisplayName(RAG_WORKFLOW_NAME) as string;

  const [notFound, setNotFound] = useState(false);
  const [indexStatus, setIndexStatus] = useState<IRAGIndexStatus | null>(null);
  const [generatorName, setGeneratorName] = useState<string | null>(null);
  const [leftQuery, setLeftQuery] = useState("");
  const [active, setActive] = useState<ActiveFilters>({});
  const [documentCount, setDocumentCount] = useState(0);

  const sessionId = Number(urlSessionId);
  const isValidId = Number.isFinite(sessionId) && sessionId > 0;

  useEffect(() => {
    if (!isValidId) {
      setNotFound(true);
      return undefined;
    }
    let cancelled = false;
    setNotFound(false);
    getGenerativeSession(sessionId)
      .then((session) => {
        if (cancelled || !session) return;
        setSelectedSessionId?.(sessionId);
        setSelectedTaskName?.(session.task_name);
        setSelectedWorkflowName?.(session.workflow_name ?? null);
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

  const startIndexing = useCallback(() => {
    if (!isValidId) return;
    startSessionIndexing(sessionId)
      .then(setIndexStatus)
      .catch((error) => {
        console.error("Failed to start RAG indexing:", error);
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

  useEffect(() => {
    if (indexStatus?.status !== "indexing") return undefined;
    const interval = setInterval(refreshIndexStatus, 1500);
    return () => clearInterval(interval);
  }, [indexStatus?.status, refreshIndexStatus]);

  const handleSessionClick = useCallback(
    (clickedId: number) =>
      navigate(`/app/generative/rag/sessions/${clickedId}`),
    [navigate],
  );

  const handleSessionDelete = useCallback(
    async (deletedId: number) => {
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

  const modelFilter = active.model ?? [];
  const visibleSessions = useMemo(
    () =>
      modelFilter.length === 0
        ? sessions
        : sessions.filter(
            (session) =>
              session.model_name != null &&
              modelFilter.includes(session.model_name),
          ),
    [sessions, modelFilter],
  );

  const filterGroups: FilterGroup[] = useMemo(() => {
    const modelCounts = new Map<string, number>();
    sessions.forEach((session) => {
      if (session.model_name)
        modelCounts.set(
          session.model_name,
          (modelCounts.get(session.model_name) ?? 0) + 1,
        );
    });
    return [
      {
        key: "show",
        label: t("common:filterShow"),
        options: [
          {
            value: SHOW_DOCUMENTS,
            label: t("generative:documentsBar.title"),
            count: documentCount,
          },
          {
            value: SHOW_SESSIONS,
            label: t("common:sessions"),
            count: sessions.length,
          },
        ],
      },
      {
        key: "model",
        label: t("generative:filter.model"),
        options: [...modelCounts.entries()]
          .map(([value, count]) => ({
            value,
            label: modelLabel(value),
            count,
          }))
          .sort((a, b) => a.label.localeCompare(b.label)),
      },
    ];
  }, [sessions, documentCount, modelLabel, t]);

  const showDocuments = isShown(active, "show", SHOW_DOCUMENTS);
  const showSessions = isShown(active, "show", SHOW_SESSIONS);

  if (notFound) {
    return (
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          width: "100%",
          px: 6,
          pt: 5,
        }}
      >
        <RAGBackCrumb page="notFound" />
        <CenteredState>
          <Typography variant="body1">
            {t("generative:rag.session.notFound")}
          </Typography>
        </CenteredState>
      </Box>
    );
  }

  if (selectedSessionId !== sessionId) {
    return (
      <CenteredState>
        <CircularProgress size={20} />
        <Typography variant="subtitle2" role="status">
          <LoadingText>{t("generative:rag.common.loading")}</LoadingText>
        </Typography>
      </CenteredState>
    );
  }

  return (
    <TourProvider tourKey={TOUR_KEYS.RAG_SESSION}>
      <FormSchemaProvider>
        <LayoutContext.Provider value={threePanelLayout}>
          <ModuleContainer>
            <LeftPanel data-tour="sessions-left-panel">
              <SideBar>
                <LeftBarSearch
                  placeholder={t("generative:label.searchDocumentsSessions")}
                  value={leftQuery}
                  onChange={(event: ChangeEvent<HTMLInputElement>) =>
                    setLeftQuery(event.target.value)
                  }
                  groups={filterGroups}
                  active={active}
                  onActiveChange={setActive}
                />
                <Divider />
                {showDocuments && (
                  <Box
                    data-tour="rag-documents"
                    sx={{
                      flex: showSessions ? "1 1 55%" : "1 1 100%",
                      minHeight: 0,
                      display: "flex",
                    }}
                  >
                    <DocumentsSection
                      sessionId={sessionId}
                      indexStatus={indexStatus}
                      onDocumentChange={startIndexing}
                      searchQuery={leftQuery}
                      onCountChange={setDocumentCount}
                    />
                  </Box>
                )}
                {showDocuments && showSessions && <Divider />}
                {showSessions && (
                  <Box
                    sx={{
                      flex: showDocuments ? "1 1 45%" : "1 1 100%",
                      minHeight: 0,
                      display: "flex",
                    }}
                  >
                    <SessionBar
                      sessions={visibleSessions}
                      selectedSessionId={sessionId}
                      handleSessionClick={handleSessionClick}
                      handleSessionDelete={handleSessionDelete}
                      embedded
                      searchQuery={leftQuery}
                      title={ragTitle}
                      homeRoute="/app/generative/rag"
                    />
                  </Box>
                )}
              </SideBar>
            </LeftPanel>

            <CenterPanel>
              <GenerativeChat
                key={sessionId}
                indexStatus={indexStatus ?? undefined}
                generatorName={generatorName ?? undefined}
                onProcessSettled={refreshIndexStatus}
              />
            </CenterPanel>

            <RightPanel
              toggleButtonTop="50%"
              data-tour="parameters-right-panel"
            >
              <RAGConfigPanel
                sessionId={sessionId}
                indexStatus={indexStatus ?? undefined}
                onSaved={handleConfigurationSaved}
                onRetryIndexing={startIndexing}
                onSessionRenamed={handleSessionRenamed}
                onGeneratorChange={setGeneratorName}
                sessionName={
                  sessions.find((session) => session.id === sessionId)?.name
                }
              />
            </RightPanel>
          </ModuleContainer>
        </LayoutContext.Provider>
      </FormSchemaProvider>
    </TourProvider>
  );
}
