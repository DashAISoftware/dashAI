import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type RefObject,
} from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import { useTranslation } from "react-i18next";
import DocumentRightBar from "./DocumentRightBar";
import DocumentToolbar from "./DocumentToolbar";
import DocumentImageGrid from "./DocumentImageGrid";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import LoadingText from "../shared/LoadingText";
import {
  DocumentKindFilter,
  DocumentRenderer,
  countKinds,
  scrollToPage,
  scrollToPosition,
  type ContentItem,
  type ContentPage,
  type FetchOutline,
  type FetchPage,
  type OutlineItem,
  type PagedContent,
} from "./documentTypes";
import { useDatasetsAndNotebooks } from "../custom/contexts/DatasetsAndNotebooksContext";

const PAGE_SIZE = 100;
const VIEWS = ["document", "structure", "images"] as const;
const JUMP_LOOKAHEAD = 25;
const SPY_MARGIN = "-96px 0px -55% 0px";
const BOTTOM_TOLERANCE = 4;

type View = (typeof VIEWS)[number];

interface PendingJump {
  position: number;
  page: number | null;
}

interface ReaderContext {
  setRightBarContent: (content: React.ReactNode) => void;
}

function scrollParent(element: HTMLElement) {
  let node = element.parentElement;
  while (node) {
    const { overflowY } = window.getComputedStyle(node);
    if (overflowY === "auto" || overflowY === "scroll") return node;
    node = node.parentElement;
  }
  return null;
}

function lastVisiblePosition(
  elements: NodeListOf<HTMLElement>,
  scroller: HTMLElement,
) {
  const bottom = scroller.getBoundingClientRect().bottom;
  for (let index = elements.length - 1; index >= 0; index -= 1) {
    if (elements[index].getBoundingClientRect().top < bottom) {
      return Number(elements[index].dataset.documentPosition);
    }
  }
  return null;
}

export function usePagedContent(
  fetchPage: FetchPage,
  contentType: string,
  enabled: boolean,
): PagedContent {
  const [items, setItems] = useState<ContentItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const startedRef = useRef(false);
  const itemsRef = useRef<ContentItem[]>([]);
  const totalRef = useRef(Infinity);

  const append = useCallback((page: ContentPage) => {
    if (page.offset !== itemsRef.current.length) return;
    itemsRef.current = [...itemsRef.current, ...page.items];
    totalRef.current = page.total;
    setItems(itemsRef.current);
    setTotal(page.total);
  }, []);

  const loadMore = useCallback(async () => {
    setLoading(true);
    setFailed(false);
    try {
      append(await fetchPage(contentType, itemsRef.current.length, PAGE_SIZE));
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }, [fetchPage, contentType, append]);

  const loadThrough = useCallback(
    async (position: number) => {
      try {
        while (
          itemsRef.current.length < totalRef.current &&
          (itemsRef.current.length === 0 ||
            itemsRef.current[itemsRef.current.length - 1].position < position)
        ) {
          append(
            await fetchPage(contentType, itemsRef.current.length, PAGE_SIZE),
          );
        }
      } catch {
        setFailed(true);
      }
    },
    [fetchPage, contentType, append],
  );

  useEffect(() => {
    if (!enabled || startedRef.current) return;
    startedRef.current = true;
    void loadMore();
  }, [enabled, loadMore]);

  return { items, total, loading, failed, loadMore, loadThrough };
}

function useVisiblePosition(
  containerRef: RefObject<HTMLDivElement | null>,
  enabled: boolean,
  renderKey: string,
) {
  const [position, setPosition] = useState<number | null>(null);
  useEffect(() => {
    const container = containerRef.current;
    if (!enabled || !container || !window.IntersectionObserver) {
      return undefined;
    }
    const elements = container.querySelectorAll<HTMLElement>(
      "[data-document-position]",
    );
    const scroller = scrollParent(container);
    const visible = new Set<number>();
    let frame = 0;
    let reported: number | null = null;
    const read = () => {
      frame = 0;
      const atBottom =
        scroller &&
        scroller.scrollTop > 0 &&
        scroller.scrollTop + scroller.clientHeight >=
          scroller.scrollHeight - BOTTOM_TOLERANCE;
      let next: number | null = null;
      if (atBottom && scroller) {
        next = lastVisiblePosition(elements, scroller);
      } else if (visible.size > 0) {
        next = Math.min(...visible);
      }
      if (next !== null && next !== reported) {
        reported = next;
        setPosition(next);
      }
    };
    const update = () => {
      if (!frame) frame = requestAnimationFrame(read);
    };
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          const value = Number(
            (entry.target as HTMLElement).dataset.documentPosition,
          );
          if (entry.isIntersecting) visible.add(value);
          else visible.delete(value);
        });
        update();
      },
      { rootMargin: SPY_MARGIN },
    );
    elements.forEach((element) => observer.observe(element));
    scroller?.addEventListener("scroll", update, { passive: true });
    return () => {
      if (frame) cancelAnimationFrame(frame);
      observer.disconnect();
      scroller?.removeEventListener("scroll", update);
    };
  }, [containerRef, enabled, renderKey]);
  return position;
}

export function LoadMoreFooter({ content }: { content: PagedContent }) {
  const { t } = useTranslation(["datasets", "common"]);
  if (content.loading) {
    return (
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 2,
          mt: 3,
        }}
      >
        <CircularProgress size={16} />
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      </Box>
    );
  }
  if (content.failed || content.items.length >= content.total) return null;
  return (
    <Box sx={{ display: "flex", justifyContent: "center", mt: 3 }}>
      <DashButton onClick={() => void content.loadMore()}>
        {t("datasets:document.loadMore")}
      </DashButton>
    </Box>
  );
}

interface DocumentReaderProps {
  fetchPage: FetchPage;
  fetchOutline: FetchOutline;
  imageCount?: number;
  totalPages?: number | null;
}

export default function DocumentReader({
  fetchPage,
  fetchOutline,
  imageCount = 0,
  totalPages = null,
}: DocumentReaderProps) {
  const { t } = useTranslation(["datasets", "common"]);
  const theme = useTheme();
  const { setRightBarContent } =
    useDatasetsAndNotebooks() as unknown as ReaderContext;
  const [tab, setTab] = useState(0);
  const [showKinds, setShowKinds] = useState(false);
  const [kindFilter, setKindFilter] = useState<string[]>([]);
  const [outline, setOutline] = useState<OutlineItem[] | null>(null);
  const [pendingJump, setPendingJump] = useState<PendingJump | null>(null);
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const view: View = VIEWS[tab];

  const content = usePagedContent(fetchPage, "all", true);
  const images = usePagedContent(fetchPage, "Image", view === "images");
  const { loadThrough } = content;

  const kindCounts = useMemo(() => countKinds(outline ?? []), [outline]);
  const pageByPosition = useMemo(
    () => new Map((outline ?? []).map((item) => [item.position, item.page])),
    [outline],
  );
  const pageStarts = useMemo(() => {
    const starts = new Map<number, number>();
    (outline ?? []).forEach((item) => {
      if (item.page !== null && !starts.has(item.page)) {
        starts.set(item.page, item.position);
      }
    });
    return starts;
  }, [outline]);

  const pages = useMemo(
    () => [...pageStarts.keys()].sort((a, b) => a - b),
    [pageStarts],
  );

  const structureItems = useMemo(
    () =>
      kindFilter.length > 0
        ? content.items.filter((item) => kindFilter.includes(item.kind))
        : content.items,
    [content.items, kindFilter],
  );

  const visiblePosition = useVisiblePosition(
    bodyRef,
    view !== "images",
    `${view}-${showKinds}-${content.items.length}-${kindFilter.join()}`,
  );
  const currentPosition = visiblePosition ?? outline?.[0]?.position ?? null;
  const currentPage =
    currentPosition !== null
      ? (pageByPosition.get(currentPosition) ?? null)
      : null;

  useEffect(() => {
    let cancelled = false;
    fetchOutline()
      .then((body) => {
        if (!cancelled) setOutline(body.items);
      })
      .catch(() => {
        if (!cancelled) setOutline([]);
      });
    return () => {
      cancelled = true;
    };
  }, [fetchOutline]);

  const jumpTo = useCallback(
    async (position: number) => {
      setTab((current) => (VIEWS[current] === "images" ? 0 : current));
      await loadThrough(position);
      setPendingJump({ position, page: null });
    },
    [loadThrough],
  );

  const jumpToPage = useCallback(
    async (page: number) => {
      const position = pageStarts.get(page);
      if (position === undefined) return;
      await loadThrough(position);
      setPendingJump({ position, page });
    },
    [loadThrough, pageStarts],
  );

  const changeKindFilter = useCallback(
    (kinds: string[]) => {
      setKindFilter(kinds);
      const first = (outline ?? []).find((item) => kinds.includes(item.kind));
      if (first) void loadThrough(first.position);
    },
    [outline, loadThrough],
  );

  const selectKind = useCallback(
    (kind: string) => {
      setTab(1);
      changeKindFilter([kind]);
    },
    [changeKindFilter],
  );

  useEffect(() => {
    if (pendingJump === null) return undefined;
    const frame = requestAnimationFrame(() => {
      if (pendingJump.page === null || !scrollToPage(pendingJump.page)) {
        for (
          let position = pendingJump.position;
          position < pendingJump.position + JUMP_LOOKAHEAD;
          position += 1
        ) {
          if (scrollToPosition(position, theme.palette.primary.main)) break;
        }
      }
      setPendingJump(null);
    });
    return () => cancelAnimationFrame(frame);
  }, [pendingJump, content.items, tab, theme]);

  useEffect(() => {
    setRightBarContent(
      <DocumentRightBar
        state="ready"
        outline={outline}
        currentPosition={view === "images" ? null : currentPosition}
        onJump={(position) => void jumpTo(position)}
        onSelectKind={selectKind}
      />,
    );
  }, [setRightBarContent, outline, currentPosition, view, jumpTo, selectKind]);

  useEffect(() => () => setRightBarContent(null), [setRightBarContent]);

  const active = view === "images" ? images : content;
  const visibleItems = view === "structure" ? structureItems : active.items;

  return (
    <Box>
      <DocumentToolbar
        tab={tab}
        onTabChange={setTab}
        imageCount={imageCount}
        showKinds={showKinds}
        onShowKindsChange={setShowKinds}
        page={currentPage}
        totalPages={totalPages ?? pages.length}
        pages={pages}
        onPageChange={(page) => void jumpToPage(page)}
      />

      <Box ref={bodyRef} sx={{ mt: 4 }}>
        {active.failed && (
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineRoundedIcon}
            title={t("datasets:document.loadingFailed")}
            action={
              <DashButton
                startIcon={<ReplayRoundedIcon />}
                onClick={() => void active.loadMore()}
              >
                {t("common:retry")}
              </DashButton>
            }
            sx={{ mb: 3 }}
          />
        )}

        {view === "structure" && outline && outline.length > 0 && (
          <DocumentKindFilter
            counts={kindCounts}
            selected={kindFilter}
            onChange={changeKindFilter}
            shown={structureItems.length}
          />
        )}

        {!active.loading && !active.failed && visibleItems.length === 0 && (
          <Box
            role="status"
            sx={{
              py: 8,
              px: 4,
              textAlign: "center",
              border: `1px dashed ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.sheet - 2}px`,
            }}
          >
            <Typography variant="body2" color="text.secondary">
              {t("datasets:document.noContent")}
            </Typography>
          </Box>
        )}

        {view === "document" && content.items.length > 0 && (
          <Box
            sx={{
              bgcolor: "background.box",
              borderRadius: `${theme.layout.radius.sheet - 2}px`,
              border: `1px solid ${theme.palette.ui.borderLight}`,
              p: { xs: 2, md: 4 },
            }}
          >
            <DocumentRenderer
              items={content.items}
              mode="read"
              showKinds={showKinds}
              totalPages={totalPages}
            />
          </Box>
        )}

        {view === "structure" && structureItems.length > 0 && (
          <DocumentRenderer items={structureItems} mode="structure" />
        )}

        {view === "images" && images.items.length > 0 && (
          <DocumentImageGrid
            images={images.items}
            onOpen={(position) => void jumpTo(position)}
          />
        )}

        <LoadMoreFooter content={active} />
      </Box>
    </Box>
  );
}
