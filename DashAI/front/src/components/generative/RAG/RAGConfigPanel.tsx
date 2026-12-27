import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import {
  Box,
  ButtonBase,
  CircularProgress,
  Collapse,
  IconButton,
  LinearProgress,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import EditOutlinedIcon from "@mui/icons-material/EditOutlined";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import HelpOutlineIcon from "@mui/icons-material/HelpOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import SyncRoundedIcon from "@mui/icons-material/SyncRounded";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import SideBar from "../../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../../threeSectionLayout/panelContainers/RightBarHeader";
import Callout from "../../shared/Callout";
import DashButton from "../../shared/DashButton";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import LoadingText from "../../shared/LoadingText";
import PresetList from "./PresetList";
import AdvancedAppliedCard from "./AdvancedAppliedCard";
import TopKControl from "./TopKControl";
import { clampTopK, effectiveTopK, hasOwnTopK } from "./retrieverTopK";
import { NO_IGNORED_KEYS, deepEqual } from "./configEquality";
import {
  RETRIEVER_MATCH_IGNORED_KEYS,
  findMatchingPreset,
  isPresetReference,
} from "./presetMatching";
import RAGSectionHelpDialog from "./RAGSectionHelpDialog";
import PromptEditor from "./PromptEditor";
import GeneratorPicker from "./GeneratorPicker";
import QueryTransformationPicker from "./QueryTransformationPicker";
import ChunkingAdvancedModal from "../../../pages/generative/RAGSession/advanced/ChunkingAdvancedModal";
import RetrieverAdvancedModal from "../../../pages/generative/RAGSession/advanced/RetrieverAdvancedModal";
import {
  getChunkingPresets,
  getRAGSession,
  getRetrieverComponents,
  getRetrieverPresets,
  getSessionConfiguration,
  updateGenerativeSessionParams,
} from "../../../api/rag";
import { updateGenerativeSession } from "../../../api/session";
import { getRequiredDownloads } from "../../../api/component";
import { subscribeAnyDownloadState } from "../../models/model/ComponentDownloadControl";
import { getApiErrorMessage } from "../../../utils/apiError";
import type {
  IRAGConfigSection,
  IRAGConfiguration,
  IRAGIndexStatus,
  IRAGPreset,
} from "../../../types/ragConfiguration";
import type { RetrieverPresetRecipe } from "../../../types/retrieverPreset";
import type { IComponent } from "../../../types/component";
import redactPaths from "../../../utils/redactPaths";
import SubtitleMark from "../../shared/logo/SubtitleMark";
import StatusMark from "../../shared/logo/StatusMark";
import { useTourContext as useTourContextJs } from "../../tour/TourProvider";

const SECTIONS = [
  "chunking_model",
  "query_transformation",
  "retriever_model",
  "generation_model",
  "prompt",
] as const;

type SectionKey = (typeof SECTIONS)[number];

interface ComponentRef {
  component: string;
  params: Record<string, unknown>;
}

type Draft = {
  chunking_model: ComponentRef;
  query_transformation: ComponentRef | null;
  retriever_model: ComponentRef;
  generation_model: ComponentRef;
  prompt: ComponentRef;
};

type Configuration = IRAGConfiguration & {
  query_transformation?: IRAGConfigSection;
};

type Preset = IRAGPreset | RetrieverPresetRecipe;

interface MissingDownload {
  name: string;
  display_name?: string | null;
}

interface RAGConfigPanelProps {
  sessionId: number;
  indexStatus?: IRAGIndexStatus | null;
  onSaved?: () => void;
  onRetryIndexing?: () => void;
  onSessionRenamed?: (name: string) => void;
  onGeneratorChange?: (name: string) => void;
  sessionName?: string;
}

interface TourStep {
  target?: string;
  section?: SectionKey;
}

interface TourSlice {
  run: boolean;
  stepIndex: number;
  steps: TourStep[];
}

const useTourContext = useTourContextJs as unknown as () => TourSlice | null;

const TOUR_SECTION_SETTLE_MS = 400;

const PRESET_MATCH_IGNORED_KEYS: Partial<
  Record<SectionKey, ReadonlyArray<string>>
> = {
  chunking_model: NO_IGNORED_KEYS,
  retriever_model: RETRIEVER_MATCH_IGNORED_KEYS,
};

function mergeSavedParameters(
  current: Draft,
  parameters?: Record<string, unknown> | null,
): Draft {
  if (!parameters) return current;
  const next = { ...current } as Record<SectionKey, unknown>;
  SECTIONS.forEach((key) => {
    if (Object.prototype.hasOwnProperty.call(parameters, key))
      next[key] = parameters[key];
  });
  return next as Draft;
}

function isClearedReference(value: unknown): boolean {
  if (value === null || typeof value !== "object") return false;
  const ref = value as { component?: unknown; params?: unknown };
  return (
    ref.component === "" &&
    ref.params !== null &&
    typeof ref.params === "object" &&
    !Array.isArray(ref.params)
  );
}

function same(left: unknown, right: unknown): boolean {
  if (left === undefined || right === undefined) return left === right;
  return deepEqual(left, right);
}

function useStableConfig<T>(value: T): T {
  const [stable, setStable] = useState(value);
  if (!deepEqual(stable, value)) {
    setStable(value);
    return value;
  }
  return stable;
}

export default function RAGConfigPanel({
  sessionId,
  indexStatus,
  onSaved,
  onRetryIndexing,
  onSessionRenamed,
  onGeneratorChange,
  sessionName,
}: RAGConfigPanelProps) {
  const { t, i18n } = useTranslation(["generative", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const theme = useTheme();

  const [configuration, setConfiguration] = useState<Configuration | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [expandedSection, setExpandedSection] = useState<SectionKey | null>(
    SECTIONS[0],
  );
  const [promptValid, setPromptValid] = useState(true);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [savedDraft, setSavedDraft] = useState<Draft | null>(null);
  const [modelAvailable, setModelAvailable] = useState(true);
  const [chunkingPresets, setChunkingPresets] = useState<IRAGPreset[]>([]);
  const [retrieverPresets, setRetrieverPresets] = useState<
    RetrieverPresetRecipe[]
  >([]);
  const [retrieverComponents, setRetrieverComponents] = useState<IComponent[]>(
    [],
  );
  const [showChunkingAdvanced, setShowChunkingAdvanced] = useState(false);
  const [showRetrieverAdvanced, setShowRetrieverAdvanced] = useState(false);
  const [editingMetadata, setEditingMetadata] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [helpSection, setHelpSection] = useState<SectionKey | null>(null);
  const [missingRetrieverDownloads, setMissingRetrieverDownloads] = useState<
    MissingDownload[]
  >([]);
  const topKRequestRef = useRef(0);

  const tour = useTourContext();
  const tourStep = tour?.run ? tour.steps[tour.stepIndex] : null;
  const tourSection = tourStep?.section ?? null;
  const tourTarget = tourSection ? (tourStep?.target ?? null) : null;
  useEffect(() => {
    if (!tourSection) return undefined;
    setExpandedSection(tourSection);
    const timer = setTimeout(() => {
      if (tourTarget)
        document
          .querySelector(tourTarget)
          ?.scrollIntoView({ block: "nearest" });
      window.dispatchEvent(new Event("resize"));
    }, TOUR_SECTION_SETTLE_MS);
    return () => clearTimeout(timer);
  }, [tourSection, tourTarget]);

  const load = useCallback(async () => {
    if (!sessionId) return;
    setHelpSection(null);
    setLoading(true);
    setLoadFailed(false);
    try {
      const [session, resolved] = await Promise.all([
        getRAGSession(sessionId),
        getSessionConfiguration(sessionId),
      ]);
      const parameters = (session.parameters || {}) as Record<
        string,
        ComponentRef | null | undefined
      >;
      const invalidSections = ["chunking_model", "retriever_model"].filter(
        (key) => !isPresetReference(parameters[key]),
      );
      if (invalidSections.length > 0)
        throw new Error(
          `RAG session has no valid reference in: ${invalidSections.join(", ")}`,
        );
      const empty = (): ComponentRef => ({ component: "", params: {} });
      const next: Draft = {
        chunking_model: parameters.chunking_model as ComponentRef,
        query_transformation: parameters.query_transformation ?? null,
        retriever_model: parameters.retriever_model as ComponentRef,
        prompt: parameters.prompt || empty(),
        generation_model: parameters.generation_model || empty(),
      };
      setDraft(next);
      setSavedDraft(next);
      setConfiguration(resolved as Configuration);
      setName(session.name || "");
      setDescription(session.description || "");
    } catch (error) {
      console.error("Failed to load RAG configuration:", error);
      setLoadFailed(true);
      enqueueSnackbar(t("generative:rag.paramsPanel.failedToLoad"), {
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [sessionId, enqueueSnackbar, t]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    getChunkingPresets()
      .then(setChunkingPresets)
      .catch((error) =>
        console.error("Failed to load chunking presets:", error),
      );
  }, []);

  useEffect(() => {
    getRetrieverComponents("BaseRetriever")
      .then(setRetrieverComponents)
      .catch((error) =>
        console.error("Failed to load retriever components:", error),
      );
  }, []);

  const presetTopK = clampTopK(
    effectiveTopK(draft?.retriever_model) ??
      configuration?.retriever_model?.top_k ??
      null,
  );
  useEffect(() => {
    getRetrieverPresets(presetTopK)
      .then(setRetrieverPresets)
      .catch((error) =>
        console.error("Failed to load retriever presets:", error),
      );
  }, [presetTopK]);

  const generatorName = draft?.generation_model?.component;
  useEffect(() => {
    if (generatorName !== undefined) onGeneratorChange?.(generatorName);
  }, [generatorName, onGeneratorChange]);

  const retrieverModel = useStableConfig<ComponentRef | null>(
    draft?.retriever_model ?? null,
  );
  useEffect(() => {
    if (!retrieverModel?.component) {
      setMissingRetrieverDownloads([]);
      return undefined;
    }
    let cancelled = false;
    const check = () =>
      getRequiredDownloads({ retriever_model: retrieverModel })
        .then((missing) => {
          if (!cancelled)
            setMissingRetrieverDownloads(missing as MissingDownload[]);
        })
        .catch(() => {
          if (!cancelled) setMissingRetrieverDownloads([]);
        });
    const timer = setTimeout(check, 300);
    const unsubscribe = subscribeAnyDownloadState(() => check());
    return () => {
      cancelled = true;
      clearTimeout(timer);
      unsubscribe();
    };
  }, [retrieverModel]);

  const retrieverDownloadMessage =
    missingRetrieverDownloads.length > 0
      ? t("common:componentDownload.mustDownloadNested", {
          names: missingRetrieverDownloads
            .map((missing) => missing.display_name || missing.name)
            .join(", "),
        })
      : null;

  const dirty = useMemo(() => !same(draft, savedDraft), [draft, savedDraft]);

  const dirtySections = useMemo(() => {
    if (!draft || !savedDraft) return [] as SectionKey[];
    return SECTIONS.filter((key) => !same(draft[key], savedDraft[key]));
  }, [draft, savedDraft]);

  const updateSection = useCallback(
    (key: SectionKey, value: ComponentRef | null) => {
      setDraft((previous) =>
        previous ? ({ ...previous, [key]: value } as Draft) : previous,
      );
    },
    [],
  );

  const handleSave = async () => {
    if (!dirty || saving || !draft) return;
    setSaving(true);
    const requestDraft = draft;
    try {
      const updated = await updateGenerativeSessionParams(
        sessionId,
        requestDraft,
      );
      const saved = mergeSavedParameters(
        requestDraft,
        updated?.parameters as Record<string, unknown> | undefined,
      );
      setDraft((previous) => {
        if (!previous) return previous;
        const next = { ...previous } as Record<SectionKey, unknown>;
        SECTIONS.forEach((key) => {
          if (same(previous[key], requestDraft[key])) next[key] = saved[key];
        });
        return next as Draft;
      });
      setSavedDraft(saved);
      const resolved = await getSessionConfiguration(sessionId);
      setConfiguration(resolved as Configuration);
      enqueueSnackbar(t("generative:rag.paramsPanel.updated"), {
        variant: "success",
      });
      onSaved?.();
    } catch (error) {
      console.error("Failed to update RAG session:", error);
      enqueueSnackbar(
        getApiErrorMessage(
          error,
          t("generative:rag.paramsPanel.failedToUpdate"),
        ),
        { variant: "error" },
      );
    } finally {
      setSaving(false);
    }
  };

  const handleDiscard = () => setDraft(savedDraft);

  const handleSaveMetadata = async () => {
    const trimmed = name.trim();
    if (!trimmed) {
      enqueueSnackbar(t("generative:rag.validation.nameRequired"), {
        variant: "error",
      });
      return;
    }
    try {
      await updateGenerativeSession({
        id: String(sessionId),
        formData: { name: trimmed, description },
      });
      setEditingMetadata(false);
      onSessionRenamed?.(trimmed);
      enqueueSnackbar(t("generative:rag.summary.sessionUpdated"), {
        variant: "success",
      });
    } catch (error) {
      console.error("Failed to update session metadata:", error);
      enqueueSnackbar(t("generative:rag.summary.failedToUpdateSession"), {
        variant: "error",
      });
    }
  };

  const header = (
    <RightBarHeader
      title={name || sessionName || t("common:session")}
      Icon={TuneRoundedIcon}
      actions={
        <Tooltip title={t("generative:rag.summary.edit")}>
          <span>
            <IconButton
              size="small"
              disabled={loading || loadFailed}
              onClick={() => setEditingMetadata((open) => !open)}
              aria-label={t("generative:rag.summary.edit")}
              aria-pressed={editingMetadata}
              sx={{
                color: editingMetadata ? "primary.main" : "text.secondary",
              }}
            >
              <EditOutlinedIcon sx={{ fontSize: 18 }} />
            </IconButton>
          </span>
        </Tooltip>
      }
    />
  );

  if (loading) {
    return (
      <SideBar>
        {header}
        <Box
          role="status"
          sx={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 2,
            color: "text.secondary",
          }}
        >
          <CircularProgress size={20} />
          <Typography variant="subtitle2">
            <LoadingText>{t("generative:rag.common.loading")}</LoadingText>
          </Typography>
        </Box>
      </SideBar>
    );
  }

  if (loadFailed || !configuration || !draft) {
    return (
      <SideBar>
        {header}
        <Box sx={{ p: 4, flex: 1 }}>
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineIcon}
            title={t("generative:rag.paramsPanel.failedToLoad")}
          >
            <DashButton tone="text" onClick={load} sx={{ mt: 1, ml: -0.75 }}>
              {t("generative:rag.index.retryIndexing")}
            </DashButton>
          </Callout>
        </Box>
      </SideBar>
    );
  }

  const budget = configuration.context_budget;
  const budgetUsed =
    budget.context_window > 0
      ? Math.min(
          100,
          Math.round(
            ((budget.context_window - budget.available) /
              budget.context_window) *
              100,
          ),
        )
      : 0;

  const matchedPreset = (key: SectionKey, presets: Preset[]) => {
    const ignoredKeys = PRESET_MATCH_IGNORED_KEYS[key];
    if (!ignoredKeys)
      throw new Error(`No preset match rule for section "${key}"`);
    if (isClearedReference(draft[key])) return null;
    return findMatchingPreset(
      draft[key] as ComponentRef,
      presets,
      ignoredKeys,
    ) as Preset | null;
  };

  const activePresetKey = (key: SectionKey, presets: Preset[]) => {
    const match = matchedPreset(key, presets);
    if (match) return match.key;
    return dirty ? null : (configuration[key]?.preset_key ?? null);
  };

  const hasAdvancedConfiguration = (key: SectionKey, presets: Preset[]) =>
    presets.length > 0 &&
    !isClearedReference(draft[key]) &&
    activePresetKey(key, presets) === null;

  const handleTopKCommit = (nextTopK: number) => {
    const ref = draft.retriever_model;
    const preset = matchedPreset("retriever_model", retrieverPresets);
    if (!preset) {
      if (!hasOwnTopK(ref))
        throw new Error(
          "The retriever has no top_k of its own to set; the slider must not be shown for it.",
        );
      updateSection("retriever_model", {
        ...ref,
        params: { ...ref.params, top_k: nextTopK },
      });
      return;
    }
    topKRequestRef.current += 1;
    const requestId = topKRequestRef.current;
    getRetrieverPresets(nextTopK)
      .then((recipes) => {
        if (requestId !== topKRequestRef.current) return;
        const recipe = recipes.find((item) => item.key === preset.key);
        if (!recipe)
          throw new Error(
            `The backend returned no "${preset.key}" retriever preset.`,
          );
        updateSection("retriever_model", {
          component: recipe.component,
          params: recipe.params,
        });
      })
      .catch((error) => {
        console.error("Failed to apply the Top K:", error);
        enqueueSnackbar(getApiErrorMessage(error), { variant: "error" });
      });
  };

  const retrieverDisplayName = (component?: string) => {
    if (!component) return null;
    if (component === configuration.retriever_model?.component)
      return configuration.retriever_model.display_name || component;
    const found = retrieverComponents.find((item) => item.name === component);
    const displayName = found?.display_name as
      string | Record<string, string> | undefined;
    if (!displayName) return component;
    if (typeof displayName === "string") return displayName;
    return displayName[i18n.language] || displayName.en || component;
  };

  const sectionSummary = (key: SectionKey) => {
    const section = configuration[key];
    if (!section) return "";
    if (key === "chunking_model") {
      const preset = matchedPreset(key, chunkingPresets);
      if (preset)
        return [preset.display_name, preset.description]
          .filter(Boolean)
          .join(", ");
      return [section.preset_display_name, section.summary]
        .filter(Boolean)
        .join(", ");
    }
    if (key === "retriever_model") {
      const ref = draft.retriever_model;
      const unchanged = same(ref, savedDraft?.retriever_model);
      const preset = matchedPreset(key, retrieverPresets);
      const presetLabel =
        preset?.display_name ||
        (unchanged ? section.preset_display_name : null);
      const retrieverLabel = retrieverDisplayName(ref?.component);
      const k = effectiveTopK(ref) ?? section.top_k;
      return [
        presetLabel,
        retrieverLabel !== presetLabel ? retrieverLabel : null,
        k ? t("generative:rag.config.chunkCount", { count: k }) : null,
      ]
        .filter(Boolean)
        .join(", ");
    }
    if (key === "query_transformation" && !draft.query_transformation)
      return t("generative:rag.config.queryTransformation.off");
    return section.display_name || "";
  };

  const sectionBody = (key: SectionKey): ReactNode => {
    if (key === "chunking_model")
      return (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <PresetList
            presets={chunkingPresets}
            activeKey={activePresetKey("chunking_model", chunkingPresets)}
            onSelect={(preset) =>
              updateSection("chunking_model", {
                component: preset.component,
                params: preset.params,
              })
            }
          />
          {hasAdvancedConfiguration("chunking_model", chunkingPresets) && (
            <AdvancedAppliedCard />
          )}
          <DashButton fullWidth onClick={() => setShowChunkingAdvanced(true)}>
            {t("generative:rag.config.advanced")}
          </DashButton>
          <ChunkingAdvancedModal
            open={showChunkingAdvanced}
            onClose={() => setShowChunkingAdvanced(false)}
            chunkingModel={draft.chunking_model}
            setChunkingModel={(value: ComponentRef) =>
              updateSection("chunking_model", value)
            }
          />
        </Box>
      );
    if (key === "retriever_model") {
      const retrieverTopK = effectiveTopK(draft.retriever_model);
      return (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <Box data-tour="rag-retrieval-presets">
            <PresetList
              presets={retrieverPresets}
              activeKey={activePresetKey("retriever_model", retrieverPresets)}
              onSelect={(preset) =>
                updateSection("retriever_model", {
                  component: preset.component,
                  params: preset.params,
                })
              }
            />
          </Box>
          {hasAdvancedConfiguration("retriever_model", retrieverPresets) && (
            <AdvancedAppliedCard />
          )}
          {retrieverDownloadMessage && (
            <Callout
              tone={theme.palette.warning.main}
              Icon={WarningAmberRoundedIcon}
              title={retrieverDownloadMessage}
            />
          )}
          {retrieverTopK !== null && (
            <Box data-tour="rag-top-k">
              <TopKControl
                value={retrieverTopK}
                adjustable={
                  matchedPreset("retriever_model", retrieverPresets) !== null ||
                  hasOwnTopK(draft.retriever_model)
                }
                onCommit={handleTopKCommit}
              />
            </Box>
          )}
          <DashButton
            fullWidth
            data-tour="rag-retrieval-advanced"
            onClick={() => setShowRetrieverAdvanced(true)}
          >
            {t("generative:rag.config.advanced")}
          </DashButton>
          <RetrieverAdvancedModal
            open={showRetrieverAdvanced}
            onClose={() => setShowRetrieverAdvanced(false)}
            selectedParadigm={null}
            allParadigms={retrieverComponents}
            retrieverModel={draft.retriever_model}
            setRetrieverModel={(value: ComponentRef) =>
              updateSection("retriever_model", value)
            }
            downloadMessage={retrieverDownloadMessage}
          />
        </Box>
      );
    }
    if (key === "query_transformation")
      return (
        <QueryTransformationPicker
          value={draft.query_transformation}
          onChange={(value: ComponentRef | null) =>
            updateSection("query_transformation", value)
          }
          section={configuration.query_transformation}
        />
      );
    if (key === "prompt")
      return (
        <PromptEditor
          promptModel={draft.prompt}
          setPromptModel={(value: ComponentRef) =>
            updateSection("prompt", value)
          }
          onValidityChange={setPromptValid}
        />
      );
    return (
      <GeneratorPicker
        generatorModel={draft.generation_model}
        setGeneratorModel={(value: ComponentRef) =>
          updateSection("generation_model", value)
        }
        onAvailabilityChange={setModelAvailable}
      />
    );
  };

  const retryAction = onRetryIndexing ? (
    <DashButton
      tone="text"
      onClick={() => onRetryIndexing()}
      sx={{ mt: 1, ml: -0.75 }}
    >
      {t("generative:rag.index.retryIndexing")}
    </DashButton>
  ) : null;

  const indexNotices: ReactNode[] = [];
  if (indexStatus?.status === "indexing") {
    const progress = indexStatus.job?.progress;
    indexNotices.push(
      <Callout
        key="indexing"
        tone={theme.palette.primary.main}
        Icon={SyncRoundedIcon}
        title={
          <LoadingText>
            {t("generative:rag.index.indexingInProgress")}
          </LoadingText>
        }
      >
        <LinearProgress
          variant={
            typeof progress === "number" ? "determinate" : "indeterminate"
          }
          value={progress ?? 0}
          aria-label={t("generative:rag.index.indexingInProgress")}
          sx={{ mt: 1.5, height: 4, borderRadius: 2 }}
        />
      </Callout>,
    );
  }
  if (indexStatus?.status === "stale")
    indexNotices.push(
      <Callout
        key="stale"
        tone={theme.palette.warning.main}
        Icon={WarningAmberRoundedIcon}
        title={indexStatus.message}
      />,
    );
  if (
    ["error", "killed"].includes(indexStatus?.job?.status ?? "") &&
    indexStatus?.status !== "indexing"
  )
    indexNotices.push(
      <Callout
        key="failed"
        tone={theme.palette.error.main}
        Icon={ErrorOutlineIcon}
        title={
          redactPaths(indexStatus?.job?.error || "") ||
          t("generative:rag.index.indexFailed")
        }
      >
        {retryAction}
      </Callout>,
    );
  if (
    indexStatus?.job?.status === "cancelled" &&
    ["not_indexed", "stale"].includes(indexStatus?.status ?? "")
  )
    indexNotices.push(
      <Callout
        key="cancelled"
        tone={theme.palette.cancelled.main}
        Icon={DoNotDisturbOnOutlinedIcon}
        title={t("generative:rag.index.indexCancelled")}
      >
        {retryAction}
      </Callout>,
    );

  const unsavedElsewhere = dirtySections.some((key) => key !== expandedSection);

  return (
    <SideBar>
      {header}

      <Collapse in={editingMetadata} unmountOnExit sx={{ flexShrink: 0 }}>
        <Box
          sx={{
            display: "flex",
            flexDirection: "column",
            gap: 2.5,
            p: 3,
            borderBottom: `1px solid ${theme.palette.divider}`,
          }}
        >
          <FormSchemaFieldCard
            label={t("generative:rag.summary.sessionName")}
            description={t("generative:create.nameHint")}
          >
            <TextField
              autoFocus
              fullWidth
              size="small"
              value={name}
              onChange={(event) => setName(event.target.value)}
              slotProps={{
                htmlInput: {
                  "aria-label": t("generative:rag.summary.sessionName"),
                },
              }}
            />
          </FormSchemaFieldCard>
          <FormSchemaFieldCard
            label={t("generative:rag.summary.sessionDescription")}
            description={t("generative:create.descriptionHint")}
          >
            <TextField
              fullWidth
              multiline
              minRows={3}
              size="small"
              placeholder={t("generative:create.descriptionPlaceholder")}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              slotProps={{
                htmlInput: {
                  "aria-label": t("generative:rag.summary.sessionDescription"),
                },
              }}
            />
          </FormSchemaFieldCard>
          <Box sx={{ display: "flex", justifyContent: "flex-end", gap: 1 }}>
            <DashButton tone="text" onClick={() => setEditingMetadata(false)}>
              {t("generative:rag.summary.cancel")}
            </DashButton>
            <DashButton tone="primary" onClick={handleSaveMetadata}>
              {t("generative:rag.summary.save")}
            </DashButton>
          </Box>
        </Box>
      </Collapse>

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          overscrollBehavior: "contain",
        }}
      >
        {indexNotices.length > 0 && (
          <Box
            sx={{
              display: "flex",
              flexDirection: "column",
              gap: 2,
              px: 3,
              pt: 3,
            }}
          >
            {indexNotices}
          </Box>
        )}

        {SECTIONS.map((key) => {
          const section = configuration[key];
          if (!section) return null;
          const invalid = key === "prompt" && !promptValid;
          const open = expandedSection === key;
          const titleId = `rag-section-title-${key}`;
          const bodyId = `rag-section-body-${key}`;
          const isDirty = dirtySections.includes(key);
          const unsavedText = t("generative:rag.config.unsavedIn", {
            sections: section.section_name,
          });
          return (
            <Box
              key={key}
              sx={{ borderBottom: `1px solid ${theme.palette.divider}` }}
            >
              <Box sx={{ display: "flex", alignItems: "center", pr: 3 }}>
                <ButtonBase
                  data-tour={`rag-section-${key}`}
                  onClick={() => setExpandedSection(open ? null : key)}
                  aria-expanded={open}
                  aria-controls={bodyId}
                  sx={{
                    flex: 1,
                    minWidth: 0,
                    display: "flex",
                    alignItems: "center",
                    gap: 1.5,
                    pl: 4.5,
                    pr: 1,
                    py: 3,
                    textAlign: "left",
                    justifyContent: "flex-start",
                    "&:hover": { bgcolor: theme.palette.action.hover },
                    "&.Mui-focusVisible": {
                      outline: `2px solid ${theme.palette.primary.main}`,
                      outlineOffset: -2,
                    },
                  }}
                >
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Box
                      sx={{ display: "flex", alignItems: "center", gap: 1.5 }}
                    >
                      <Typography
                        variant="subtitle1"
                        id={titleId}
                        component="h3"
                        sx={{
                          fontWeight: 600,
                          color: invalid ? "error.main" : "text.primary",
                        }}
                      >
                        {section.section_name}
                      </Typography>
                      {isDirty && (
                        <StatusMark
                          color="warning.main"
                          title={unsavedText}
                          label={unsavedText}
                          sx={{ width: 9 }}
                        />
                      )}
                    </Box>
                    <Typography
                      variant="body2"
                      noWrap
                      title={sectionSummary(key)}
                      sx={{ color: "text.secondary", mt: 0.25 }}
                    >
                      {sectionSummary(key)}
                    </Typography>
                  </Box>
                  <KeyboardArrowDownIcon
                    sx={{
                      fontSize: 20,
                      color: "text.secondary",
                      transform: open ? "rotate(180deg)" : "none",
                      transition: `transform ${theme.layout.motion.base} ${theme.layout.motion.easing}`,
                    }}
                  />
                </ButtonBase>
                <Tooltip
                  title={t("generative:rag.help.title", {
                    section: section.section_name,
                  })}
                >
                  <IconButton
                    size="small"
                    aria-label={t("generative:rag.help.button")}
                    aria-describedby={titleId}
                    onClick={() => setHelpSection(key)}
                    sx={{ color: "text.secondary", flexShrink: 0 }}
                  >
                    <HelpOutlineIcon sx={{ fontSize: 18 }} />
                  </IconButton>
                </Tooltip>
              </Box>
              <Collapse in={open} timeout="auto">
                <Box
                  id={bodyId}
                  role="region"
                  aria-labelledby={titleId}
                  sx={{ px: 4.5, pb: 4 }}
                >
                  {section.description && (
                    <Typography
                      variant="subtitle2"
                      sx={{
                        lineHeight: 1.5,
                        color: "text.secondary",
                        mb: 3,
                      }}
                    >
                      {section.description}
                    </Typography>
                  )}
                  {sectionBody(key)}
                </Box>
              </Collapse>
            </Box>
          );
        })}
      </Box>

      <RAGSectionHelpDialog
        open={Boolean(helpSection)}
        onClose={() => setHelpSection(null)}
        sectionKey={helpSection}
        section={helpSection ? (configuration[helpSection] ?? null) : null}
        dirty={helpSection ? dirtySections.includes(helpSection) : false}
      />

      <Box
        sx={{
          flexShrink: 0,
          px: 4.5,
          pt: 3,
          pb: 3,
          borderTop: `1px solid ${theme.palette.divider}`,
        }}
      >
        <Box
          sx={{
            display: "flex",
            alignItems: "baseline",
            justifyContent: "space-between",
            gap: 2,
          }}
        >
          <Typography variant="sectionLabel" color="text.secondary">
            <SubtitleMark inline />
            {t("generative:rag.config.contextBudget")}
          </Typography>
          <Typography
            component="p"
            variant="code"
            sx={{
              fontWeight: 500,
              color: budget.is_valid ? "text.secondary" : "error.main",
            }}
          >
            {budgetUsed}%
          </Typography>
        </Box>
        <LinearProgress
          variant="determinate"
          value={budgetUsed}
          color={budget.is_valid ? "primary" : "error"}
          aria-label={t("generative:rag.config.contextBudget")}
          sx={{
            mt: 1.5,
            height: 5,
            borderRadius: 3,
            bgcolor: alpha(
              budget.is_valid
                ? theme.palette.primary.main
                : theme.palette.error.main,
              0.14,
            ),
          }}
        />
        <Typography
          variant="body2"
          sx={{
            color: "text.secondary",
            mt: 1.5,
            lineHeight: 1.45,
          }}
        >
          {t("generative:validation.contextSpace", {
            availableChars: budget.available.toLocaleString(),
          })}
        </Typography>
        {!budget.is_valid && (
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineIcon}
            title={t("generative:validation.insufficientContextDescription")}
            sx={{ mt: 2 }}
          />
        )}
        {unsavedElsewhere && (
          <Typography variant="body2" sx={{ color: "warning.main", mt: 2 }}>
            {t("generative:rag.config.unsavedIn", {
              sections: dirtySections
                .map((key) => configuration[key]?.section_name)
                .filter(Boolean)
                .join(", "),
            })}
          </Typography>
        )}
        <Box
          sx={{
            display: "flex",
            justifyContent: "flex-end",
            alignItems: "center",
            gap: 1.5,
            mt: 3,
          }}
        >
          <DashButton tone="text" onClick={handleDiscard} disabled={!dirty}>
            {t("generative:rag.config.discard")}
          </DashButton>
          <DashButton
            tone="primary"
            onClick={handleSave}
            aria-busy={saving || undefined}
            startIcon={
              saving ? <CircularProgress size={14} color="inherit" /> : null
            }
            disabled={
              !dirty ||
              saving ||
              !modelAvailable ||
              !promptValid ||
              missingRetrieverDownloads.length > 0
            }
          >
            {t("generative:rag.paramsPanel.save")}
          </DashButton>
        </Box>
      </Box>
    </SideBar>
  );
}
