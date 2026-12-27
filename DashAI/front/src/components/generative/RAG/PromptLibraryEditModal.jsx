import { useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  CircularProgress,
  Stack,
  TextField,
  Typography,
  useTheme,
} from "@mui/material";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import PromptEditor from "./PromptEditor";
import { getRAGPrompt, updateRAGPrompt } from "../../../api/rag";
import { getApiErrorMessage } from "../../../utils/apiError";
import {
  PROMPT_TEMPLATE_PARAM,
  PROMPT_TEMPLATES_PARAM,
  resolveStoredPromptTemplate,
  storedPromptShape,
  storedPromptTemplates,
} from "./promptSchema";
import RAGAdvancedDialog from "../../shared/RAGAdvancedDialog";
import DashButton from "../../shared/DashButton";
import Callout from "../../shared/Callout";
import LoadingText from "../../shared/LoadingText";
import { TagChip } from "../../shared/TagChip";

/**
 * The template the editor starts from.
 *
 * The editor writes one language of a map, so it must show exactly that
 * variant, including when it is still empty: resolving with the display
 * precedence would put another language's text into the field and save it over
 * the variant being edited.
 *
 * @param {object} parameters - The prompt's stored parameters.
 * @param {{usesTemplates: boolean, language: string|null}} shape - Its shape.
 * @returns {string} The template text to edit, or an empty string.
 */
function editableTemplate(parameters, shape) {
  if (!shape.usesTemplates) return resolveStoredPromptTemplate(parameters);
  return storedPromptTemplates(parameters)[shape.language] ?? "";
}

/**
 * Edits a library prompt in place. The component (class_name) is fixed: the
 * API can only edit the row it owns, so switching class would silently create
 * a different prompt. The template body reuses the session editor.
 *
 * @param {object} props
 * @param {boolean} props.open - Whether the dialog is visible.
 * @param {Function} props.onClose - Closes the dialog.
 * @param {number|null} props.promptId - The library prompt to edit.
 * @param {Function} [props.onSaved] - Called with the prompt id after saving.
 * @returns {JSX.Element} The edit dialog.
 */
export default function PromptLibraryEditModal({
  open,
  onClose,
  promptId,
  onSaved,
  componentLabels = {},
}) {
  const { t } = useTranslation(["generative", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const theme = useTheme();
  const [loading, setLoading] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [loadVersion, setLoadVersion] = useState(0);
  const [name, setName] = useState("");
  const [prompt, setPrompt] = useState(null);
  const [shape, setShape] = useState({
    usesTemplates: false,
    language: null,
  });
  const [promptModel, setPromptModel] = useState(null);
  const [valid, setValid] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || promptId == null) return undefined;
    let cancelled = false;
    setLoading(true);
    setLoadFailed(false);
    setSaving(false);
    setName("");
    setPrompt(null);
    setShape({ usesTemplates: false, language: null });
    setPromptModel(null);
    setValid(false);

    getRAGPrompt(promptId)
      .then((loaded) => {
        if (cancelled) return;
        const loadedShape = storedPromptShape(loaded.parameters);
        setPrompt(loaded);
        setName(loaded.name ?? "");
        setShape(loadedShape);
        setPromptModel({
          component: loaded.class_name,
          params: {
            [PROMPT_TEMPLATE_PARAM]: editableTemplate(
              loaded.parameters,
              loadedShape,
            ),
          },
        });
      })
      .catch((error) => {
        console.error("Failed to load prompt:", error);
        if (cancelled) return;
        setLoadFailed(true);
        enqueueSnackbar(
          getApiErrorMessage(
            error,
            t("generative:rag.prompt.library.loadError"),
          ),
          { variant: "error" },
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [open, promptId, loadVersion, enqueueSnackbar, t]);

  const componentName = prompt?.class_name ?? "";

  const componentLabel = componentLabels[componentName] || componentName;

  const typeChip = useMemo(() => {
    if (!prompt?.prompt_type) return null;
    return t(`generative:rag.prompt.library.types.${prompt.prompt_type}`, {
      defaultValue: prompt.prompt_type,
    });
  }, [prompt, t]);

  const subtypeChip = useMemo(() => {
    if (!prompt?.prompt_subtype) return null;
    return t(
      `generative:rag.prompt.library.subtypes.${prompt.prompt_subtype}`,
      { defaultValue: prompt.prompt_subtype },
    );
  }, [prompt, t]);

  const languageLabel = useMemo(() => {
    if (!shape.usesTemplates || !shape.language) return null;
    return t(`generative:rag.prompt.languages.${shape.language}`, {
      defaultValue: shape.language,
    });
  }, [shape, t]);

  const template = promptModel?.params?.template ?? "";
  const canSave = Boolean(
    prompt && name.trim() && template.trim() && valid && !saving && !loading,
  );

  /**
   * The parameters to send, in the shape the prompt already stores.
   *
   * Sending a bare `{template}` to a multi-language prompt would replace the
   * map and drop every other language, so a map is rebuilt with only the
   * edited language replaced.
   *
   * @returns {object} The parameters for the PATCH request.
   */
  const parametersToSave = () => {
    if (!shape.usesTemplates) return { [PROMPT_TEMPLATE_PARAM]: template };
    const stored = prompt?.parameters ?? {};
    const storedTemplates = storedPromptTemplates(stored);
    const rest = { ...stored };
    delete rest[PROMPT_TEMPLATE_PARAM];
    delete rest[PROMPT_TEMPLATES_PARAM];
    return {
      ...rest,
      [PROMPT_TEMPLATES_PARAM]: {
        ...storedTemplates,
        [shape.language]: template,
      },
    };
  };

  const handleSave = async () => {
    if (!canSave || promptId == null) return;
    setSaving(true);
    try {
      await updateRAGPrompt(promptId, {
        name: name.trim(),
        parameters: parametersToSave(),
      });
      enqueueSnackbar(t("generative:rag.prompt.library.saved"), {
        variant: "success",
      });
      await onSaved?.(promptId);
      onClose();
    } catch (error) {
      console.error("Failed to update prompt:", error);
      enqueueSnackbar(
        getApiErrorMessage(
          error,
          t("generative:rag.prompt.library.createError"),
        ),
        { variant: "error" },
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <RAGAdvancedDialog
      open={open}
      onClose={onClose}
      title={t("generative:rag.prompt.library.editTitle")}
      subtitle={t("generative:rag.prompt.library.editSubtitle")}
      minHeight={0}
      actions={
        <>
          <DashButton tone="text" onClick={onClose}>
            {t("common:cancel")}
          </DashButton>
          <DashButton
            tone="primary"
            onClick={handleSave}
            disabled={!canSave}
            loading={saving}
          >
            {t("generative:rag.prompt.library.save")}
          </DashButton>
        </>
      }
    >
      {loading ? (
        <Stack
          role="status"
          spacing={2}
          alignItems="center"
          sx={{ py: 6, color: "text.secondary" }}
        >
          <CircularProgress size={22} />
          <Typography variant="subtitle2">
            <LoadingText>{t("common:loading")}</LoadingText>
          </Typography>
        </Stack>
      ) : loadFailed ? (
        <Callout
          tone={theme.palette.error.main}
          Icon={ErrorOutlineIcon}
          title={t("generative:rag.prompt.library.loadError")}
        >
          <DashButton
            tone="text"
            onClick={() => setLoadVersion((version) => version + 1)}
            sx={{ mt: 1.5 }}
          >
            {t("generative:rag.prompt.library.retry")}
          </DashButton>
        </Callout>
      ) : (
        <>
          <TextField
            autoFocus
            fullWidth
            required
            label={t("generative:rag.prompt.library.name")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            sx={{ mb: 2 }}
          />
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 1.5,
              mb: 2,
            }}
          >
            {typeChip && <TagChip label={typeChip} />}
            {subtypeChip && <TagChip label={subtypeChip} />}
            {componentLabel && (
              <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
                {componentLabel}
              </Typography>
            )}
          </Box>
          {languageLabel && (
            <Typography
              variant="subtitle2"
              display="block"
              sx={{ color: "text.secondary", mb: 2 }}
            >
              {t("generative:rag.prompt.library.editLanguage", {
                language: languageLabel,
              })}
            </Typography>
          )}
          {promptModel && (
            <PromptEditor
              componentName={componentName}
              promptModel={promptModel}
              setPromptModel={setPromptModel}
              onValidityChange={setValid}
              showSeeding={false}
            />
          )}
        </>
      )}
    </RAGAdvancedDialog>
  );
}

PromptLibraryEditModal.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  promptId: PropTypes.number,
  onSaved: PropTypes.func,
  componentLabels: PropTypes.objectOf(PropTypes.string),
};
