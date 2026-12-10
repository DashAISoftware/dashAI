import {
  useEffect,
  type ChangeEvent,
  type KeyboardEvent,
  type MutableRefObject,
} from "react";
import {
  Box,
  CircularProgress,
  IconButton,
  InputBase,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import SendRoundedIcon from "@mui/icons-material/SendRounded";
import StopRoundedIcon from "@mui/icons-material/StopRounded";
import { useTranslation } from "react-i18next";
import DashButton from "../shared/DashButton";
import {
  MEDIA_KINDS as MEDIA_KINDS_JS,
  MEDIA_ORDER as MEDIA_ORDER_JS,
  parseCardinality as parseCardinalityJs,
} from "./mediaInput/constants";
import AttachMenu, {
  type Cardinality,
  type InputsCardinality,
} from "./mediaInput/AttachMenu";
import AttachmentList from "./mediaInput/AttachmentList";
import { useMediaFiles as useMediaFilesJs } from "./mediaInput/useMediaFiles";
import { useTourContext as useTourContextJs } from "../tour/TourProvider";

type Payload = Array<File | string>;

interface Draft {
  text: string;
  filesByKind: Record<string, File[]>;
}

interface MediaFiles {
  text: string;
  setText: (value: string) => void;
  filesByKind: Record<string, File[] | undefined>;
  previewsByKind: Record<string, string[] | undefined>;
  fileInputRefs: MutableRefObject<Record<string, HTMLInputElement | null>>;
  wantsText: boolean;
  activeKinds: string[];
  hasAnyMedia: boolean;
  handleFileChange: (
    kind: string,
  ) => (event: ChangeEvent<HTMLInputElement>) => void;
  removeFile: (kind: string, index: number) => void;
  requirementsMet: boolean;
  reset: () => void;
  snapshot: () => Draft;
  restore: (draft: Draft) => void;
  collectPayload: () => Payload;
}

interface TourSlice {
  run?: boolean;
  steps?: { target?: string }[];
  stepIndex?: number;
  nextStep: () => void;
}

const useMediaFiles = useMediaFilesJs as unknown as (
  cardinality: InputsCardinality,
) => MediaFiles;
const useTourContext = useTourContextJs as unknown as () => TourSlice | null;
const MEDIA_KINDS = MEDIA_KINDS_JS as unknown as Record<
  string,
  { accept: string }
>;
const MEDIA_ORDER = MEDIA_ORDER_JS as unknown as string[];
const parseCardinality = parseCardinalityJs as unknown as (
  value: Cardinality,
) => { min: number; max: number };

interface MediaInputProps {
  onSendMessage: (payload: Payload) => Promise<unknown> | unknown;
  isLoading?: boolean;
  inputsCardinality?: InputsCardinality;
  canStop?: boolean;
  stopping?: boolean;
  onStop?: () => void;
}

export function MediaInput({
  onSendMessage,
  isLoading = false,
  inputsCardinality = { str: 1 },
  canStop = false,
  stopping = false,
  onStop,
}: MediaInputProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "common"]);
  const tourContext = useTourContext();
  const {
    text,
    setText,
    filesByKind,
    previewsByKind,
    fileInputRefs,
    wantsText,
    activeKinds,
    hasAnyMedia,
    handleFileChange,
    removeFile,
    requirementsMet,
    reset,
    snapshot,
    restore,
    collectPayload,
  } = useMediaFiles(inputsCardinality);
  const canSend = !isLoading && requirementsMet;
  const { radius, motion } = theme.layout;
  const primary = theme.palette.primary.main;

  const pickKind = (kind: string) => fileInputRefs.current[kind]?.click();

  const handleSend = () => {
    if (!canSend) return;
    const draft = snapshot();
    Promise.resolve(onSendMessage(collectPayload())).catch(() =>
      restore(draft),
    );
    reset();
    const currentTarget =
      tourContext?.steps?.[tourContext?.stepIndex ?? -1]?.target;
    if (tourContext?.run && currentTarget === '[data-tour="chat-input"]') {
      tourContext.nextStep();
    }
  };

  useEffect(() => {
    if (wantsText || isLoading) return undefined;
    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Enter" || event.shiftKey) return;
      const tag = (event.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") return;
      event.preventDefault();
      handleSend();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  const onTextKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  };

  return (
    <Box
      data-tour="chat-input"
      sx={{
        width: "100%",
        flexShrink: 0,
        display: "flex",
        flexDirection: "column",
        borderRadius: `${radius.surface}px`,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        bgcolor: isLoading ? "background.box" : "background.paper",
        transition: `border-color ${motion.base} ${motion.easing}, box-shadow ${motion.base} ${motion.easing}`,
        "&:focus-within": {
          borderColor: alpha(primary, 0.7),
          boxShadow: `0 0 0 3px ${alpha(primary, 0.14)}`,
        },
      }}
    >
      <AttachmentList
        activeKinds={activeKinds}
        filesByKind={filesByKind}
        previewsByKind={previewsByKind}
        onRemove={removeFile}
      />

      {wantsText ? (
        <InputBase
          multiline
          minRows={2}
          maxRows={8}
          value={text}
          disabled={isLoading}
          placeholder={t("generative:label.typeYourMessage")}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onTextKeyDown}
          inputProps={{ "aria-label": t("generative:label.typeYourMessage") }}
          sx={{
            px: 4,
            pt: 3,
            fontSize: 14.5,
            lineHeight: 1.55,
            "& textarea": { resize: "none" },
          }}
        />
      ) : (
        <Typography
          sx={{ px: 4, pt: 3.5, pb: 1, fontSize: 14, color: "text.secondary" }}
        >
          {hasAnyMedia
            ? t("generative:label.attachMediaToContinue")
            : t("generative:label.noInputAvailable")}
        </Typography>
      )}

      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1.5,
          px: 2.5,
          pt: 1.5,
          pb: 2.5,
        }}
      >
        <AttachMenu
          disabled={isLoading}
          inputsCardinality={inputsCardinality}
          filesByKind={filesByKind}
          onPick={pickKind}
        />
        <Box sx={{ flex: 1 }} />
        {canStop && onStop && (
          <DashButton
            startIcon={
              stopping ? (
                <CircularProgress size={14} color="inherit" />
              ) : (
                <StopRoundedIcon />
              )
            }
            disabled={stopping}
            aria-busy={stopping || undefined}
            onClick={onStop}
          >
            {t("generative:button.stopReply")}
          </DashButton>
        )}
        <Tooltip title={t("common:send")}>
          <span>
            <IconButton
              aria-label={t("common:send")}
              onClick={handleSend}
              disabled={!canSend}
              sx={{
                width: 34,
                height: 34,
                borderRadius: `${radius.control}px`,
                bgcolor: "primary.main",
                color: "primary.contrastText",
                "& svg": { fontSize: 18 },
                "&:hover": { bgcolor: "secondary.main" },
                "&.Mui-disabled":
                  theme.palette.mode === "dark"
                    ? {
                        bgcolor: "action.disabledBackground",
                        color: "action.disabled",
                      }
                    : {
                        bgcolor: alpha(primary, 0.35),
                        color: "primary.contrastText",
                      },
                "&.Mui-focusVisible": {
                  outline: `2px solid ${primary}`,
                  outlineOffset: 2,
                },
              }}
            >
              <SendRoundedIcon />
            </IconButton>
          </span>
        </Tooltip>
      </Box>

      {MEDIA_ORDER.map((kind) => {
        const { max } = parseCardinality(inputsCardinality[kind]);
        return (
          <Box
            key={`file-input-${kind}`}
            component="input"
            type="file"
            accept={MEDIA_KINDS[kind].accept}
            multiple={max > 1}
            onChange={handleFileChange(kind)}
            disabled={isLoading}
            sx={{ display: "none" }}
            ref={(element: HTMLInputElement | null) => {
              fileInputRefs.current[kind] = element;
            }}
          />
        );
      })}
    </Box>
  );
}
