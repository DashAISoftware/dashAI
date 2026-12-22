import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import PropTypes from "prop-types";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  Box,
  Button,
  CircularProgress,
  Collapse,
  IconButton,
  LinearProgress,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import EditIcon from "@mui/icons-material/Edit";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import FiberManualRecordIcon from "@mui/icons-material/FiberManualRecord";
import HelpOutlineIcon from "@mui/icons-material/HelpOutline";
import SideBar from "../../threeSectionLayout/panelContainers/SideBar";
import PresetCardList from "./PresetCardList";
import AdvancedAppliedCard from "./AdvancedAppliedCard";
import TopKControl from "./TopKControl";
import { clampTopK, effectiveTopK, hasOwnTopK } from "./retrieverTopK";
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
import { useTourContext } from "../../tour/TourProvider";
import { NO_IGNORED_KEYS, deepEqual } from "./configEquality";
import {
  RETRIEVER_MATCH_IGNORED_KEYS,
  findMatchingPreset,
  isPresetReference,
} from "./presetMatching";
import { stripFolders } from "../../../utils/pathText";

/**
 * Section keys, matching the RAG parameter keys the backend uses, in the order
 * the pipeline applies them: split the documents, transform the query, retrieve
 * from them, answer with a model, phrase it with a prompt.
 */
const SECTIONS = [
  "chunking_model",
  "query_transformation",
  "retriever_model",
  "generation_model",
  "prompt",
];

/**
 * How long a section takes to open (MUI's collapse transition), after which
 * the tour re-measures its target.
 */
const TOUR_SECTION_SETTLE_MS = 400;

/**
 * Value of `expandedSection` when every accordion is collapsed. The panel
 * starts in this state so the session opens with a compact summary of each
 * section instead of one of them unfolded.
 */
const NO_EXPANDED_SECTION = null;

/**
 * Parameter keys each preset-matched section ignores when comparing its draft
 * with a preset recipe. The retriever ignores `top_k`, a slider, so moving it
 * keeps the preset. Chunking ignores no keys, so every parameter must match
 * exactly.
 */
const PRESET_MATCH_IGNORED_KEYS = {
  chunking_model: NO_IGNORED_KEYS,
  retriever_model: RETRIEVER_MATCH_IGNORED_KEYS,
};

/**
 * Whether a draft section is the unfinished reference an advanced dialog leaves
 * when the user clears its selection: an empty component with an object
 * `params`. No preset matches it. Any other malformed section is not cleared,
 * and the preset matcher rejects it.
 *
 * @param {unknown} value - One section of the draft.
 * @returns {boolean} True for a cleared selection.
 */
function isClearedReference(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    value.component === "" &&
    value.params !== null &&
    typeof value.params === "object" &&
    !Array.isArray(value.params)
  );
}

/**
 * Whether two draft values hold the same configuration.
 *
 * A draft value is a property of the draft, so `undefined` is absent: it equals
 * only another absent value, as it would on the wire. Anything else is decided
 * by the configuration contract in `configEquality.js`.
 *
 * @param {unknown} left - A draft, or one section of it.
 * @param {unknown} right - The value to compare it with.
 * @returns {boolean} True when the two hold the same configuration.
 */
function sameDraftValue(left, right) {
  if (left === undefined || right === undefined) return left === right;
  return deepEqual(left, right);
}

/**
 * Return the earlier object while it stays deep-equal to the current value.
 *
 * An effect that depends on the result re-runs only when the configuration
 * really changes, not when an equal object is rebuilt on each render.
 *
 * @param {unknown} value - A configuration value within the contract.
 * @returns {unknown} The stored object while deep-equal to `value`, else `value`.
 */
function useStableConfig(value) {
  const [stable, setStable] = useState(value);
  if (!deepEqual(stable, value)) {
    setStable(value);
    return value;
  }
  return stable;
}

/**
 * Merge the parameters a save returned into the draft the panel keeps.
 *
 * Saving normalizes the payload backend-side -- nested LLM params the user
 * left untouched are written with the RAG defaults, for instance -- so the
 * response, not the request, is what the panel must display afterwards.
 * Only the five RAG sections are taken from it; a key the response omits
 * keeps the draft's current value.
 *
 * `query_transformation` is copied even when it is null: an absent optional
 * stage is a value the endpoint round-trips, not a missing key, so it must be
 * able to clear whatever the draft held.
 *
 * @param {object} current - The current draft.
 * @param {object} [parameters] - The `parameters` returned by the update.
 * @returns {object} The draft to treat as saved.
 */
function mergeSavedParameters(current, parameters) {
  if (!parameters) return current;

  const next = { ...current };
  for (const key of SECTIONS) {
    if (!Object.prototype.hasOwnProperty.call(parameters, key)) continue;
    // The presence check already decided the key is part of the response, so
    // copy the value verbatim: a falsy value is a real value, not "missing".
    next[key] = parameters[key];
  }
  return next;
}

/**
 * The single place a RAG session is configured.
 *
 * Replaces the split between a read-only summary in the centre and an editable
 * params bar on the right: every component appears once, under one name, and is
 * editable here. All labels, preset names and the context budget are resolved
 * by the backend, so this component renders rather than translates.
 *
 * @param {object}   props
 * @param {number}   props.sessionId - The RAG session being configured.
 * @param {object}   [props.indexStatus] - Current indexing state, for the
 *   progress, re-indexing and failure notices.
 * @param {Function} [props.onSaved] - Called after parameters are persisted.
 * @param {Function} [props.onRetryIndexing] - Called to restart a failed index.
 * @param {Function} [props.onSessionRenamed] - Called with the new name.
 * @param {Function} [props.onGeneratorChange] - Called with the generator
 *   selected in the draft, saved or not, so the chat can gate on it.
 * @param {string}   [props.sessionName] - Title shown while the
 *   configuration loads or after it fails to load.
 * @returns {JSX.Element} The configuration panel.
 */
export default function RAGConfigPanel({
  sessionId,
  indexStatus,
  onSaved,
  onRetryIndexing,
  onSessionRenamed,
  onGeneratorChange,
  sessionName,
}) {
  const { t, i18n } = useTranslation(["generative", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const theme = useTheme();

  const [configuration, setConfiguration] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [expandedSection, setExpandedSection] = useState(NO_EXPANDED_SECTION);
  const [promptValid, setPromptValid] = useState(true);

  // While the tour explains a section, that section is the open one, so its
  // contents are on screen when the tooltip points at them. The sections
  // animate open and the tour scrolls to its target before they settle: the
  // section folding above can carry the target out of the panel's view, and
  // on a short screen the tooltip with it. Once the move has settled, the
  // target is scrolled back into view and the layout re-measured.
  const tour = useTourContext();
  const tourStep = tour?.run ? tour.steps[tour.stepIndex] : null;
  const tourSection = tourStep?.section ?? null;
  const tourTarget = tourSection ? tourStep.target : null;
  useEffect(() => {
    if (!tourSection) return undefined;
    setExpandedSection(tourSection);
    const timer = setTimeout(() => {
      document.querySelector(tourTarget)?.scrollIntoView({ block: "nearest" });
      window.dispatchEvent(new Event("resize"));
    }, TOUR_SECTION_SETTLE_MS);
    return () => clearTimeout(timer);
  }, [tourSection, tourTarget]);

  // Editable working copy of the parameters, seeded from the session.
  const [draft, setDraft] = useState(null);
  const [savedDraft, setSavedDraft] = useState(null);
  const [modelAvailable, setModelAvailable] = useState(true);

  const [chunkingPresets, setChunkingPresets] = useState([]);
  const [retrieverPresets, setRetrieverPresets] = useState([]);
  const [retrieverComponents, setRetrieverComponents] = useState([]);
  const [showChunkingAdvanced, setShowChunkingAdvanced] = useState(false);
  const [showRetrieverAdvanced, setShowRetrieverAdvanced] = useState(false);

  const [editingMetadata, setEditingMetadata] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  // Which section's help modal is open, if any.
  const [helpSection, setHelpSection] = useState(null);

  /**
   * Load the session and its resolved configuration into the panel.
   *
   * The chunking and retriever references are preset-matched, so a session
   * without a named reference in either fails the load: the panel does not
   * guess a fallback, and the error names the invalid sections.
   */
  const load = useCallback(async () => {
    if (!sessionId) return;
    // A help modal left open belongs to the section of the session being left.
    setHelpSection(null);
    setLoading(true);
    setLoadFailed(false);
    try {
      const [session, resolved] = await Promise.all([
        getRAGSession(sessionId),
        getSessionConfiguration(sessionId),
      ]);
      const parameters = session.parameters || {};
      const invalidSections = ["chunking_model", "retriever_model"].filter(
        (key) => !isPresetReference(parameters[key]),
      );
      if (invalidSections.length > 0) {
        const names = invalidSections.join(", ");
        throw new Error(`RAG session has no valid reference in: ${names}`);
      }
      const next = {
        chunking_model: parameters.chunking_model,
        // Null, not `{component: ""}`: the stage is optional and its absent
        // form is the null the endpoint expects back.
        query_transformation: parameters.query_transformation ?? null,
        retriever_model: parameters.retriever_model,
        prompt: parameters.prompt || { component: "", params: {} },
        generation_model: parameters.generation_model || {
          component: "",
          params: {},
        },
      };
      setDraft(next);
      setSavedDraft(next);
      setConfiguration(resolved);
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

  // The recipes carry a Top K, so they are asked for the one the draft has:
  // picking a preset after moving the slider must keep the user's choice. A
  // value the slider cannot show is brought into its range, so picking a preset
  // after setting a larger one in the advanced dialog returns to the slider.
  const presetTopK = clampTopK(
    effectiveTopK(draft?.retriever_model) ??
      configuration?.retriever_model?.top_k,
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

  const retrieverModel = useStableConfig(draft?.retriever_model ?? null);
  const [missingRetrieverDownloads, setMissingRetrieverDownloads] = useState(
    [],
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
          if (!cancelled) setMissingRetrieverDownloads(missing);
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

  const dirty = useMemo(
    () => !sameDraftValue(draft, savedDraft),
    [draft, savedDraft],
  );

  // Which sections hold unsaved edits. One Save still sends the whole draft --
  // the endpoint replaces every parameter at once -- but with the sections
  // behind tabs a pending change is otherwise invisible from another tab.
  const dirtySections = useMemo(() => {
    if (!draft || !savedDraft) return [];
    return SECTIONS.filter(
      (key) => !sameDraftValue(draft[key], savedDraft[key]),
    );
  }, [draft, savedDraft]);

  const updateSection = useCallback((key, value) => {
    setDraft((prev) => ({ ...prev, [key]: value }));
  }, []);

  // Identifies the latest Top K change, so a slow answer for an earlier one
  // cannot overwrite a later choice.
  const topKRequestRef = useRef(0);

  const handleSave = async () => {
    if (!dirty || saving) return;
    setSaving(true);
    const requestDraft = draft;
    try {
      const updated = await updateGenerativeSessionParams(
        sessionId,
        requestDraft,
      );
      // Show what was stored rather than what was sent: the endpoint fills in
      // the RAG defaults for untouched nested params, so keeping the request
      // would leave the forms displaying values the backend just replaced.
      const saved = mergeSavedParameters(requestDraft, updated?.parameters);
      // Edits made while the PUT was pending must survive. For sections the
      // user did not touch, adopt the normalized stored value; for the ones
      // they did touch, keep the newer draft and leave it dirty for the next
      // save (which will normalize it in turn). The functional updater reads
      // the latest state atomically, without a ref that can lag a render.
      setDraft((prev) => {
        const next = { ...prev };
        for (const key of SECTIONS) {
          const unchangedWhileSaving = sameDraftValue(
            prev?.[key],
            requestDraft?.[key],
          );
          if (unchangedWhileSaving) next[key] = saved[key];
        }
        return next;
      });
      setSavedDraft(saved);
      const resolved = await getSessionConfiguration(sessionId);
      setConfiguration(resolved);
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

  const fallbackTitleRow = (
    <Box
      sx={{
        p: 4,
        borderBottom: `1px solid ${theme.palette.ui.border}`,
        flexShrink: 0,
        display: "flex",
        alignItems: "center",
        height: 64,
      }}
    >
      <Typography variant="h6" color="text.primary" noWrap>
        {sessionName || t("models:label.sessionConfiguration")}
      </Typography>
    </Box>
  );

  if (loading) {
    return (
      <SideBar>
        {fallbackTitleRow}
        <Box
          sx={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            p: 4,
          }}
        >
          <CircularProgress
            size={32}
            aria-label={t("generative:rag.common.loading")}
          />
        </Box>
      </SideBar>
    );
  }

  // A failed load used to leave the spinner up forever: `configuration` stayed
  // null and the guard below never let the panel through. Offer the one action
  // that can still help instead of a permanent loading state.
  if (loadFailed || !configuration || !draft) {
    return (
      <SideBar>
        {fallbackTitleRow}
        <Box sx={{ flex: 1, p: 4 }}>
          <Alert
            severity="error"
            action={
              <Button size="small" color="inherit" onClick={load}>
                {t("generative:rag.index.retryIndexing")}
              </Button>
            }
          >
            {t("generative:rag.paramsPanel.failedToLoad")}
          </Alert>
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

  /**
   * The preset recipe the unsaved draft currently matches, if any.
   *
   * Clicking a chip applies that recipe verbatim, so comparing the draft with
   * the recipe, after dropping the section's ignored keys, keeps the panel in
   * step with the draft without waiting for a save round-trip.
   *
   * A cleared selection (an empty component left by an advanced dialog) is an
   * unfinished draft, not a malformed one: no preset matches it, so it yields
   * null. Any other malformed reference reaches the matcher, which throws.
   *
   * @param {string} key - The configuration section key.
   * @param {Array} presets - The preset recipes for that section.
   * @returns {object|null} The matching recipe, or null for a custom config.
   * @throws {Error} When the section has no preset match rule.
   */
  const matchedPreset = (key, presets) => {
    const ignoredKeys = PRESET_MATCH_IGNORED_KEYS[key];
    if (!ignoredKeys) {
      throw new Error(`No preset match rule for section "${key}"`);
    }
    if (isClearedReference(draft[key])) return null;
    return findMatchingPreset(draft[key], presets, ignoredKeys);
  };

  /**
   * Which preset key is active for a section.
   * @param {string} key - The configuration section key.
   * @param {Array} presets - The preset recipes for that section.
   * @returns {string|null} The active preset key, or null for a custom config.
   */
  const activePresetKey = (key, presets) => {
    const match = matchedPreset(key, presets);
    if (match) return match.key;
    return dirty ? null : configuration[key].preset_key;
  };

  /**
   * Whether a section holds a configuration set in its advanced dialog: one
   * that matches none of the presets. Nothing is claimed until the presets have
   * loaded, nor for the unfinished draft an advanced dialog leaves when its
   * selection is cleared.
   *
   * @param {string} key - The configuration section key.
   * @param {Array} presets - The preset recipes for that section.
   * @returns {boolean} True when the card announcing it should show.
   */
  const hasAdvancedConfiguration = (key, presets) =>
    presets.length > 0 &&
    !isClearedReference(draft[key]) &&
    activePresetKey(key, presets) === null;

  /**
   * Apply a Top K chosen on the slider to the retriever.
   *
   * A preset's recipe is asked of the backend for the new value, because only
   * it knows how a composite retriever splits the total between its children.
   * An advanced configuration that carries its own `top_k` is edited in place.
   *
   * @param {number} nextTopK - The Top K the user settled on.
   */
  const handleTopKCommit = (nextTopK) => {
    const ref = draft.retriever_model;
    const preset = matchedPreset("retriever_model", retrieverPresets);
    if (!preset) {
      if (!hasOwnTopK(ref)) {
        throw new Error(
          "The retriever has no top_k of its own to set; the slider must not be shown for it.",
        );
      }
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
        if (!recipe) {
          throw new Error(
            `The backend returned no "${preset.key}" retriever preset.`,
          );
        }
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

  /**
   * Translated display name of a retriever component.
   * @param {string|undefined} component - The retriever component name.
   * @returns {string|null} The display name, the raw name as fallback, or null.
   */
  const retrieverDisplayName = (component) => {
    if (!component) return null;
    if (component === configuration.retriever_model?.component) {
      return configuration.retriever_model.display_name || component;
    }
    const found = retrieverComponents.find((item) => item.name === component);
    const displayName = found?.display_name;
    if (!displayName) return component;
    if (typeof displayName === "string") return displayName;
    return displayName[i18n.language] || displayName.en || component;
  };

  /**
   * One-line description of a section, shown while it is collapsed.
   *
   * Prefers the preset the *draft* matches so an unsaved change is reflected
   * right away; falls back to the backend's resolved answer otherwise.
   *
   * @param {string} key - The configuration section key.
   * @returns {string} The summary line.
   */
  const sectionSummary = (key) => {
    const section = configuration[key];
    if (!section) return "";

    if (key === "chunking_model") {
      const preset = matchedPreset(key, chunkingPresets);
      if (preset) {
        return [preset.display_name, preset.description]
          .filter(Boolean)
          .join(", ");
      }
      return [section.preset_display_name, section.summary]
        .filter(Boolean)
        .join(", ");
    }

    if (key === "retriever_model") {
      const ref = draft.retriever_model;
      const unchanged = sameDraftValue(ref, savedDraft?.retriever_model);
      const preset = matchedPreset(key, retrieverPresets);
      const presetLabel =
        preset?.display_name ||
        (unchanged ? section.preset_display_name : null);
      const retrieverLabel = retrieverDisplayName(ref?.component);
      const topK = effectiveTopK(ref) ?? section.top_k;
      return [
        presetLabel,
        retrieverLabel !== presetLabel ? retrieverLabel : null,
        topK ? t("generative:rag.config.chunkCount", { count: topK }) : null,
      ]
        .filter(Boolean)
        .join(", ");
    }

    if (key === "query_transformation") {
      if (!draft.query_transformation) {
        return t("generative:rag.config.queryTransformation.off");
      }
      return section.display_name || "";
    }

    return section.display_name || "";
  };

  const sectionBody = (key) => {
    if (key === "chunking_model") {
      return (
        <Stack spacing={1.5}>
          <PresetCardList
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
          <Button
            variant="outlined"
            size="small"
            fullWidth
            onClick={() => setShowChunkingAdvanced(true)}
          >
            {t("generative:rag.config.advanced")}
          </Button>
          <ChunkingAdvancedModal
            open={showChunkingAdvanced}
            onClose={() => setShowChunkingAdvanced(false)}
            chunkingModel={draft.chunking_model}
            setChunkingModel={(value) => updateSection("chunking_model", value)}
          />
        </Stack>
      );
    }

    if (key === "retriever_model") {
      const retrieverTopK = effectiveTopK(draft.retriever_model);
      return (
        <Stack spacing={1.5}>
          <Box data-tour="rag-retrieval-presets">
            <PresetCardList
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
            <Alert severity="warning" sx={{ py: 0.5 }}>
              {retrieverDownloadMessage}
            </Alert>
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
          <Button
            data-tour="rag-retrieval-advanced"
            variant="outlined"
            size="small"
            fullWidth
            onClick={() => setShowRetrieverAdvanced(true)}
          >
            {t("generative:rag.config.advanced")}
          </Button>
          <RetrieverAdvancedModal
            open={showRetrieverAdvanced}
            onClose={() => setShowRetrieverAdvanced(false)}
            selectedParadigm={null}
            allParadigms={retrieverComponents}
            retrieverModel={draft.retriever_model}
            setRetrieverModel={(value) =>
              updateSection("retriever_model", value)
            }
            downloadMessage={retrieverDownloadMessage}
          />
        </Stack>
      );
    }

    if (key === "query_transformation") {
      return (
        <QueryTransformationPicker
          value={draft.query_transformation}
          onChange={(value) => updateSection("query_transformation", value)}
          section={configuration.query_transformation}
        />
      );
    }

    if (key === "prompt") {
      return (
        <PromptEditor
          promptModel={draft.prompt}
          setPromptModel={(value) => updateSection("prompt", value)}
          onValidityChange={setPromptValid}
        />
      );
    }

    return (
      <GeneratorPicker
        generatorModel={draft.generation_model}
        setGeneratorModel={(value) => updateSection("generation_model", value)}
        onAvailabilityChange={setModelAvailable}
      />
    );
  };

  const indexNotices = [];
  if (indexStatus?.status === "indexing") {
    indexNotices.push(
      <Alert key="indexing" severity="info" sx={{ py: 0.5 }}>
        {indexStatus.message}
        <LinearProgress
          variant={
            typeof indexStatus.job?.progress === "number"
              ? "determinate"
              : "indeterminate"
          }
          value={indexStatus.job?.progress ?? 0}
          sx={{ mt: 0.75, height: 4, borderRadius: 2 }}
        />
      </Alert>,
    );
  }
  if (indexStatus?.status === "stale") {
    indexNotices.push(
      <Alert key="stale" severity="warning" sx={{ py: 0.5 }}>
        {indexStatus.message}
      </Alert>,
    );
  }
  if (
    ["error", "killed"].includes(indexStatus?.job?.status) &&
    indexStatus?.status !== "indexing"
  ) {
    indexNotices.push(
      <Alert
        key="failed"
        severity="error"
        sx={{ py: 0.5 }}
        action={
          onRetryIndexing && (
            <Button
              size="small"
              color="inherit"
              onClick={() => onRetryIndexing()}
            >
              {t("generative:rag.index.retryIndexing")}
            </Button>
          )
        }
      >
        {stripFolders(indexStatus.job.error) ||
          t("generative:rag.index.indexFailed")}
      </Alert>,
    );
  }
  if (
    indexStatus?.job?.status === "cancelled" &&
    ["not_indexed", "stale"].includes(indexStatus?.status)
  ) {
    indexNotices.push(
      <Alert
        key="cancelled"
        severity="warning"
        sx={{ py: 0.5 }}
        action={
          onRetryIndexing && (
            <Button
              size="small"
              color="inherit"
              onClick={() => onRetryIndexing()}
            >
              {t("generative:rag.index.retryIndexing")}
            </Button>
          )
        }
      >
        {t("generative:rag.index.indexCancelled")}
      </Alert>,
    );
  }

  return (
    <SideBar>
      <Box
        sx={{
          px: 4,
          borderBottom: `1px solid ${theme.palette.ui.border}`,
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          gap: 1,
          height: 64,
        }}
      >
        <Typography
          variant="h6"
          color="text.primary"
          noWrap
          sx={{ flex: 1, minWidth: 0 }}
        >
          {name}
        </Typography>
        <Tooltip title={t("generative:rag.summary.edit")}>
          <IconButton
            size="small"
            onClick={() => setEditingMetadata((open) => !open)}
            aria-label={t("generative:rag.summary.edit")}
            color={editingMetadata ? "primary" : "default"}
          >
            <EditIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>

      <Collapse in={editingMetadata} unmountOnExit sx={{ flexShrink: 0 }}>
        <Stack
          spacing={2}
          sx={{
            p: 4,
            borderBottom: `1px solid ${theme.palette.ui.border}`,
          }}
        >
          <TextField
            autoFocus
            size="small"
            label={t("generative:rag.summary.sessionName")}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <TextField
            size="small"
            multiline
            rows={2}
            label={t("generative:rag.summary.sessionDescription")}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
          <Stack direction="row" spacing={1} justifyContent="flex-end">
            <Button size="small" onClick={() => setEditingMetadata(false)}>
              {t("generative:rag.summary.cancel")}
            </Button>
            <Button
              size="small"
              variant="contained"
              onClick={handleSaveMetadata}
            >
              {t("generative:rag.summary.save")}
            </Button>
          </Stack>
        </Stack>
      </Collapse>

      {indexNotices.length > 0 && (
        <Stack spacing={1} sx={{ px: 4, pt: 3, flexShrink: 0 }}>
          {indexNotices}
        </Stack>
      )}

      <Box
        sx={{
          flex: 1,
          overflowY: "auto",
          overscrollBehavior: "contain",
          minHeight: 0,
        }}
      >
        {SECTIONS.map((key) => {
          const section = configuration[key];
          const invalid = key === "prompt" && !promptValid;
          return (
            <Accordion
              key={key}
              expanded={expandedSection === key}
              onChange={(_event, open) =>
                setExpandedSection(open ? key : NO_EXPANDED_SECTION)
              }
              disableGutters
              square
              elevation={0}
              sx={{
                bgcolor: "transparent",
                borderBottom: `1px solid ${theme.palette.ui.border}`,
                "&::before": { display: "none" },
              }}
            >
              <Box sx={{ display: "flex", alignItems: "center" }}>
                <AccordionSummary
                  data-tour={`rag-section-${key}`}
                  expandIcon={
                    <ExpandMoreIcon sx={{ color: "text.secondary" }} />
                  }
                  sx={{
                    flex: 1,
                    minWidth: 0,
                    pl: 4,
                    pr: 0,
                    "& .MuiAccordionSummary-content": { my: 2, minWidth: 0 },
                  }}
                >
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Stack direction="row" alignItems="center" spacing={1}>
                      <Typography
                        id={`rag-section-title-${key}`}
                        variant="subtitle2"
                        color={invalid ? "error.main" : "text.primary"}
                        sx={{ fontWeight: 600 }}
                      >
                        {section.section_name}
                      </Typography>
                      {dirtySections.includes(key) && (
                        <FiberManualRecordIcon
                          sx={{ fontSize: 8 }}
                          color="warning"
                        />
                      )}
                    </Stack>
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      noWrap
                      sx={{ display: "block" }}
                    >
                      {sectionSummary(key)}
                    </Typography>
                  </Box>
                </AccordionSummary>
                <Tooltip
                  title={t("generative:rag.help.title", {
                    section: section.section_name,
                  })}
                >
                  <IconButton
                    size="small"
                    aria-label={t("generative:rag.help.button")}
                    aria-describedby={`rag-section-title-${key}`}
                    onClick={() => setHelpSection(key)}
                    sx={{
                      ml: 1,
                      mr: 4,
                      color: "text.secondary",
                      flexShrink: 0,
                    }}
                  >
                    <HelpOutlineIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              </Box>
              <AccordionDetails sx={{ px: 4, pt: 0, pb: 4 }}>
                {section.description && (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mb: 3 }}
                  >
                    {section.description}
                  </Typography>
                )}
                {sectionBody(key)}
              </AccordionDetails>
            </Accordion>
          );
        })}
      </Box>

      <RAGSectionHelpDialog
        open={Boolean(helpSection)}
        onClose={() => setHelpSection(null)}
        sectionKey={helpSection}
        section={helpSection ? configuration[helpSection] : null}
        dirty={helpSection ? dirtySections.includes(helpSection) : false}
      />

      <Box
        sx={{
          flexShrink: 0,
          px: 4,
          py: 3,
          borderTop: `1px solid ${theme.palette.ui.border}`,
          bgcolor: "background.box",
        }}
      >
        <Stack
          direction="row"
          alignItems="baseline"
          justifyContent="space-between"
          spacing={1}
        >
          <Typography
            variant="sectionLabel"
            component="div"
            color="text.secondary"
          >
            {t("generative:rag.config.contextBudget")}
          </Typography>
          <Typography
            variant="caption"
            color={budget.is_valid ? "text.secondary" : "error.main"}
          >
            {budgetUsed}%
          </Typography>
        </Stack>
        <LinearProgress
          variant="determinate"
          value={budgetUsed}
          color={budget.is_valid ? "primary" : "error"}
          sx={{ mt: 1, borderRadius: 1, height: 6 }}
        />
        <Typography
          variant="caption"
          color="text.secondary"
          sx={{ display: "block", mt: 1 }}
        >
          {t("generative:validation.contextSpace", {
            availableChars: budget.available.toLocaleString(),
          })}
        </Typography>
        {!budget.is_valid && (
          <Alert severity="error" sx={{ mt: 2, py: 0.5 }}>
            {t("generative:validation.insufficientContextDescription")}
          </Alert>
        )}

        {dirtySections.some((key) => key !== expandedSection) && (
          <Typography
            variant="caption"
            color="warning.main"
            sx={{ display: "block", mt: 2 }}
          >
            {t("generative:rag.config.unsavedIn", {
              sections: dirtySections
                .map((key) => configuration[key].section_name)
                .join(", "),
            })}
          </Typography>
        )}

        <Stack
          direction="row"
          spacing={1}
          justifyContent="flex-end"
          sx={{ mt: 3 }}
        >
          <Button onClick={handleDiscard} disabled={!dirty}>
            {t("generative:rag.config.discard")}
          </Button>
          <Button
            variant="contained"
            onClick={handleSave}
            loading={saving}
            disabled={
              !dirty ||
              saving ||
              !modelAvailable ||
              !promptValid ||
              missingRetrieverDownloads.length > 0
            }
          >
            {t("generative:rag.paramsPanel.save")}
          </Button>
        </Stack>
      </Box>
    </SideBar>
  );
}

RAGConfigPanel.propTypes = {
  sessionId: PropTypes.oneOfType([PropTypes.number, PropTypes.string])
    .isRequired,
  indexStatus: PropTypes.object,
  onSaved: PropTypes.func,
  onRetryIndexing: PropTypes.func,
  onSessionRenamed: PropTypes.func,
  onGeneratorChange: PropTypes.func,
  sessionName: PropTypes.string,
};
