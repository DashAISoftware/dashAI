import {
  forwardRef,
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentType,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { useTranslation } from "react-i18next";
import { Box, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import AccountTreeOutlinedIcon from "@mui/icons-material/AccountTreeOutlined";
import ViewListOutlinedIcon from "@mui/icons-material/ViewListOutlined";
import TraceChunksPanel from "./RAG/TraceChunksPanel";
import { filterRenderableEntries, referenceGroupKey } from "./RAG/traceUtils";
import { TRACE_VIEW_CHUNKS, TRACE_VIEW_PIPELINE } from "../../constants/rag";
import SubtitleMark from "../shared/logo/SubtitleMark";
import {
  SEGMENTED_TRACK_SPACING,
  segmentSx,
  segmentedTrackSx,
} from "../../styles/segmentedTrack";

type References = Record<string, unknown> | null | undefined;
type TraceView = typeof TRACE_VIEW_CHUNKS | typeof TRACE_VIEW_PIPELINE;

interface SourcesDisplayProps {
  references?: References;
  trace?: unknown[] | null;
  userMessage?: string;
  sessionId?: number | string;
}

const countDocuments = (references: References) => {
  if (!references) return 0;
  const keys = new Set(
    Object.entries(references)
      .filter(([, info]) => info && typeof info === "object")
      .map(([ref, info]) => referenceGroupKey(ref, info as object)),
  );
  return keys.size;
};

interface ViewToggleProps {
  active: boolean;
  unavailable?: boolean;
  Icon: ComponentType<SvgIconProps>;
  controls?: string;
  describedBy?: string;
  onClick: () => void;
  children: ReactNode;
}

const ViewToggle = forwardRef<HTMLButtonElement, ViewToggleProps>(
  function ViewToggle(
    {
      active,
      unavailable = false,
      Icon,
      controls,
      describedBy,
      onClick,
      children,
    },
    ref,
  ) {
    const theme = useTheme();
    return (
      <Box
        ref={ref}
        component="button"
        type="button"
        aria-expanded={active}
        aria-controls={active ? controls : undefined}
        aria-disabled={unavailable || undefined}
        aria-describedby={describedBy}
        onClick={onClick}
        sx={{
          ...segmentSx(theme, active),
          display: "inline-flex",
          alignItems: "center",
          gap: 1,
          height: 26,
          px: 2,
          border: 0,
          fontFamily: theme.typography.fontFamily,
          whiteSpace: "nowrap",
          cursor: unavailable ? "not-allowed" : "pointer",
          transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}, color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
          ...(unavailable ? { color: "text.disabled" } : {}),
          "& svg": { fontSize: 15 },
          "&:focus-visible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 2,
          },
        }}
      >
        <Icon />
        {children}
      </Box>
    );
  },
);

export default function SourcesDisplay({
  references,
  trace,
  userMessage,
  sessionId,
}: SourcesDisplayProps) {
  const { t } = useTranslation("generative");
  const theme = useTheme();
  const [activeView, setActiveView] = useState<TraceView | null>(null);
  const detailsId = useId();
  const pipelineHintId = useId();
  const chunksButtonRef = useRef<HTMLButtonElement | null>(null);
  const pipelineButtonRef = useRef<HTMLButtonElement | null>(null);
  const lastActiveViewRef = useRef<TraceView | null>(null);
  const documentCount = countDocuments(references);
  const hasPipeline = filterRenderableEntries(trace).length > 0;
  const pipelineActive = activeView === TRACE_VIEW_PIPELINE && hasPipeline;
  const chunksActive = activeView !== null && !pipelineActive;
  const pipelineHint = hasPipeline
    ? undefined
    : t("sourcesDisplay.noPipelineTrace");

  const handleToggle = (view: TraceView) => {
    if (view === TRACE_VIEW_PIPELINE && !hasPipeline) return;
    if (view === TRACE_VIEW_PIPELINE ? pipelineActive : chunksActive) {
      setActiveView(null);
      return;
    }
    setActiveView(view);
  };

  useEffect(() => {
    if (activeView) {
      lastActiveViewRef.current = pipelineActive
        ? TRACE_VIEW_PIPELINE
        : TRACE_VIEW_CHUNKS;
      return;
    }
    const lastActiveView = lastActiveViewRef.current;
    if (!lastActiveView) return;
    lastActiveViewRef.current = null;
    const button =
      lastActiveView === TRACE_VIEW_PIPELINE
        ? pipelineButtonRef.current
        : chunksButtonRef.current;
    button?.focus();
  }, [activeView, pipelineActive]);

  useEffect(() => {
    if (activeView === TRACE_VIEW_PIPELINE && !hasPipeline) {
      setActiveView(TRACE_VIEW_CHUNKS);
      chunksButtonRef.current?.focus();
    }
  }, [activeView, hasPipeline]);

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!activeView || event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    setActiveView(null);
  };

  return (
    <Box
      onKeyDown={handleKeyDown}
      sx={{
        mt: 1.5,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        bgcolor: "background.paper",
        overflow: "hidden",
        scrollMarginTop: "8px",
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 2,
          px: 3,
          py: 1.5,
          borderBottom: activeView
            ? `1px solid ${theme.palette.divider}`
            : "none",
        }}
      >
        <Box
          sx={{ display: "flex", alignItems: "center", gap: 1.5, minWidth: 0 }}
        >
          <SubtitleMark color={theme.palette.primary.main} />
          <Typography
            variant="subtitle2"
            sx={{
              fontWeight: 600,
              minWidth: 0,
              overflowWrap: "anywhere",
            }}
          >
            {t("sourcesDisplay.viewSources")}
          </Typography>
          <Typography
            variant="code"
            component="span"
            sx={{
              fontWeight: 500,
              color: "primary.main",
              bgcolor: alpha(theme.palette.primary.main, 0.1),
              borderRadius: "6px",
              px: 1.25,
              lineHeight: "20px",
              flexShrink: 0,
            }}
          >
            {documentCount}
          </Typography>
        </Box>

        <Box
          role="group"
          aria-label={t("traceChunks.sectionsLabel")}
          sx={{
            display: "inline-flex",
            ...SEGMENTED_TRACK_SPACING,
            ...segmentedTrackSx(theme),
          }}
        >
          <ViewToggle
            ref={chunksButtonRef}
            active={chunksActive}
            Icon={ViewListOutlinedIcon}
            controls={detailsId}
            onClick={() => handleToggle(TRACE_VIEW_CHUNKS)}
          >
            {t("sourcesDisplay.chunks")}
          </ViewToggle>
          <Tooltip title={pipelineHint}>
            <span>
              <ViewToggle
                ref={pipelineButtonRef}
                active={pipelineActive}
                unavailable={!hasPipeline}
                Icon={AccountTreeOutlinedIcon}
                controls={detailsId}
                describedBy={!hasPipeline ? pipelineHintId : undefined}
                onClick={() => handleToggle(TRACE_VIEW_PIPELINE)}
              >
                {t("sourcesDisplay.pipeline")}
              </ViewToggle>
            </span>
          </Tooltip>
          {!hasPipeline && (
            <Box
              component="span"
              id={pipelineHintId}
              sx={{
                position: "absolute",
                width: 1,
                height: 1,
                overflow: "hidden",
                clip: "rect(0 0 0 0)",
                whiteSpace: "nowrap",
                m: -1,
                p: 0,
                border: 0,
              }}
            >
              {pipelineHint}
            </Box>
          )}
        </Box>
      </Box>

      {activeView && (
        <TraceChunksPanel
          id={detailsId}
          activeView={activeView}
          onClose={() => setActiveView(null)}
          userMessage={userMessage}
          trace={trace}
          references={references}
          sessionId={sessionId}
        />
      )}
    </Box>
  );
}
