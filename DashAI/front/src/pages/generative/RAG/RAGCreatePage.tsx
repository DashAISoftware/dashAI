import { useCallback, useEffect, useMemo, useState, type Context } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import { Box, TextField, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import MenuBookIcon from "@mui/icons-material/MenuBook";
import ModuleContainer from "../../../components/layout/ModuleContainer";
import LeftPanel from "../../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../../components/threeSectionLayout/panels/RightPanel";
import ComponentDetailsPanel from "../../../components/custom/ComponentDetailsPanel";
import ComponentSelector from "../../../components/custom/ComponentSelector";
import {
  getComponentCredentialState,
  useCredentialStatuses,
  type PickableComponent,
} from "../../../components/custom/componentTypes";
import SessionBar from "../../../components/generative/SessionBar";
import RAGBackCrumb from "../../../components/generative/RAG/RAGBackCrumb";
import {
  useGenerativeSlice,
  type GenerativeSession,
} from "../../../components/generative/generativeTypes";
import FormSchemaFieldCard from "../../../components/shared/FormSchemaFieldCard";
import LoadingText from "../../../components/shared/LoadingText";
import StepperNavigationFooter from "../../../components/shared/StepperNavigationFooter";
import { createRAGSession, getGeneratorComponents } from "../../../api/rag";
import { RAG_WORKFLOW_NAME } from "../../../constants/generativeWorkflows";
import { useTaskDisplayName } from "../../../hooks/generative/useTaskDisplayName";
import { useThreePanelLayout } from "../../../hooks/useThreePanelsLayout";
import { ThreePanelLayoutContext } from "../../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import { FormSchemaProvider } from "../../../contexts/schema";
import { TourProvider } from "../../../components/tour/TourProvider";
import { TOUR_KEYS } from "../../../constants/tours";
import { generateSequentialName } from "../../../utils/nameGenerator";
import { toSentenceCase } from "../../../utils/naming";
import { getApiErrorMessage } from "../../../utils/apiError";
import { dashButtonSx } from "../../../styles/dashButton";
import SubtitleMark from "../../../components/shared/logo/SubtitleMark";
import LoadingMark from "../../../components/shared/logo/LoadingMark";

const sequentialName = generateSequentialName as unknown as (options: {
  base: string;
  items: GenerativeSession[];
  getName: (session: GenerativeSession) => string;
  spaced?: boolean;
}) => { defaultName: string };

const LayoutContext = ThreePanelLayoutContext as unknown as Context<
  ReturnType<typeof useThreePanelLayout>
>;

export default function RAGCreatePage() {
  const navigate = useNavigate();
  const theme = useTheme();
  const { t, i18n } = useTranslation(["generative", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const threePanelLayout = useThreePanelLayout({ storageKey: "generative" });
  const { sessions, setSessions, deleteSessionById } = useGenerativeSlice();
  const ragTitle = useTaskDisplayName(RAG_WORKFLOW_NAME) as string;

  const [name, setName] = useState("");
  const [isNameTouched, setIsNameTouched] = useState(false);
  const [models, setModels] = useState<PickableComponent[]>([]);
  const [loadingModels, setLoadingModels] = useState(true);
  const [selectedModel, setSelectedModel] = useState<PickableComponent | null>(
    null,
  );
  const [submitting, setSubmitting] = useState(false);

  const { statuses, loaded: credentialsLoaded } = useCredentialStatuses();

  useEffect(() => {
    if (isNameTouched) return;
    const { defaultName } = sequentialName({
      base: toSentenceCase(
        t("common:defaultName.session", { task: "RAG" }),
        i18n.language,
      ),
      items: sessions ?? [],
      getName: (session: GenerativeSession) => session?.name,
      spaced: true,
    });
    setName(defaultName);
  }, [sessions, isNameTouched, t, i18n.language]);

  useEffect(() => {
    let cancelled = false;
    getGeneratorComponents()
      .then((data) => {
        if (!cancelled)
          setModels((data || []) as unknown as PickableComponent[]);
      })
      .catch((error) => {
        console.error("Failed to load generation models:", error);
        enqueueSnackbar(t("generative:error.failedToLoadModels"), {
          variant: "error",
        });
      })
      .finally(() => {
        if (!cancelled) setLoadingModels(false);
      });
    return () => {
      cancelled = true;
    };
  }, [enqueueSnackbar, t]);

  const handleDownloadChange = useCallback(
    (model: PickableComponent, isDownloaded: boolean) => {
      setModels((previous) =>
        previous.map((item) =>
          item.name === model.name
            ? { ...item, downloaded: isDownloaded }
            : item,
        ),
      );
    },
    [],
  );

  const selectedModelState = useMemo(
    () =>
      models.find((model) => model.name === selectedModel?.name) ??
      selectedModel,
    [models, selectedModel],
  );

  const modelUnavailable = useMemo(() => {
    if (!selectedModelState) return true;
    const needsDownload =
      Boolean(selectedModelState.metadata?.requires_download) &&
      !selectedModelState.downloaded;
    const { locked } = getComponentCredentialState(
      selectedModelState,
      statuses,
      credentialsLoaded,
    );
    return needsDownload || locked;
  }, [selectedModelState, statuses, credentialsLoaded]);

  const nameMissing = !name.trim();
  const canCreate =
    !nameMissing && Boolean(selectedModel) && !modelUnavailable && !submitting;

  const handleCreate = async () => {
    if (!canCreate || !selectedModel) return;
    setSubmitting(true);
    try {
      const created = (await createRAGSession({
        name: name.trim(),
        description: "",
        parameters: {
          generation_model: { component: selectedModel.name, params: {} },
        },
      })) as unknown as GenerativeSession;
      setSessions?.((previous) => [...(previous ?? []), created]);
      enqueueSnackbar(t("generative:rag.messages.success"), {
        variant: "success",
      });
      navigate(`/app/generative/rag/sessions/${created.id}`);
    } catch (error) {
      console.error("Error creating RAG session:", error);
      enqueueSnackbar(
        getApiErrorMessage(error, t("generative:error.failedToCreateSession")),
        { variant: "error" },
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <TourProvider tourKey={TOUR_KEYS.RAG_CREATE}>
      <FormSchemaProvider>
        <LayoutContext.Provider value={threePanelLayout}>
          <ModuleContainer>
            <LeftPanel data-tour="sessions-left-panel">
              <SessionBar
                sessions={sessions}
                handleSessionClick={(sessionId) =>
                  navigate(`/app/generative/rag/sessions/${sessionId}`)
                }
                handleSessionDelete={deleteSessionById}
                title={ragTitle}
                homeRoute="/app/generative/rag"
              />
            </LeftPanel>

            <CenterPanel>
              <Box
                sx={{
                  display: "flex",
                  flexDirection: "column",
                  height: "100%",
                  width: "100%",
                  minHeight: 0,
                  px: 4,
                  pt: 4,
                }}
              >
                <RAGBackCrumb page="create" />
                <Box sx={{ mb: 4 }}>
                  <Typography component="h1" variant="h2">
                    {t("generative:rag.create.title")}
                  </Typography>
                  <Typography
                    variant="subtitle1"
                    sx={{ color: "text.secondary", mt: 0.5 }}
                  >
                    {t("generative:rag.create.subtitle")}
                  </Typography>
                </Box>

                <Box
                  sx={{
                    flex: 1,
                    minHeight: 0,
                    display: "flex",
                    flexDirection: "column",
                    gap: 3,
                    overflowY: "auto",
                    overscrollBehavior: "contain",
                    pb: 2,
                  }}
                >
                  <FormSchemaFieldCard
                    label={t("generative:label.sessionName")}
                    description={t("generative:create.nameHint")}
                  >
                    <TextField
                      data-tour="rag-session-name"
                      autoFocus
                      fullWidth
                      size="small"
                      value={name}
                      required
                      onChange={(event) => {
                        setIsNameTouched(true);
                        setName(event.target.value);
                      }}
                      error={isNameTouched && nameMissing}
                      helperText={
                        isNameTouched && nameMissing
                          ? t("common:nameRequired")
                          : ""
                      }
                      disabled={submitting}
                      slotProps={{
                        htmlInput: {
                          "aria-label": t("generative:label.sessionName"),
                        },
                      }}
                    />
                  </FormSchemaFieldCard>

                  <Box
                    data-tour="rag-model-selector"
                    sx={{
                      display: "flex",
                      flexDirection: "column",
                      flex: "1 0 auto",
                      minHeight: 320,
                    }}
                  >
                    <Typography
                      variant="sectionLabel"
                      component="h2"
                      color="text.secondary"
                      sx={{ mb: 1.5 }}
                    >
                      <SubtitleMark inline />
                      {t("generative:rag.create.selectModel")}
                    </Typography>
                    {loadingModels ? (
                      <Box
                        role="status"
                        sx={{
                          flex: 1,
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          flexDirection: "column",
                          gap: 2,
                          py: 6,
                          color: "text.secondary",
                        }}
                      >
                        <LoadingMark />
                        <Typography variant="subtitle2">
                          <LoadingText>{t("common:loading")}</LoadingText>
                        </Typography>
                      </Box>
                    ) : (
                      <ComponentSelector
                        components={models}
                        selected={selectedModel}
                        onSelect={setSelectedModel}
                        onDownloadChange={handleDownloadChange}
                        flat
                        searchPlaceholder={t("generative:label.searchModels")}
                      />
                    )}
                  </Box>
                </Box>

                <StepperNavigationFooter
                  bottomGap
                  onBack={() => navigate("/app/generative")}
                  onNext={handleCreate}
                  backDisabled={submitting}
                  nextDisabled={!canCreate}
                  nextLabel={t("generative:button.createSession")}
                  nextDataTour="rag-create-button"
                  loading={submitting}
                  variant="save"
                  leftContent={
                    <Box
                      component="button"
                      type="button"
                      data-tour="rag-prompt-library"
                      disabled={submitting}
                      onClick={() => navigate("/app/generative/rag/prompts")}
                      sx={dashButtonSx(theme, "text")}
                    >
                      <MenuBookIcon />
                      {t("generative:rag.prompt.library.title")}
                    </Box>
                  }
                />
              </Box>
            </CenterPanel>

            <RightPanel toggleButtonTop="50%">
              <ComponentDetailsPanel
                component={selectedModelState}
                dataTour="rag-model-details"
              />
            </RightPanel>
          </ModuleContainer>
        </LayoutContext.Provider>
      </FormSchemaProvider>
    </TourProvider>
  );
}
