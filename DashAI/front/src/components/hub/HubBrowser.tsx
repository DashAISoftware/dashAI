import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Box, IconButton, InputBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import LocalOfferOutlinedIcon from "@mui/icons-material/LocalOfferOutlined";
import { useTranslation } from "react-i18next";
import { searchDatasets, type DatasetEntry } from "../../api/hub";
import { getApiDetail } from "../../utils/apiError";
import OperationState from "../models/runResults/OperationState";
import LoadingText from "../shared/LoadingText";
import ExpandableDetail from "../shared/ExpandableDetail";
import DashButton from "../shared/DashButton";
import { useTourContext } from "../tour/TourProvider";
import { isTourAtTarget } from "../tour/tourUtils";
import HubCrumb from "./HubCrumb";
import HubDatasetRows from "./HubDatasetRows";

const PAGE_SIZE = 20;
const TOUR_DATASET_ID = "scikit-learn/iris";

interface TourHandle {
  run?: boolean;
  stepIndex?: number;
  nextStep: () => void;
}

interface HubBrowserProps {
  sourceName: string;
  sourceLabel: string;
  selectedId: string | null;
  onSelect: (dataset: DatasetEntry) => void;
  onOpen?: (dataset: DatasetEntry) => void;
  renderAction: (dataset: DatasetEntry) => ReactNode;
  onDatasetsLoaded?: (datasets: DatasetEntry[]) => void;
  tagRequest?: { tag: string; id: number } | null;
  onTagsChange?: (tags: string[]) => void;
}

interface FieldProps {
  icon: ReactNode;
  value: string;
  placeholder: string;
  onChange: (value: string) => void;
  onKeyDown?: (event: KeyboardEvent<HTMLInputElement>) => void;
  clearLabel?: string;
}

function ToolbarField({
  icon,
  value,
  placeholder,
  onChange,
  onKeyDown,
  clearLabel,
}: FieldProps) {
  const theme = useTheme();
  const [focused, setFocused] = useState(false);
  return (
    <Box
      sx={{
        flex: 1,
        minWidth: 0,
        height: 36,
        display: "flex",
        alignItems: "center",
        gap: 2,
        pl: 2.5,
        pr: 1,
        borderRadius: `${theme.layout.radius.surface}px`,
        border: `1px solid ${
          focused ? theme.palette.primary.main : theme.palette.ui.border
        }`,
        bgcolor: focused ? "background.paper" : "background.box",
        transition: `border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
      }}
    >
      {icon}
      <InputBase
        value={value}
        onChange={(event: ChangeEvent<HTMLInputElement>) =>
          onChange(event.target.value)
        }
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
          if (event.key === "Escape" && value && clearLabel) {
            event.stopPropagation();
            onChange("");
            return;
          }
          onKeyDown?.(event);
        }}
        placeholder={placeholder}
        inputProps={{ "aria-label": placeholder }}
        sx={{
          flex: 1,
          minWidth: 0,
          fontSize: 13,
          "& input::placeholder": { color: "text.secondary", opacity: 1 },
        }}
      />
      {value && clearLabel && (
        <IconButton
          size="small"
          aria-label={clearLabel}
          onClick={() => onChange("")}
          sx={{ width: 24, height: 24 }}
        >
          <CloseIcon sx={{ fontSize: 15 }} />
        </IconButton>
      )}
    </Box>
  );
}

export default function HubBrowser({
  sourceName,
  sourceLabel,
  selectedId,
  onSelect,
  onOpen,
  renderAction,
  onDatasetsLoaded,
  tagRequest = null,
  onTagsChange,
}: HubBrowserProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common"]);
  const tourContext = useTourContext() as unknown as TourHandle | null;
  const [query, setQuery] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [tagInput, setTagInput] = useState("");
  const [pages, setPages] = useState<Record<number, DatasetEntry[]>>({});
  const [cursors, setCursors] = useState<Array<string | null>>([null]);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(false);
  const [paging, setPaging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reqIdRef = useRef(0);
  const listRef = useRef<HTMLDivElement | null>(null);

  const datasets = pages[page] ?? [];

  const tourDatasetId = tourContext?.run
    ? datasets.find((dataset) => dataset.id === TOUR_DATASET_ID)?.id
    : undefined;

  useEffect(() => {
    if (
      tourDatasetId !== undefined &&
      query.trim() &&
      !loading &&
      isTourAtTarget(tourContext, "hub-search")
    ) {
      tourContext?.nextStep();
    }
  }, [tourDatasetId, loading, tourContext?.stepIndex]);

  const fetchPage = useCallback(
    (
      pageIndex: number,
      q: string,
      activeTags: string[],
      cursor: string | null,
      fresh: boolean,
    ) => {
      const reqId = ++reqIdRef.current;
      if (fresh) setLoading(true);
      else setPaging(true);
      setFailed(false);
      setError(null);
      searchDatasets(sourceName, q, PAGE_SIZE, cursor, activeTags)
        .then(({ results, next_cursor }) => {
          if (reqId !== reqIdRef.current) return;
          setPages((prev) =>
            fresh
              ? { [pageIndex]: results }
              : { ...prev, [pageIndex]: results },
          );
          setCursors((prev) => {
            const base = fresh ? [null] : prev;
            if (next_cursor && base.length === pageIndex + 1) {
              return [...base, next_cursor];
            }
            return base;
          });
          setPage(pageIndex);
          listRef.current?.scrollTo({ top: 0 });
        })
        .catch((err: unknown) => {
          if (reqId !== reqIdRef.current) return;
          if (fresh) {
            setPages({});
            setCursors([null]);
          }
          setFailed(true);
          setError((getApiDetail(err, "") as string) || null);
        })
        .finally(() => {
          if (reqId !== reqIdRef.current) return;
          setLoading(false);
          setPaging(false);
        });
    },
    [sourceName],
  );

  const restart = useCallback(
    (q: string, activeTags: string[]) => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
      fetchPage(0, q, activeTags, null, true);
    },
    [fetchPage],
  );

  useEffect(() => {
    setQuery("");
    setTags([]);
    setTagInput("");
    setPages({});
    setCursors([null]);
    setPage(0);
    restart("", []);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [sourceName]);

  const handleQueryChange = (value: string) => {
    setQuery(value);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => restart(value, tags), 400);
  };

  const addTag = () => {
    const trimmed = tagInput.trim();
    setTagInput("");
    if (!trimmed || tags.includes(trimmed)) return;
    const next = [...tags, trimmed];
    setTags(next);
    restart(query, next);
  };

  const removeTag = (tag: string) => {
    const next = tags.filter((item) => item !== tag);
    setTags(next);
    restart(query, next);
  };

  useEffect(() => {
    onTagsChange?.(tags);
  }, [tags]);

  useEffect(() => {
    if (loading || paging || (!pages[page] && !failed)) return;
    onDatasetsLoaded?.(pages[page] ?? []);
  }, [pages, page, loading, paging, failed]);

  const handledTagRequestRef = useRef(tagRequest?.id ?? null);

  useEffect(() => {
    if (!tagRequest || handledTagRequestRef.current === tagRequest.id) return;
    handledTagRequestRef.current = tagRequest.id;
    const next = tags.includes(tagRequest.tag)
      ? tags.filter((item) => item !== tagRequest.tag)
      : [...tags, tagRequest.tag];
    setTags(next);
    restart(query, next);
  }, [tagRequest]);

  const clearFilters = () => {
    setQuery("");
    setTags([]);
    setTagInput("");
    restart("", []);
  };

  const goToPage = (index: number) => {
    if (pages[index]) {
      setPage(index);
      listRef.current?.scrollTo({ top: 0 });
      return;
    }
    const cursor = cursors[index];
    if (cursor === undefined) return;
    fetchPage(index, query, tags, cursor, false);
  };

  const narrowing = Boolean(query.trim()) || tags.length > 0;

  const renderList = () => {
    if (loading) {
      return (
        <OperationState kind="loading" minHeight={220} loadingMark>
          <LoadingText>{t("hub:loadingDatasets")}</LoadingText>
        </OperationState>
      );
    }
    if (failed) {
      return (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
          <OperationState
            kind="failed"
            minHeight={220}
            detail={
              error ? (
                <ExpandableDetail text={error} align="center" />
              ) : undefined
            }
          >
            {t("hub:searchError")}
          </OperationState>
          <Box sx={{ display: "flex", justifyContent: "center" }}>
            <DashButton onClick={() => restart(query, tags)}>
              {t("hub:retry")}
            </DashButton>
          </Box>
        </Box>
      );
    }
    if (datasets.length === 0) {
      return (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
          <OperationState kind="empty" minHeight={220} emptyMark>
            {t("hub:noResults")}
          </OperationState>
          {narrowing && (
            <Box sx={{ display: "flex", justifyContent: "center" }}>
              <DashButton onClick={clearFilters}>
                {t("common:clearFilters")}
              </DashButton>
            </Box>
          )}
        </Box>
      );
    }
    return (
      <HubDatasetRows
        datasets={datasets}
        selectedId={selectedId}
        onSelect={onSelect}
        onOpen={onOpen}
        renderAction={renderAction}
        tourId={tourDatasetId}
        page={page}
        pageCount={cursors.length}
        onPageChange={goToPage}
        busy={paging}
      />
    );
  };

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        minHeight: 0,
        px: 5,
        pt: 3,
        pb: 4,
      }}
    >
      <HubCrumb sourceName={sourceName} sourceLabel={sourceLabel} />
      <Box sx={{ mb: 4 }}>
        <Typography component="h1" variant="h2">
          {sourceLabel}
        </Typography>
        <Typography
          variant="subtitle1"
          sx={{ color: "text.secondary", mt: 0.5 }}
        >
          {t("hub:browseSubtitle")}
        </Typography>
      </Box>

      <Box data-tour="hub-search" sx={{ flexShrink: 0, mb: 3 }}>
        <Box sx={{ display: "flex", gap: 2, flexWrap: "wrap" }}>
          <Box sx={{ flex: "2 1 260px", minWidth: 0, display: "flex" }}>
            <ToolbarField
              icon={
                <SearchIcon sx={{ fontSize: 18, color: "text.secondary" }} />
              }
              value={query}
              placeholder={t("hub:searchPlaceholder")}
              onChange={handleQueryChange}
              clearLabel={t("common:clearSearch")}
            />
          </Box>
          <Box sx={{ flex: "1 1 220px", minWidth: 0, display: "flex" }}>
            <ToolbarField
              icon={
                <LocalOfferOutlinedIcon
                  sx={{ fontSize: 17, color: "text.secondary" }}
                />
              }
              value={tagInput}
              placeholder={t("hub:tagFilterPlaceholder")}
              onChange={setTagInput}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === ",") {
                  event.preventDefault();
                  addTag();
                }
              }}
            />
          </Box>
        </Box>
        {tags.length > 0 && (
          <Box
            sx={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              gap: 1.5,
              mt: 2,
            }}
          >
            {tags.map((tag) => (
              <Box
                key={tag}
                component="span"
                sx={{
                  height: 24,
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 0.5,
                  pl: 2.5,
                  pr: 0.5,
                  borderRadius: 999,
                  bgcolor: alpha(theme.palette.primary.main, 0.1),
                  color: "primary.main",
                  fontSize: 12,
                  fontWeight: 500,
                  fontFamily: '"Geist Mono", monospace',
                  maxWidth: "100%",
                }}
              >
                <Box
                  component="span"
                  sx={{
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                  }}
                >
                  {tag}
                </Box>
                <IconButton
                  size="small"
                  aria-label={`${t("common:removeFilter")} ${tag}`}
                  onClick={() => removeTag(tag)}
                  sx={{ width: 20, height: 20, color: "inherit" }}
                >
                  <CloseIcon sx={{ fontSize: 14 }} />
                </IconButton>
              </Box>
            ))}
            <Box
              component="button"
              type="button"
              onClick={() => {
                setTags([]);
                restart(query, []);
              }}
              sx={{
                height: 24,
                px: 1.5,
                border: "none",
                background: "none",
                cursor: "pointer",
                color: "text.secondary",
                fontSize: 12,
                fontFamily: "inherit",
                borderRadius: 999,
                "&:hover": { color: "text.primary" },
                "&:focus-visible": {
                  outline: `2px solid ${theme.palette.primary.main}`,
                },
              }}
            >
              {t("common:clearFilters")}
            </Box>
          </Box>
        )}
        <Typography
          variant="caption"
          component="p"
          sx={{ mt: 2, textAlign: "right", color: "text.secondary" }}
        >
          {t("hub:rowHint")}
        </Typography>
      </Box>

      <Box ref={listRef} sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
        {renderList()}
      </Box>
    </Box>
  );
}
