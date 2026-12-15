import { memo, useMemo, type ReactNode } from "react";
import { Box, ButtonBase, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TocOutlinedIcon from "@mui/icons-material/TocOutlined";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import SectionHeader from "../threeSectionLayout/SectionHeader";
import {
  countKinds,
  kindColor,
  kindLabel,
  orderedKinds,
  type KindCounts,
  type OutlineItem,
} from "./documentTypes";
import LoadingText from "../shared/LoadingText";
import LoadingMark from "../shared/logo/LoadingMark";

const STRIP_HEIGHT = 320;
const MAX_BANDS = 320;
const STRIP_MIN_ITEMS = 20;

export type DocumentBarState =
  "loading" | "processing" | "failed" | "cancelled" | "missing" | "ready";

interface Band {
  first: OutlineItem;
  last: OutlineItem;
  kind: string;
}

interface OutlineEntry {
  position: number;
  label: string;
  depth: number;
  strong: boolean;
}

function Section({
  title,
  count,
  hint,
  children,
}: {
  title: string;
  count?: number;
  hint?: string;
  children: ReactNode;
}) {
  const theme = useTheme();
  return (
    <Box
      component="section"
      aria-label={title}
      sx={{
        pt: 3.5,
        pb: 4,
        borderBottom: `1px solid ${theme.palette.divider}`,
      }}
    >
      <SectionHeader label={title} count={count} />
      <Box sx={{ px: 4, pt: 1 }}>
        {hint && (
          <Typography
            sx={{
              fontSize: 12,
              color: "text.secondary",
              lineHeight: 1.5,
              mb: 2,
            }}
          >
            {hint}
          </Typography>
        )}
        {children}
      </Box>
    </Box>
  );
}

function buildBands(outline: OutlineItem[]): Band[] {
  const size = Math.max(1, Math.ceil(outline.length / MAX_BANDS));
  const bands: Band[] = [];
  for (let start = 0; start < outline.length; start += size) {
    const slice = outline.slice(start, start + size);
    const counts: KindCounts = {};
    slice.forEach((item) => {
      counts[item.kind] = (counts[item.kind] || 0) + 1;
    });
    const kind = Object.keys(counts).sort((a, b) => counts[b] - counts[a])[0];
    bands.push({ first: slice[0], last: slice[slice.length - 1], kind });
  }
  return bands;
}

const ReadingOrderStrip = memo(function ReadingOrderStrip({
  outline,
  onJump,
}: {
  outline: OutlineItem[];
  onJump: (position: number) => void;
}) {
  const { t } = useTranslation(["datasets"]);
  const theme = useTheme();
  const bands = useMemo(() => buildBands(outline), [outline]);
  return (
    <Box
      role="list"
      aria-label={t("datasets:document.readingOrder")}
      sx={{
        display: "flex",
        flexDirection: "column",
        height: Math.min(STRIP_HEIGHT, Math.max(bands.length * 10, 48)),
        width: "100%",
        borderRadius: `${theme.layout.radius.control}px`,
        overflow: "hidden",
        border: `1px solid ${theme.palette.ui.borderMed}`,
      }}
    >
      {bands.map((band) => {
        const label =
          band.first.position === band.last.position
            ? t("datasets:document.bandLabel", {
                position: band.first.position + 1,
                kind: kindLabel(t, band.kind),
              })
            : t("datasets:document.bandRangeLabel", {
                from: band.first.position + 1,
                to: band.last.position + 1,
                kind: kindLabel(t, band.kind),
              });
        return (
          <Tooltip key={band.first.position} title={label} placement="left">
            <ButtonBase
              role="listitem"
              aria-label={label}
              onClick={() => onJump(band.first.position)}
              sx={{
                flex: 1,
                minHeight: "1px",
                width: "100%",
                bgcolor: kindColor(theme, band.kind),
                opacity: 0.85,
                "&:hover": { opacity: 1 },
                "&.Mui-focusVisible": {
                  opacity: 1,
                  outline: `2px solid ${theme.palette.primary.main}`,
                  outlineOffset: "-2px",
                },
              }}
            />
          </Tooltip>
        );
      })}
    </Box>
  );
});

function activeEntryPosition(
  entries: OutlineEntry[],
  currentPosition: number | null | undefined,
) {
  if (currentPosition === null || currentPosition === undefined) return null;
  let active: number | null = null;
  entries.forEach((entry) => {
    if (entry.position <= currentPosition) active = entry.position;
  });
  return active;
}

function buildEntries(outline: OutlineItem[], t: TFunction): OutlineEntry[] {
  const headings = outline.filter(
    (item) => item.kind === "title" || item.kind === "heading",
  );
  if (headings.length > 0) {
    return headings.map((item) => ({
      position: item.position,
      label: item.label || kindLabel(t, item.kind),
      depth: item.kind === "title" ? 0 : Math.max((item.level ?? 1) - 1, 0),
      strong: item.kind === "title" || item.level === 1,
    }));
  }
  const pages = new Map<number, OutlineEntry>();
  outline.forEach((item) => {
    if (item.page !== null && !pages.has(item.page)) {
      pages.set(item.page, {
        position: item.position,
        label: t("datasets:document.pageLabel", { page: item.page }),
        depth: 0,
        strong: false,
      });
    }
  });
  return [...pages.values()];
}

function OutlineList({
  entries,
  currentPosition,
  onJump,
}: {
  entries: OutlineEntry[];
  currentPosition?: number | null;
  onJump: (position: number) => void;
}) {
  const theme = useTheme();
  const active = activeEntryPosition(entries, currentPosition);
  return (
    <Box
      component="nav"
      sx={{
        display: "flex",
        flexDirection: "column",
        gap: 0.25,
        maxHeight: 280,
        overflowY: "auto",
        mx: -1.5,
      }}
    >
      {entries.map((entry) => {
        const isActive = entry.position === active;
        return (
          <ButtonBase
            key={entry.position}
            onClick={() => onJump(entry.position)}
            aria-current={isActive ? "location" : undefined}
            sx={{
              justifyContent: "flex-start",
              textAlign: "left",
              py: 1,
              pl: 3 + entry.depth * 3,
              pr: 2,
              borderRadius: `${theme.layout.radius.control}px`,
              position: "relative",
              bgcolor: isActive ? "action.selected" : "transparent",
              "&::before": {
                content: '""',
                position: "absolute",
                left: 0,
                top: 7,
                bottom: 7,
                width: 3,
                borderRadius: "1px",
                bgcolor: isActive ? "primary.main" : "transparent",
              },
              "&:hover, &.Mui-focusVisible": { bgcolor: "action.hover" },
            }}
          >
            <Typography
              noWrap
              sx={{
                fontSize: 13,
                fontWeight: entry.strong || isActive ? 600 : 400,
                color:
                  entry.strong || isActive ? "text.primary" : "text.secondary",
              }}
            >
              {entry.label}
            </Typography>
          </ButtonBase>
        );
      })}
    </Box>
  );
}

const Composition = memo(function Composition({
  counts,
  onSelectKind,
}: {
  counts: KindCounts;
  onSelectKind: (kind: string) => void;
}) {
  const { t } = useTranslation(["datasets"]);
  const theme = useTheme();
  const kinds = orderedKinds(counts);
  const max = Math.max(...kinds.map((kind) => counts[kind]), 1);
  return (
    <Box
      sx={{
        display: "grid",
        gridTemplateColumns:
          "minmax(0, max-content) minmax(24px, 1fr) max-content",
        columnGap: 2,
        rowGap: 0.25,
        mx: -1.5,
      }}
    >
      {kinds.map((kind) => (
        <ButtonBase
          key={kind}
          onClick={() => onSelectKind(kind)}
          aria-label={t("datasets:document.listKind", {
            kind: kindLabel(t, kind),
          })}
          sx={{
            gridColumn: "1 / -1",
            display: "grid",
            gridTemplateColumns: "subgrid",
            alignItems: "center",
            py: 1,
            px: 1.5,
            borderRadius: `${theme.layout.radius.control}px`,
            textAlign: "left",
            "&:hover, &.Mui-focusVisible": { bgcolor: "action.hover" },
          }}
        >
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1.5,
              minWidth: 0,
            }}
          >
            <Box
              sx={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                flexShrink: 0,
                bgcolor: kindColor(theme, kind),
              }}
            />
            <Typography sx={{ fontSize: 13 }} noWrap>
              {kindLabel(t, kind)}
            </Typography>
          </Box>
          <Box
            sx={{
              height: 6,
              borderRadius: 3,
              bgcolor: theme.palette.ui.borderLight,
              overflow: "hidden",
            }}
          >
            <Box
              sx={{
                height: "100%",
                width: `${(counts[kind] / max) * 100}%`,
                borderRadius: 3,
                bgcolor: kindColor(theme, kind),
              }}
            />
          </Box>
          <Typography
            sx={{
              fontSize: 12.5,
              textAlign: "right",
              fontFamily: '"Geist Mono", monospace',
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {counts[kind]}
          </Typography>
        </ButtonBase>
      ))}
    </Box>
  );
});

function BarMessage({ children }: { children: ReactNode }) {
  return (
    <Box
      role="status"
      sx={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 3,
        p: 6,
        textAlign: "center",
      }}
    >
      {children}
    </Box>
  );
}

interface DocumentRightBarProps {
  state: DocumentBarState;
  outline?: OutlineItem[] | null;
  currentPosition?: number | null;
  onJump?: (position: number) => void;
  onSelectKind?: (kind: string) => void;
}

const MESSAGE_KEYS: Record<Exclude<DocumentBarState, "ready">, string> = {
  loading: "common:loading",
  processing: "datasets:document.barProcessing",
  failed: "datasets:document.barFailed",
  cancelled: "datasets:document.barCancelled",
  missing: "datasets:document.barMissing",
};

export default function DocumentRightBar({
  state,
  outline = null,
  currentPosition = null,
  onJump = () => {},
  onSelectKind = () => {},
}: DocumentRightBarProps) {
  const { t } = useTranslation(["datasets", "common"]);
  const counts = useMemo(() => countKinds(outline ?? []), [outline]);
  const entries = useMemo(() => buildEntries(outline ?? [], t), [outline, t]);
  const total = outline?.length ?? 0;
  const showStrip = total >= STRIP_MIN_ITEMS && Object.keys(counts).length >= 2;
  const waiting = state === "loading" || (state === "ready" && !outline);

  let body: ReactNode;
  if (waiting) {
    body = (
      <BarMessage>
        <LoadingMark />
        <Typography variant="body2" color="text.secondary">
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      </BarMessage>
    );
  } else if (state !== "ready") {
    body = (
      <BarMessage>
        <Typography variant="body2" color="text.secondary">
          {t(MESSAGE_KEYS[state])}
        </Typography>
      </BarMessage>
    );
  } else if (total === 0) {
    body = (
      <BarMessage>
        <Typography variant="body2" color="text.secondary">
          {t("datasets:document.noOutline")}
        </Typography>
      </BarMessage>
    );
  } else {
    body = (
      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
        <Section title={t("datasets:document.outline")} count={entries.length}>
          {entries.length > 0 ? (
            <OutlineList
              entries={entries}
              currentPosition={currentPosition}
              onJump={onJump}
            />
          ) : (
            <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
              {t("datasets:document.noOutline")}
            </Typography>
          )}
        </Section>
        <Section
          title={t("datasets:document.composition")}
          count={total}
          hint={t("datasets:document.compositionHint")}
        >
          <Composition counts={counts} onSelectKind={onSelectKind} />
        </Section>
        {showStrip && outline && (
          <Section
            title={t("datasets:document.readingOrder")}
            hint={t("datasets:document.readingOrderHint")}
          >
            <ReadingOrderStrip outline={outline} onJump={onJump} />
          </Section>
        )}
      </Box>
    );
  }

  return (
    <SideBar>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <RightBarHeader
          title={t("datasets:document.details")}
          Icon={TocOutlinedIcon}
        />
        {body}
      </Box>
    </SideBar>
  );
}
