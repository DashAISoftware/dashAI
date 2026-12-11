import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type DragEvent,
  type ReactNode,
} from "react";
import { Virtuoso, type VirtuosoHandle } from "react-virtuoso";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import TouchAppOutlinedIcon from "@mui/icons-material/TouchAppOutlined";
import { useTranslation } from "react-i18next";
import DeleteConfirmationModalView from "../../threeSectionLayout/DeleteConfirmationModal";
import { ConverterCard, EXPLORER_CARD_HEIGHT, ExplorerCard } from "./StepCards";
import {
  STEP_FINISHED,
  useStepsContext,
  type NotebookRecord,
  type NotebookStep,
} from "./notebookTypes";
import {
  getConvertersByNotebookId,
  getExplorersByNotebookId,
} from "../../../api/notebook";
import { fetchNotebookColumnTypes as fetchTypesJs } from "../notebookColumns";
import { deleteExplorer } from "../../../api/explorer";
import { deleteConverterById } from "../../../api/converter";
import { startJobPolling } from "../../../utils/jobPoller";
import { useTourContext } from "../../tour/TourProvider";
import { iconTileSx } from "../../../styles/surfaces";
import useComponentDisplayNames from "../../../hooks/useComponentDisplayNames";
import useRovingTabIndex from "../../shared/useRovingTabIndex";
import { schedulePlotPreload } from "../../shared/LazyPlot";
import { safeSessionStorage } from "../../../utils/storage";

type Filter = "all" | "explorer" | "converter";

const DeleteConfirmationModal =
  DeleteConfirmationModalView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    onConfirm: () => void;
    content: ReactNode;
    warning?: string;
  }>;

const fetchNotebookColumnTypes = fetchTypesJs as unknown as (
  notebook: NotebookRecord,
) => Promise<Record<string, { type?: string; dtype?: string }>>;

interface TourHandle {
  run?: boolean;
  startTour?: () => void;
}

function DeleteList({ items }: { items: NotebookStep[] }) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "datasets"]);
  const displayName = useComponentDisplayNames(
    items.map((item) =>
      item.type === "converter" ? item.converter : item.exploration_type,
    ),
  );
  if (items.length === 0) return null;
  return (
    <Box
      sx={{
        mt: 3,
        borderRadius: `${theme.layout.radius.control}px`,
        border: `1px solid ${alpha(theme.palette.error.main, 0.35)}`,
        overflow: "hidden",
      }}
    >
      <Typography
        sx={{
          px: 3,
          py: 1.5,
          fontSize: 12.5,
          fontWeight: 600,
          color: "error.main",
          bgcolor: alpha(theme.palette.error.main, 0.06),
        }}
      >
        {t("common:itemsToBeDeleted")}
      </Typography>
      <Box
        component="ol"
        sx={{
          m: 0,
          p: 0,
          listStyle: "none",
          maxHeight: 200,
          overflowY: "auto",
        }}
      >
        {items.map((item, index) => (
          <Box
            component="li"
            key={`${item.type}-${item.id}`}
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 2,
              px: 3,
              py: 1.25,
              borderTop: `1px solid ${theme.palette.divider}`,
              fontSize: 13,
              fontWeight: index === 0 ? 600 : 400,
            }}
          >
            <Box
              component="span"
              sx={{
                fontFamily: '"Geist Mono", monospace',
                fontSize: 11.5,
                color: "text.secondary",
              }}
            >
              {index + 1}
            </Box>
            <Box component="span" sx={{ flex: 1, minWidth: 0 }}>
              {item.type === "converter"
                ? t("datasets:label.converter")
                : t("datasets:label.explorer")}
              {": "}
              {displayName(
                item.type === "converter"
                  ? item.converter
                  : item.exploration_type,
              )}
            </Box>
            {index === 0 && (
              <Box
                component="span"
                sx={{ fontSize: 11.5, color: "text.secondary" }}
              >
                {t("common:selected")}
              </Box>
            )}
          </Box>
        ))}
      </Box>
    </Box>
  );
}

export default function NotebookSteps({
  notebook,
}: {
  notebook: NotebookRecord;
}) {
  const documentMode = notebook.data_kind === "document";
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const tourContext = useTourContext() as unknown as TourHandle | null;
  const {
    explorersAndConverters,
    setExplorersAndConverters,
    setConvertersLoaded,
    setColumnTypes,
    lastAddedItemId,
    setLastAddedItemId,
    setPendingDropTool,
  } = useStepsContext();
  const [filter, setFilter] = useState<Filter>("all");
  const [dragging, setDragging] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [highlighted, setHighlighted] = useState<{
    id: number;
    type: string;
  } | null>(null);
  const [explorerToDelete, setExplorerToDelete] = useState<NotebookStep | null>(
    null,
  );
  const [converterToDelete, setConverterToDelete] =
    useState<NotebookStep | null>(null);
  const deleteName = useComponentDisplayNames([
    explorerToDelete?.exploration_type,
    converterToDelete?.converter,
  ]);
  const listRef = useRef<VirtuosoHandle | null>(null);
  const sectionRef = useRef<HTMLElement | null>(null);
  const [scroller, setScroller] = useState<HTMLElement | null>(null);

  useEffect(() => {
    let node = sectionRef.current?.parentElement ?? null;
    while (node) {
      const { overflowY } = window.getComputedStyle(node);
      if (overflowY === "auto" || overflowY === "scroll") break;
      node = node.parentElement;
    }
    setScroller(node);
  }, []);
  const stepsRef = useRef(explorersAndConverters);
  stepsRef.current = explorersAndConverters;

  useEffect(() => {
    if (safeSessionStorage.getItem("startNotebookTour") !== "true") return;
    safeSessionStorage.removeItem("startNotebookTour");
    const timer = setTimeout(() => tourContext?.startTour?.(), 1000);
    return () => clearTimeout(timer);
  }, [tourContext]);

  useEffect(() => {
    const onStart = (event: globalThis.DragEvent) => {
      if (event.dataTransfer?.types.includes("application/x-dashai-tool"))
        setDragging(true);
    };
    const onEnd = () => {
      setDragging(false);
      setDragOver(false);
    };
    window.addEventListener("dragstart", onStart);
    window.addEventListener("dragend", onEnd);
    return () => {
      window.removeEventListener("dragstart", onStart);
      window.removeEventListener("dragend", onEnd);
    };
  }, []);

  const fetchSteps = useCallback(async () => {
    if (!notebook?.id) return;
    setConvertersLoaded(false);
    try {
      const [explorers, converters, types] = await Promise.all([
        getExplorersByNotebookId(notebook.id as never),
        getConvertersByNotebookId(notebook.id as never),
        fetchNotebookColumnTypes(notebook),
      ]);
      const merged = [
        ...(explorers as unknown as NotebookStep[]).map((item) => ({
          ...item,
          type: "explorer" as const,
        })),
        ...(converters as unknown as NotebookStep[]).map((item) => ({
          ...item,
          type: "converter" as const,
        })),
      ].sort(
        (a, b) => new Date(a.created).getTime() - new Date(b.created).getTime(),
      );
      setExplorersAndConverters(merged);
      setColumnTypes(types ?? {});
    } catch (error) {
      console.error("Failed to fetch explorers and converters:", error);
    } finally {
      setConvertersLoaded(true);
    }
  }, [
    notebook?.id,
    setExplorersAndConverters,
    setConvertersLoaded,
    setColumnTypes,
  ]);

  useEffect(() => {
    void fetchSteps();
  }, [fetchSteps]);

  const hasFinishedExplorer = explorersAndConverters.some(
    (step) => step.type === "explorer" && step.status === STEP_FINISHED,
  );

  useEffect(() => {
    if (!hasFinishedExplorer) return undefined;
    return schedulePlotPreload();
  }, [hasFinishedExplorer]);

  const handleStatusChange = useCallback(
    (id: number, status: number, type: NotebookStep["type"]) => {
      setExplorersAndConverters((previous) =>
        previous.map((item) =>
          item.id === id && item.type === type ? { ...item, status } : item,
        ),
      );
      if (status === 3 && type === "converter" && notebook?.file_path) {
        fetchNotebookColumnTypes(notebook)
          .then((types) => setColumnTypes(types ?? {}))
          .catch(console.error);
      }
    },
    [notebook, setColumnTypes, setExplorersAndConverters],
  );

  const handleDelete = useCallback((step: NotebookStep) => {
    if (step.type === "explorer") setExplorerToDelete(step);
    else setConverterToDelete(step);
  }, []);

  const itemsToDelete = useMemo(() => {
    if (!converterToDelete) return [];
    const index = explorersAndConverters.findIndex(
      (item) => item.id === converterToDelete.id && item.type === "converter",
    );
    return index === -1 ? [] : explorersAndConverters.slice(index);
  }, [converterToDelete, explorersAndConverters]);

  const confirmExplorerDelete = async () => {
    if (!explorerToDelete) return;
    try {
      await deleteExplorer(explorerToDelete.id as never);
      setExplorersAndConverters((previous) =>
        previous.filter(
          (item) =>
            !(item.id === explorerToDelete.id && item.type === "explorer"),
        ),
      );
      setExplorerToDelete(null);
    } catch (error) {
      console.error("Failed to delete explorer:", error);
    }
  };

  const confirmConverterDelete = async () => {
    if (!converterToDelete) return;
    try {
      const jobId = (await deleteConverterById(
        converterToDelete.id as never,
      )) as unknown;
      setConverterToDelete(null);
      void fetchSteps();
      if (jobId) {
        (
          startJobPolling as unknown as (
            id: unknown,
            onSuccess: () => void,
            onError: () => void,
          ) => void
        )(
          jobId,
          () => void fetchSteps(),
          () => void fetchSteps(),
        );
      }
    } catch (error) {
      console.error("Failed to delete converter:", error);
    }
  };

  const numbered = useMemo(
    () =>
      explorersAndConverters.map((step, index) => ({ step, index: index + 1 })),
    [explorersAndConverters],
  );
  const visible = useMemo(
    () =>
      filter === "all"
        ? numbered
        : numbered.filter(({ step }) => step.type === filter),
    [numbered, filter],
  );
  const counts = useMemo(
    () => ({
      all: explorersAndConverters.length,
      explorer: explorersAndConverters.filter(
        (step) => step.type === "explorer",
      ).length,
      converter: explorersAndConverters.filter(
        (step) => step.type === "converter",
      ).length,
    }),
    [explorersAndConverters],
  );

  useEffect(() => {
    if (!lastAddedItemId) return undefined;
    setFilter("all");
    const scrollTimer = setTimeout(() => {
      const list = stepsRef.current;
      const found = list.findIndex(
        (item) =>
          item.id === lastAddedItemId.id && item.type === lastAddedItemId.type,
      );
      const target = found >= 0 ? found : list.length - 1;
      if (target >= 0)
        listRef.current?.scrollToIndex({
          index: target,
          align: "center",
          behavior: "smooth",
        });
      setHighlighted(lastAddedItemId);
      setLastAddedItemId(null);
    }, 100);
    const clearTimer = setTimeout(() => setHighlighted(null), 4100);
    return () => {
      clearTimeout(scrollTimer);
      clearTimeout(clearTimer);
    };
  }, [lastAddedItemId, setLastAddedItemId]);

  const isTool = (event: DragEvent) =>
    event.dataTransfer.types.includes("application/x-dashai-tool");

  const filters: { key: Filter; label: string }[] = [
    { key: "all", label: t("datasets:notebook.allSteps") },
    { key: "explorer", label: t("datasets:notebook.explorations") },
    { key: "converter", label: t("datasets:notebook.transformations") },
  ];
  const filterTabProps = useRovingTabIndex({
    count: filters.length,
    activeIndex: filters.findIndex(({ key }) => key === filter),
    onSelect: (index) => setFilter(filters[index].key),
  });

  return (
    <Box
      component="section"
      aria-label={t("datasets:notebook.steps")}
      className="explorer-converter-box"
      onDragOver={(event: DragEvent) => {
        if (event.dataTransfer.types.includes("Files")) event.preventDefault();
        if (!isTool(event)) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = "copy";
      }}
      onDragEnter={(event: DragEvent) => {
        if (event.dataTransfer.types.includes("Files")) event.preventDefault();
        if (!isTool(event)) return;
        event.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={(event: DragEvent) => {
        const related = event.relatedTarget as Node | null;
        if (!related || !event.currentTarget.contains(related))
          setDragOver(false);
      }}
      onDrop={(event: DragEvent) => {
        event.preventDefault();
        setDragOver(false);
        try {
          const tool = JSON.parse(
            event.dataTransfer.getData("application/x-dashai-tool"),
          );
          if (tool?.name) setPendingDropTool(tool);
        } catch {
          return;
        }
      }}
      ref={sectionRef}
      sx={{
        position: "relative",
        flexShrink: 0,
        minHeight: 320,
        display: "flex",
        flexDirection: "column",
        gap: 2.5,
      }}
    >
      <Box
        sx={{
          position: "sticky",
          top: 0,
          zIndex: 4,
          display: "flex",
          alignItems: "center",
          gap: 2,
          flexWrap: "wrap",
          py: 1.5,
          mt: -1.5,
          bgcolor: "background.paper",
        }}
      >
        <Box
          role="tablist"
          aria-label={t("datasets:notebook.steps")}
          sx={{
            display: "inline-flex",
            gap: 0.5,
            p: 0.5,
            borderRadius: `${theme.layout.radius.control}px`,
            bgcolor: "background.box",
            border: `1px solid ${theme.palette.ui.borderMed}`,
          }}
        >
          {filters.map(({ key, label }, index) => {
            const active = filter === key;
            return (
              <ButtonBase
                key={key}
                {...filterTabProps(index)}
                role="tab"
                aria-selected={active}
                onClick={() => setFilter(key)}
                sx={{
                  height: 28,
                  px: 2.5,
                  gap: 1.25,
                  borderRadius: `${theme.layout.radius.control - 2}px`,
                  fontSize: 12.5,
                  fontWeight: 600,
                  color: active ? "primary.main" : "text.secondary",
                  bgcolor: active ? "background.paper" : "transparent",
                  boxShadow: active
                    ? `0 1px 2px ${alpha(theme.palette.common.black, 0.12)}`
                    : "none",
                  "&.Mui-focusVisible": {
                    outline: `2px solid ${theme.palette.primary.main}`,
                  },
                }}
              >
                {label}
                <Box
                  component="span"
                  sx={{
                    fontFamily: '"Geist Mono", monospace',
                    fontSize: 11,
                    opacity: 0.75,
                  }}
                >
                  {counts[key]}
                </Box>
              </ButtonBase>
            );
          })}
        </Box>
        <Typography sx={{ ml: "auto", fontSize: 12, color: "text.secondary" }}>
          {t("datasets:notebook.addHint")}
        </Typography>
      </Box>

      <Box sx={{ position: "relative", minHeight: 240 }}>
        {dragging && (
          <Box
            sx={{
              position: "absolute",
              inset: 0,
              zIndex: 5,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              pointerEvents: "none",
              borderRadius: `${theme.layout.radius.surface}px`,
              border: `2px dashed ${
                dragOver
                  ? theme.palette.primary.main
                  : theme.palette.ui.borderMed
              }`,
              bgcolor: dragOver
                ? alpha(theme.palette.primary.main, 0.08)
                : alpha(theme.palette.background.paper, 0.7),
            }}
          >
            <Typography
              sx={{
                fontSize: 15,
                fontWeight: 600,
                color: dragOver ? "primary.main" : "text.secondary",
              }}
            >
              {t("datasets:label.dropToolHere")}
            </Typography>
          </Box>
        )}
        {visible.length === 0 ? (
          <Box
            role="status"
            sx={{
              height: "100%",
              minHeight: 220,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 2,
              textAlign: "center",
              px: 6,
              border: `1px dashed ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
            }}
          >
            <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
              <TouchAppOutlinedIcon sx={{ fontSize: 20 }} />
            </Box>
            <Typography sx={{ fontSize: 14, fontWeight: 600 }}>
              {filter === "converter"
                ? t("datasets:notebook.noTransformations")
                : filter === "explorer"
                  ? t("datasets:notebook.noExplorations")
                  : t("datasets:label.noExplorersOrConverters")}
            </Typography>
            <Typography
              sx={{ fontSize: 12.5, color: "text.secondary", maxWidth: 420 }}
            >
              {t("datasets:notebook.emptyHint")}
            </Typography>
          </Box>
        ) : (
          scroller && (
            <Virtuoso
              ref={listRef}
              customScrollParent={scroller}
              data={visible}
              increaseViewportBy={600}
              computeItemKey={(_, item) => `${item.step.type}-${item.step.id}`}
              itemContent={(_, { step, index }) => {
                const isHighlighted =
                  highlighted?.id === step.id &&
                  highlighted?.type === step.type;
                const Card =
                  step.type === "explorer" ? ExplorerCard : ConverterCard;
                return (
                  <Box
                    sx={{
                      pb: 3,
                      minHeight:
                        step.type === "explorer" &&
                        step.status === STEP_FINISHED
                          ? EXPLORER_CARD_HEIGHT
                          : undefined,
                    }}
                  >
                    <Card
                      step={step}
                      index={index}
                      highlighted={isHighlighted}
                      onDelete={handleDelete}
                      onStatusChange={handleStatusChange}
                      documentMode={documentMode}
                    />
                  </Box>
                );
              }}
            />
          )
        )}
      </Box>

      <DeleteConfirmationModal
        open={Boolean(explorerToDelete)}
        onClose={() => setExplorerToDelete(null)}
        onConfirm={confirmExplorerDelete}
        content={t("datasets:label.deleteExplorerConfirmation", {
          explorer: deleteName(explorerToDelete?.exploration_type),
        })}
      />
      <DeleteConfirmationModal
        open={Boolean(converterToDelete)}
        onClose={() => setConverterToDelete(null)}
        onConfirm={confirmConverterDelete}
        content={
          <Box>
            <Typography>
              {t("datasets:label.deleteConverterConfirmation", {
                converter: deleteName(converterToDelete?.converter),
              })}
            </Typography>
            <DeleteList items={itemsToDelete} />
          </Box>
        }
      />
    </Box>
  );
}
