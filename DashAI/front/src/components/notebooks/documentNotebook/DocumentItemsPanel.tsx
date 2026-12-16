import {
  useEffect,
  useMemo,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import { Virtuoso } from "react-virtuoso";
import {
  Box,
  ButtonBase,
  CircularProgress,
  Collapse,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme, type Theme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import SectionHeader from "../../threeSectionLayout/SectionHeader";
import LoadingText from "../../shared/LoadingText";
import KindPill from "../../documents/KindPill";
import DashButton from "../../shared/DashButton";
import { normalizeUrl } from "../../../utils/urlUtils";
import ZoomableImage from "../../documents/ZoomableImage";
import {
  HIDDEN_KINDS as HIDDEN_KINDS_JS,
  KIND_ORDER as KIND_ORDER_JS,
  kindColor as kindColorJs,
  kindLabel as kindLabelJs,
} from "../../documents/documentKinds";
import {
  CONTENT_TYPE_ICONS as TYPE_ICONS_JS,
  contentTypeLabel as contentTypeLabelJs,
} from "./documentItems";
import useNotebookItemsJs from "./useNotebookItems";
import LoadingMark from "../../shared/logo/LoadingMark";

const LIST_HEIGHT = 320;
const GRID = "44px 52px minmax(120px, 160px) minmax(0, 1fr)";

interface DocumentItem {
  type: string;
  kind: string;
  position: number;
  page?: number | null;
  content?: string;
  url?: string;
  attrs?: { alt?: string; level?: number } & Record<string, unknown>;
}

interface TypeInfo {
  count?: number;
  kinds?: Record<string, number>;
}

export interface ItemSelection {
  type: string;
  kinds: string[] | null;
}

const HIDDEN_KINDS = HIDDEN_KINDS_JS as unknown as Set<string>;
const KIND_ORDER = KIND_ORDER_JS as unknown as string[];
const kindColor = kindColorJs as unknown as (
  theme: Theme,
  kind: string,
) => string;
const kindLabel = kindLabelJs as unknown as (
  t: TFunction,
  kind: string,
) => string;
const TYPE_ICONS = TYPE_ICONS_JS as unknown as Record<
  string,
  ComponentType<SvgIconProps>
>;
const contentTypeLabel = contentTypeLabelJs as unknown as (
  t: TFunction,
  type: string,
) => string;
const useNotebookItems = useNotebookItemsJs as unknown as (
  notebookId: number,
  contentType: string,
  kinds: string[],
  version: unknown,
) => {
  items: DocumentItem[];
  total: number;
  loading: boolean;
  failed: boolean;
  loadMore: () => void;
  retry: () => void;
};

const orderedKinds = (kinds: Record<string, number>) => {
  const rank = (kind: string) => {
    const index = KIND_ORDER.indexOf(kind);
    return index === -1 ? KIND_ORDER.length : index;
  };
  return Object.keys(kinds).sort((a, b) => rank(a) - rank(b));
};

interface ListContext {
  loading: boolean;
  failed: boolean;
  retry: () => void;
}

function ListFooter({ context }: { context?: ListContext }) {
  const { t } = useTranslation(["datasets", "common"]);
  if (!context?.loading && !context?.failed) return null;
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 2,
        py: 1.5,
      }}
    >
      {context.loading ? (
        <>
          <CircularProgress size={14} />
          <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
            <LoadingText>{t("common:loading")}</LoadingText>
          </Typography>
        </>
      ) : (
        <>
          <Typography sx={{ fontSize: 12.5, color: "error.main" }}>
            {t("datasets:document.loadingFailed")}
          </Typography>
          <DashButton
            tone="text"
            startIcon={<ReplayRoundedIcon />}
            onClick={context.retry}
            sx={{ height: 28 }}
          >
            {t("common:retry")}
          </DashButton>
        </>
      )}
    </Box>
  );
}

const LIST_COMPONENTS = { Footer: ListFooter };

function ItemRow({
  item,
  expanded,
  onToggle,
}: {
  item: DocumentItem;
  expanded: boolean;
  onToggle: () => void;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const color = kindColor(theme, item.kind);
  const Icon = TYPE_ICONS[item.type];
  const isImage = item.type === "Image";
  return (
    <ButtonBase
      component="div"
      onClick={onToggle}
      aria-expanded={expanded}
      sx={{
        display: "grid",
        gridTemplateColumns: GRID,
        columnGap: 2,
        alignItems: "start",
        width: "100%",
        textAlign: "left",
        px: 3,
        py: 1.5,
        borderBottom: `1px solid ${theme.palette.divider}`,
        "&:hover": { bgcolor: theme.palette.action.hover },
        "&.Mui-focusVisible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: -2,
        },
      }}
    >
      <Typography
        sx={{
          fontSize: 12,
          fontFamily: '"Geist Mono", monospace',
          color: "text.secondary",
          textAlign: "right",
          pt: "2px",
        }}
      >
        {item.position + 1}
      </Typography>
      <Typography
        sx={{
          fontSize: 12,
          fontFamily: '"Geist Mono", monospace',
          color: "text.secondary",
          pt: "2px",
        }}
      >
        {item.page ?? ""}
      </Typography>
      <Box
        sx={{ display: "flex", alignItems: "center", gap: 1.25, minWidth: 0 }}
      >
        <Box
          sx={{
            width: 7,
            height: 7,
            borderRadius: "50%",
            bgcolor: color,
            flexShrink: 0,
          }}
        />
        <Typography noWrap sx={{ fontSize: 12.5, fontWeight: 600 }}>
          {kindLabel(t, item.kind)}
          {item.kind === "heading" && item.attrs?.level
            ? ` ${item.attrs.level}`
            : ""}
        </Typography>
        {Icon && (
          <Icon sx={{ fontSize: 15, color: "text.disabled", flexShrink: 0 }} />
        )}
      </Box>
      <Box sx={{ minWidth: 0 }}>
        {isImage ? (
          <ZoomableImage
            src={normalizeUrl(item.url ?? "")}
            alt={
              item.attrs?.alt ||
              t("datasets:document.imageAlt", { position: item.position + 1 })
            }
            subtitle={
              item.page != null
                ? t("datasets:document.pageLabel", { page: item.page })
                : null
            }
            imgSx={{
              maxHeight: expanded ? 360 : 72,
              borderRadius: `${theme.layout.radius.control}px`,
            }}
          />
        ) : (
          <Typography
            sx={{
              fontSize: 13.5,
              lineHeight: 1.55,
              whiteSpace: "pre-wrap",
              overflowWrap: "anywhere",
              color: HIDDEN_KINDS.has(item.kind)
                ? "text.secondary"
                : "text.primary",
              ...(expanded
                ? {}
                : {
                    display: "-webkit-box",
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: "vertical",
                    overflow: "hidden",
                  }),
            }}
          >
            {item.content}
          </Typography>
        )}
      </Box>
    </ButtonBase>
  );
}

interface DocumentItemsPanelProps {
  notebookId: number;
  columnTypes: Record<string, TypeInfo>;
  version: unknown;
  onFilterChange: (selection: ItemSelection | null) => void;
  applying?: boolean;
}

export default function DocumentItemsPanel({
  notebookId,
  columnTypes,
  version,
  onFilterChange,
  applying = false,
}: DocumentItemsPanelProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const [open, setOpen] = useState(true);
  const [contentType, setContentType] = useState("all");
  const [kinds, setKinds] = useState<string[]>([]);
  const [expanded, setExpanded] = useState<Set<number>>(() => new Set());
  const typeNames = Object.keys(columnTypes ?? {});
  const typeKey = typeNames.join("|");
  const totalItems = typeNames.reduce(
    (sum, name) => sum + (columnTypes[name].count || 0),
    0,
  );

  const kindCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    typeNames
      .filter((name) => contentType === "all" || name === contentType)
      .forEach((name) => {
        Object.entries(columnTypes[name].kinds ?? {}).forEach(
          ([kind, count]) => {
            counts[kind] = (counts[kind] || 0) + count;
          },
        );
      });
    return counts;
  }, [columnTypes, contentType, typeKey]);

  useEffect(() => {
    if (contentType !== "all" && !typeNames.includes(contentType))
      setContentType("all");
    setKinds((current) => current.filter((kind) => kind in kindCounts));
  }, [kindCounts, contentType, typeKey]);

  useEffect(() => {
    onFilterChange(
      contentType === "all"
        ? null
        : { type: contentType, kinds: kinds.length > 0 ? kinds : null },
    );
  }, [contentType, kinds, onFilterChange]);

  const content = useNotebookItems(notebookId, contentType, kinds, version);
  const filtered = contentType !== "all" || kinds.length > 0;

  const selectType = (name: string) => {
    setContentType(name);
    setKinds([]);
    setExpanded(new Set());
  };

  const toggleKind = (kind: string) => {
    setKinds((current) =>
      current.includes(kind)
        ? current.filter((value) => value !== kind)
        : [...current, kind],
    );
    setExpanded(new Set());
  };

  const toggleExpanded = (position: number) =>
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(position)) next.delete(position);
      else next.add(position);
      return next;
    });

  const summary = filtered
    ? t("datasets:documentNotebook.itemsShown", {
        shown: content.total,
        total: totalItems,
      })
    : t("datasets:documentNotebook.itemCount", { count: totalItems });

  let list: ReactNode;
  if (content.items.length === 0) {
    list = (
      <Box
        sx={{
          height: LIST_HEIGHT,
          display: "flex",
          flexDirection: content.loading ? "column" : "row",
          alignItems: "center",
          justifyContent: "center",
          gap: 2,
        }}
      >
        {content.loading ? (
          <>
            <LoadingMark />
            <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
              <LoadingText>{t("common:loading")}</LoadingText>
            </Typography>
          </>
        ) : content.failed ? (
          <Box
            role="alert"
            sx={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 2,
            }}
          >
            <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
              <ErrorOutlineRoundedIcon
                sx={{ fontSize: 18, color: "error.main" }}
              />
              <Typography sx={{ fontSize: 13, color: "error.main" }}>
                {t("datasets:document.loadingFailed")}
              </Typography>
            </Box>
            <DashButton
              startIcon={<ReplayRoundedIcon />}
              onClick={content.retry}
            >
              {t("common:retry")}
            </DashButton>
          </Box>
        ) : (
          <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
            {t("datasets:documentNotebook.noItems")}
          </Typography>
        )}
      </Box>
    );
  } else {
    list = (
      <Virtuoso
        style={{ height: LIST_HEIGHT }}
        data={content.items}
        endReached={content.loadMore}
        computeItemKey={(_, item) => item.position}
        itemContent={(_, item) => (
          <ItemRow
            item={item}
            expanded={expanded.has(item.position)}
            onToggle={() => toggleExpanded(item.position)}
          />
        )}
        context={{
          loading: content.loading,
          failed: content.failed,
          retry: content.retry,
        }}
        components={LIST_COMPONENTS}
      />
    );
  }

  return (
    <Box
      component="section"
      aria-label={t("datasets:documentNotebook.items")}
      sx={{
        flexShrink: 0,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        bgcolor: "background.paper",
        overflow: "hidden",
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", pr: 2, py: 1.5 }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <SectionHeader
            label={t("datasets:documentNotebook.items")}
            onClick={() => setOpen((value) => !value)}
            expanded={open}
          />
        </Box>
        <Typography sx={{ fontSize: 12, color: "text.secondary", mr: 1 }}>
          {summary}
        </Typography>
        <Tooltip title={open ? t("common:collapse") : t("common:expand")}>
          <IconButton
            size="small"
            aria-expanded={open}
            aria-label={open ? t("common:collapse") : t("common:expand")}
            onClick={() => setOpen((value) => !value)}
          >
            <ExpandMoreIcon
              fontSize="small"
              sx={{
                transform: open ? "rotate(180deg)" : "none",
                transition: "transform 0.2s",
              }}
            />
          </IconButton>
        </Tooltip>
      </Box>
      <Collapse in={open}>
        <Box
          sx={{
            px: 3,
            pb: 3,
            display: "flex",
            flexDirection: "column",
            gap: 2,
          }}
        >
          <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
            <KindPill
              label={t("datasets:documentNotebook.allTypes")}
              count={totalItems}
              selected={contentType === "all"}
              onClick={() => selectType("all")}
            />
            {typeNames.map((name) => (
              <KindPill
                key={name}
                label={contentTypeLabel(t, name)}
                count={columnTypes[name].count}
                selected={contentType === name}
                onClick={() => selectType(name)}
              />
            ))}
            <Box
              sx={{
                width: "1px",
                alignSelf: "stretch",
                bgcolor: "divider",
                mx: 0.5,
              }}
            />
            {orderedKinds(kindCounts).map((kind) => (
              <KindPill
                key={kind}
                label={kindLabel(t, kind)}
                count={kindCounts[kind]}
                color={kindColor(theme, kind)}
                selected={kinds.includes(kind)}
                onClick={() => toggleKind(kind)}
              />
            ))}
            {filtered && (
              <DashButton
                tone="text"
                onClick={() => selectType("all")}
                sx={{ height: 26, ml: 0.5, fontSize: 12.5 }}
              >
                {t("datasets:documentNotebook.clearFilter")}
              </DashButton>
            )}
          </Box>
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            {contentType === "all"
              ? t("datasets:documentNotebook.filterHint")
              : t("datasets:documentNotebook.filterSeedsTools")}
          </Typography>
          <Box
            sx={{
              position: "relative",
              border: `1px solid ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
              overflow: "hidden",
            }}
          >
            {applying && (
              <Box
                role="status"
                sx={{
                  position: "absolute",
                  inset: 0,
                  zIndex: 2,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  bgcolor: alpha(theme.palette.background.paper, 0.8),
                  backdropFilter: "blur(2px)",
                }}
              >
                <Typography sx={{ fontSize: 13 }}>
                  <LoadingText>
                    {t("datasets:label.applyingConverters")}
                  </LoadingText>
                </Typography>
              </Box>
            )}
            <Box
              sx={{
                display: "grid",
                gridTemplateColumns: GRID,
                columnGap: 2,
                px: 3,
                py: 1.5,
                bgcolor: "background.box",
                borderBottom: `1px solid ${theme.palette.ui.borderMed}`,
              }}
            >
              {[
                t("datasets:documentNotebook.columnPosition"),
                t("datasets:documentNotebook.columnPage"),
                t("datasets:documentNotebook.columnKind"),
                t("datasets:documentNotebook.columnContent"),
              ].map((label, index) => (
                <Typography
                  key={label}
                  sx={{
                    fontSize: 12,
                    fontWeight: 600,
                    color: "text.secondary",
                    textAlign: index === 0 ? "right" : "left",
                  }}
                >
                  {label}
                </Typography>
              ))}
            </Box>
            {list}
          </Box>
        </Box>
      </Collapse>
    </Box>
  );
}
