import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import {
  Box,
  ButtonBase,
  IconButton,
  InputBase,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import ViewListIcon from "@mui/icons-material/ViewList";
import ViewModuleIcon from "@mui/icons-material/ViewModule";
import AnalyticsOutlinedIcon from "@mui/icons-material/AnalyticsOutlined";
import TransformIcon from "@mui/icons-material/Transform";
import HandymanOutlinedIcon from "@mui/icons-material/HandymanOutlined";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import SectionHeader from "../threeSectionLayout/SectionHeader";
import ToolRow, { type NotebookTool, type ToolHandlers } from "./tool/ToolRow";
import HoverToolInfoView from "./tool/HoverToolInfo";
import ConfigureToolModalView from "./tool/ConfigureToolModal";
import FormExplorerSection from "./explorerCreation/FormExplorerSection";
import FormConverterSection from "./converterCreation/FormConverterSection";
import ColumnInsights from "./dataset/ColumnInsights";
import CredentialsDialogView from "../credentials/CredentialsDialog";
import { groupByCategory, sortCategories } from "./tool/toolCategories";
import { isToolTourStep } from "./tool/toolTourTarget";
import { useToolGate as useToolGateJs } from "./tool/useToolGate";
import { startComponentDownload } from "../models/model/ComponentDownloadControl";
import { evaluateColumnEligibility as evaluateJs } from "../../utils/columnEligibility";
import { getComponents } from "../../api/component";
import { useTourContext } from "../tour/TourProvider";
import { useExplorersAndConverters } from "./context/ExplorersAndConvertersContext";
import useRovingTabIndex from "../shared/useRovingTabIndex";
import { useDatasetsAndNotebooks } from "../custom/contexts/DatasetsAndNotebooksContext";

interface NotebookRef {
  id: string | number;
  data_kind?: string;
  [key: string]: unknown;
}

interface StepItem {
  type: string;
  status: number;
  converter?: string;
  id?: number;
  parameters?: {
    scope?: { columns?: { columnName: string }[] };
    params?: { algorithm?: string };
  };
}

interface ColumnInfo {
  type?: string;
  dtype?: string;
}

interface DatasetColumn {
  id: number;
  columnName: string;
  valueType: string;
  dataType: string;
  order: number;
}

interface Eligibility {
  validColumns: DatasetColumn[];
  shortfall: { kind: string; required: number; available: number } | null;
  restrictions: string[];
  restricted: boolean;
}

interface TourHandle {
  run?: boolean;
  nextStep?: () => void;
}

const evaluateColumnEligibility = evaluateJs as unknown as (
  metadata: unknown,
  columns: DatasetColumn[],
  options: { unknownLabel: string },
) => Eligibility;

const HoverToolInfo = HoverToolInfoView as unknown as ComponentType<{
  anchorEl: HTMLElement | null;
  hoveredTool: NotebookTool | null;
  handleMouseLeave: () => void;
}>;

const ConfigureToolModal = ConfigureToolModalView as unknown as ComponentType<{
  open: boolean;
  handleClose: () => void;
  tool: NotebookTool;
  notebook: NotebookRef;
  FormSection: ComponentType<unknown>;
}>;

const CredentialsDialog = CredentialsDialogView as unknown as ComponentType<{
  open: boolean;
  onClose: () => void;
}>;

const startDownload = startComponentDownload as unknown as (options: {
  component: NotebookTool;
  enqueueSnackbar: unknown;
  t: unknown;
}) => void;

const useToolGate = useToolGateJs as unknown as (tool: NotebookTool) => {
  resolve: (handlers: {
    onUse?: () => void;
    onDownload?: () => void;
    onNeedsCredentials?: () => void;
  }) => void;
};

const byName = (a: NotebookTool, b: NotebookTool) =>
  (a.display_name || a.name).localeCompare(b.display_name || b.name);

function DatasetInsightsBody() {
  const { t } = useTranslation(["datasets"]);
  const { datasetInfo } = useDatasetsAndNotebooks() as unknown as {
    datasetInfo?: {
      numeric_stats?: Record<string, unknown>;
      text_stats?: Record<string, unknown>;
    } | null;
  };
  if (!datasetInfo) {
    return (
      <Box
        sx={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          p: 6,
        }}
      >
        <Typography
          variant="body2"
          sx={{ color: "text.secondary", textAlign: "center" }}
        >
          {t("datasets:label.selectNotebookToAccessAnalysisTools")}
        </Typography>
      </Box>
    );
  }
  return (
    <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
      <ColumnInsights
        numericStats={datasetInfo.numeric_stats}
        textStats={datasetInfo.text_stats}
      />
    </Box>
  );
}

function ResolveDrop({
  tool,
  handlers,
  onDone,
}: {
  tool: NotebookTool;
  handlers: ToolHandlers;
  onDone: () => void;
}) {
  const gate = useToolGate(tool);
  useEffect(() => {
    gate.resolve({
      onUse: () => handlers.onUse(tool),
      onDownload: () => handlers.onDownload(tool),
      onNeedsCredentials: handlers.onNeedsCredentials,
    });
    onDone();
  }, [tool.name]);
  return null;
}

const SWITCH_ICON_SIZE = 16;
const SWITCH_GAP = 5;

function ModeSwitch({
  value,
  onChange,
  explorers,
  converters,
}: {
  value: number;
  onChange: (value: number) => void;
  explorers: number;
  converters: number;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const options: {
    label: string;
    count: number;
    Icon: ComponentType<{ sx?: object }>;
    tour: string;
  }[] = [
    {
      label: t("datasets:label.explore"),
      count: explorers,
      Icon: AnalyticsOutlinedIcon,
      tour: "explorers-tab",
    },
    {
      label: t("datasets:label.convert"),
      count: converters,
      Icon: TransformIcon,
      tour: "converters-tab",
    },
  ];
  const listRef = useRef<HTMLDivElement | null>(null);
  const [showIcons, setShowIcons] = useState(true);
  const labels = options.map((option) => option.label).join("|");
  const itemProps = useRovingTabIndex({
    count: options.length,
    activeIndex: value,
    onSelect: onChange,
  });

  useLayoutEffect(() => {
    const list = listRef.current;
    if (!list) return undefined;
    const measure = () => {
      const tabs = Array.from(
        list.querySelectorAll<HTMLElement>('[role="tab"]'),
      );
      const fits = tabs.every((tab) => {
        const label = tab.querySelector<HTMLElement>("[data-switch-label]");
        const count = tab.querySelector<HTMLElement>("[data-switch-count]");
        if (!label || !count) return true;
        const needed =
          SWITCH_ICON_SIZE +
          SWITCH_GAP * 2 +
          label.scrollWidth +
          count.offsetWidth;
        return needed <= tab.clientWidth;
      });
      setShowIcons(fits);
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(list);
    return () => observer.disconnect();
  }, [labels, explorers, converters]);

  return (
    <Box
      ref={listRef}
      role="tablist"
      sx={{
        display: "grid",
        gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
        gap: 0.5,
        p: 0.5,
        borderRadius: `${theme.layout.radius.control}px`,
        bgcolor: "background.box",
        border: `1px solid ${theme.palette.ui.borderMed}`,
      }}
    >
      {options.map(({ label, count, Icon, tour }, index) => {
        const active = value === index;
        return (
          <ButtonBase
            key={tour}
            {...itemProps(index)}
            role="tab"
            aria-selected={active}
            data-tour={tour}
            onClick={() => onChange(index)}
            sx={{
              height: 30,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: `${SWITCH_GAP}px`,
              minWidth: 0,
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
            {showIcons && <Icon sx={{ fontSize: SWITCH_ICON_SIZE }} />}
            <Box
              component="span"
              data-switch-label
              sx={{
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {label}
            </Box>
            <Box
              component="span"
              data-switch-count
              sx={{
                flexShrink: 0,
                fontFamily: '"Geist Mono", monospace',
                fontSize: 11,
                opacity: 0.75,
              }}
            >
              {count}
            </Box>
          </ButtonBase>
        );
      })}
    </Box>
  );
}

function ToolSection({
  title,
  tools,
  variant,
  handlers,
  collapsed,
  onToggle,
}: {
  title: string;
  tools: NotebookTool[];
  variant: "list" | "grid";
  handlers: ToolHandlers;
  collapsed: boolean;
  onToggle: () => void;
}) {
  return (
    <Box component="section" sx={{ pb: 1.5 }}>
      <SectionHeader
        label={title}
        count={tools.length}
        onClick={onToggle}
        expanded={!collapsed}
      />
      {!collapsed && (
        <Box
          component="ul"
          sx={{
            listStyle: "none",
            m: 0,
            px: 2,
            pt: 0.5,
            display: "grid",
            gap: variant === "grid" ? 1.5 : 0.25,
            gridTemplateColumns:
              variant === "grid"
                ? "repeat(auto-fill, minmax(116px, 1fr))"
                : "minmax(0, 1fr)",
          }}
        >
          {tools.map((tool) => (
            <ToolRow
              key={tool.name}
              tool={tool}
              variant={variant}
              handlers={handlers}
            />
          ))}
        </Box>
      )}
    </Box>
  );
}

interface RightBarProps {
  notebook?: NotebookRef | null;
  onToggle?: () => void;
}

export default function RightBar({ notebook }: RightBarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext() as unknown as TourHandle | null;
  const {
    explorersAndConverters,
    columnTypes,
    pendingDropTool,
    setPendingDropTool,
  } = useExplorersAndConverters() as unknown as {
    explorersAndConverters: StepItem[];
    columnTypes: Record<string, ColumnInfo>;
    pendingDropTool: NotebookTool | null;
    setPendingDropTool: (tool: NotebookTool | null) => void;
  };
  const [activeTab, setActiveTab] = useState(0);
  const [search, setSearch] = useState("");
  const [viewMode, setViewMode] = useState<"list" | "grid">("list");
  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());
  const [explorers, setExplorers] = useState<NotebookTool[]>([]);
  const [converters, setConverters] = useState<NotebookTool[]>([]);
  const [hover, setHover] = useState<{
    anchor: HTMLElement | null;
    tool: NotebookTool | null;
  }>({ anchor: null, tool: null });
  const [selectedTool, setSelectedTool] = useState<NotebookTool | null>(null);
  const [credentialsOpen, setCredentialsOpen] = useState(false);
  const dataKind = notebook?.data_kind ?? "dataset";

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = (await getComponents({
          selectTypes: ["Converter", "Explorer"],
          dataKind,
        } as never)) as unknown as NotebookTool[];
        if (cancelled) return;
        setConverters(data.filter((item) => item.type === "Converter"));
        setExplorers(data.filter((item) => item.type === "Explorer"));
      } catch (error) {
        enqueueSnackbar(t("datasets:error.fetchingExplorersConverters"), {
          variant: "error",
        });
        console.error("Failed to fetch explorers/converters:", error);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t, dataKind, enqueueSnackbar]);

  useEffect(() => setSearch(""), [notebook?.id]);

  const datasetColumns = useMemo<DatasetColumn[]>(
    () =>
      Object.entries(columnTypes ?? {}).map(([columnName, info], index) => ({
        id: index,
        columnName,
        valueType: info.type || t("common:unknown"),
        dataType: info.dtype || t("common:unknown"),
        order: index,
      })),
    [columnTypes, t],
  );

  const finishedConverters = useMemo(
    () =>
      explorersAndConverters.filter(
        (item) => item.type === "converter" && item.status === 3,
      ),
    [explorersAndConverters],
  );

  const requirementMessage = useCallback(
    (shortfall: NonNullable<Eligibility["shortfall"]>) =>
      t(
        shortfall.kind === "exact"
          ? "datasets:error.requiresExactColumns"
          : "datasets:error.requiresMinColumns",
        {
          required: shortfall.required,
          available: shortfall.available,
          count: shortfall.required,
        },
      ),
    [t],
  );

  const validatedExplorers = useMemo(
    () =>
      explorers.map((explorer) => {
        if (!datasetColumns.length)
          return { ...explorer, disabled: false, tooltip: "", notebook };
        const metadata = explorer.metadata ?? {};
        const requiresClass = metadata.requires_converter_class as
          string | undefined;
        const matching = requiresClass
          ? finishedConverters
              .filter((item) => item.converter === requiresClass)
              .sort((a, b) => (b.id || 0) - (a.id || 0))
          : [];
        let candidates = datasetColumns;
        if (
          metadata.restricts_to_converter_columns &&
          requiresClass &&
          matching[0]
        ) {
          const names = new Set(
            (matching[0].parameters?.scope?.columns ?? []).map(
              (column) => column.columnName,
            ),
          );
          candidates = datasetColumns.filter((column) =>
            names.has(column.columnName),
          );
        }
        const { validColumns, shortfall, restrictions, restricted } =
          evaluateColumnEligibility(metadata, candidates, {
            unknownLabel: t("common:unknown"),
          });
        let disabled = shortfall !== null;
        let tooltip = explorer.description || metadata.short_description || "";
        if (shortfall !== null) {
          if (validColumns.length === 0)
            tooltip += `\n\n${t("datasets:error.noValidColumnsForExplorer")}`;
          tooltip += `\n\n${requirementMessage(shortfall)}`;
        }
        if (
          validColumns.length === 0 &&
          restricted &&
          restrictions.length > 0
        ) {
          disabled = true;
          tooltip += `\n\n${t(
            "datasets:error.noValidColumnsWithDtypesMentioned",
            {
              dtypes: restrictions.join(", "),
            },
          )}`;
        }
        if (requiresClass) {
          if (matching.length === 0) {
            disabled = true;
            tooltip += `\n\n${t("datasets:error.requiresConverter", {
              converterClass: requiresClass,
            })}`;
          } else {
            const required = (
              metadata.requires_algorithm as string | undefined
            )?.toLowerCase();
            if (required) {
              const used = (
                matching[0].parameters?.params?.algorithm?.toLowerCase() ?? ""
              ).replace(/clustering$/, "");
              if (used !== required) {
                disabled = true;
                tooltip += `\n\n${t("datasets:error.requiresAlgorithm", {
                  algorithm: required,
                })}`;
              }
            }
          }
        }
        return { ...explorer, disabled, tooltip, validColumns, notebook };
      }),
    [
      explorers,
      datasetColumns,
      finishedConverters,
      notebook,
      t,
      requirementMessage,
    ],
  );

  const validatedConverters = useMemo(
    () =>
      converters.map((converter) => {
        if (!datasetColumns.length)
          return { ...converter, disabled: false, tooltip: "", notebook };
        const metadata = converter.metadata ?? {};
        const { validColumns, shortfall, restrictions, restricted } =
          evaluateColumnEligibility(metadata, datasetColumns, {
            unknownLabel: t("common:unknown"),
          });
        let disabled = shortfall !== null;
        let tooltip = converter.description || metadata.short_description || "";
        if (shortfall !== null)
          tooltip += `\n\n${requirementMessage(shortfall)}`;
        if (
          validColumns.length === 0 &&
          restricted &&
          restrictions.length > 0
        ) {
          disabled = true;
          tooltip += `\n\n${t(
            "datasets:error.noValidColumnsWithDtypesMentioned",
            {
              dtypes: restrictions.join(", "),
            },
          )}`;
        }
        return { ...converter, disabled, tooltip, validColumns, notebook };
      }),
    [converters, datasetColumns, notebook, t, requirementMessage],
  );

  const filterTools = useCallback(
    (items: NotebookTool[]) => {
      const tokens = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
      if (!tokens.length) return items;
      const text = (value: unknown) => (typeof value === "string" ? value : "");
      return items
        .map((item) => {
          const name = (
            text(item.metadata?.display_name) ||
            text(item.display_name) ||
            text(item.name)
          ).toLowerCase();
          const description = (
            text(item.metadata?.short_description) || text(item.description)
          ).toLowerCase();
          const rank = tokens.every((token) => name.includes(token))
            ? 1
            : tokens.every((token) => `${name} ${description}`.includes(token))
              ? 2
              : 0;
          return { item, rank };
        })
        .filter(({ rank }) => rank > 0)
        .sort((a, b) => a.rank - b.rank)
        .map(({ item }) => item);
    },
    [search],
  );

  const shownExplorers = useMemo(
    () => filterTools(validatedExplorers),
    [filterTools, validatedExplorers],
  );
  const shownConverters = useMemo(
    () => filterTools(validatedConverters),
    [filterTools, validatedConverters],
  );

  const handleUse = useCallback(
    (tool: NotebookTool) => {
      setHover({ anchor: null, tool: null });
      setSelectedTool(tool);
      if (isToolTourStep(tourContext, tool))
        setTimeout(() => tourContext?.nextStep?.(), 500);
    },
    [tourContext],
  );

  const handlers = useMemo<ToolHandlers>(
    () => ({
      onUse: handleUse,
      onDownload: (tool) =>
        startDownload({ component: tool, enqueueSnackbar, t }),
      onNeedsCredentials: () => setCredentialsOpen(true),
      onHover: (anchor, tool) => setHover({ anchor, tool }),
    }),
    [handleUse, enqueueSnackbar, t],
  );

  const droppedTool = useMemo(
    () =>
      pendingDropTool
        ? ([...validatedExplorers, ...validatedConverters].find(
            (tool) => tool.name === pendingDropTool.name,
          ) ?? null)
        : null,
    [pendingDropTool, validatedExplorers, validatedConverters],
  );

  const clearDrop = useCallback(
    () => setPendingDropTool(null),
    [setPendingDropTool],
  );

  const changeTab = (value: number) => {
    setActiveTab(value);
    if (tourContext?.run) setTimeout(() => tourContext.nextStep?.(), 500);
  };

  const toggleSection = (key: string) =>
    setCollapsed((previous) => {
      const next = new Set(previous);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  const renderGroups = (tools: NotebookTool[], prefix: string): ReactNode => {
    const grouped = groupByCategory(tools) as Record<string, NotebookTool[]>;
    return (sortCategories(Object.keys(grouped)) as string[]).map(
      (category) => {
        const key = `${prefix}:${category}`;
        return (
          <ToolSection
            key={key}
            title={category}
            tools={[...grouped[category]].sort(byName)}
            variant={viewMode}
            handlers={handlers}
            collapsed={collapsed.has(key)}
            onToggle={() => toggleSection(key)}
          />
        );
      },
    );
  };

  const searching = search.trim().length > 0;
  const empty = (
    <Typography
      sx={{
        px: 4,
        py: 6,
        fontSize: 12.5,
        color: "text.secondary",
        textAlign: "center",
      }}
    >
      {t("datasets:label.noToolsMatched")}
    </Typography>
  );

  let body: ReactNode;
  if (searching) {
    const sections: ReactNode[] = [];
    if (shownExplorers.length)
      sections.push(
        <Box key="explore">
          <Typography
            sx={{
              px: 4,
              pt: 2,
              pb: 1,
              fontSize: 12,
              fontWeight: 600,
              color: "text.secondary",
            }}
          >
            {t("datasets:label.explore")}
          </Typography>
          {renderGroups(shownExplorers, "explore")}
        </Box>,
      );
    if (shownConverters.length)
      sections.push(
        <Box key="convert">
          <Typography
            sx={{
              px: 4,
              pt: 2,
              pb: 1,
              fontSize: 12,
              fontWeight: 600,
              color: "text.secondary",
            }}
          >
            {t("datasets:label.convert")}
          </Typography>
          {renderGroups(shownConverters, "convert")}
        </Box>,
      );
    body = sections.length ? sections : empty;
  } else {
    const tools = activeTab === 0 ? shownExplorers : shownConverters;
    body = tools.length
      ? renderGroups(tools, activeTab === 0 ? "explore" : "convert")
      : empty;
  }

  const viewToggle = (
    <Box sx={{ display: "flex", gap: 0.25 }}>
      {(
        [
          ["list", ViewListIcon, t("datasets:label.listView")],
          ["grid", ViewModuleIcon, t("datasets:label.gridView")],
        ] as const
      ).map(([mode, Icon, label]) => (
        <Tooltip key={mode} title={label}>
          <IconButton
            size="small"
            aria-label={label}
            aria-pressed={viewMode === mode}
            onClick={() => setViewMode(mode)}
            sx={{
              borderRadius: `${theme.layout.radius.control}px`,
              color: viewMode === mode ? "primary.main" : "text.secondary",
              bgcolor:
                viewMode === mode
                  ? alpha(theme.palette.primary.main, 0.1)
                  : "transparent",
            }}
          >
            <Icon sx={{ fontSize: 18 }} />
          </IconButton>
        </Tooltip>
      ))}
    </Box>
  );

  return (
    <SideBar>
      <Box
        className="right-bar-container"
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
          width: "100%",
          overflow: "hidden",
        }}
      >
        <RightBarHeader
          title={t("datasets:label.analysisTools")}
          Icon={HandymanOutlinedIcon}
          actions={notebook ? viewToggle : undefined}
        />
        {notebook ? (
          <>
            <Box
              sx={{
                px: 3,
                pt: 3,
                display: "flex",
                flexDirection: "column",
                gap: 2,
              }}
            >
              <ModeSwitch
                value={activeTab}
                onChange={changeTab}
                explorers={validatedExplorers.length}
                converters={validatedConverters.length}
              />
              <Box
                sx={{
                  height: 32,
                  display: "flex",
                  alignItems: "center",
                  gap: 1.5,
                  pl: 2.5,
                  pr: 0.5,
                  borderRadius: `${theme.layout.radius.control}px`,
                  border: `1px solid ${theme.palette.ui.borderMed}`,
                  bgcolor: "background.box",
                  "&:focus-within": {
                    bgcolor: "background.paper",
                    borderColor: theme.palette.primary.main,
                  },
                }}
              >
                <SearchIcon sx={{ fontSize: 16, color: "text.secondary" }} />
                <InputBase
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Escape" && search) {
                      event.stopPropagation();
                      setSearch("");
                    }
                  }}
                  placeholder={t("datasets:label.searchExplorersConverters")}
                  inputProps={{
                    "aria-label": t("datasets:label.searchExplorersConverters"),
                  }}
                  sx={{ flex: 1, minWidth: 0, fontSize: 12.5 }}
                />
                {search && (
                  <IconButton
                    size="small"
                    aria-label={t("common:clearSearch")}
                    onClick={() => setSearch("")}
                  >
                    <CloseIcon sx={{ fontSize: 15 }} />
                  </IconButton>
                )}
              </Box>
            </Box>
            <Box
              className="explorer-converter-box"
              sx={{ flex: 1, minHeight: 0, overflowY: "auto", py: 1.5 }}
            >
              {body}
            </Box>
            <Typography
              sx={{
                flexShrink: 0,
                px: 4,
                py: 2,
                fontSize: 11.5,
                color: "text.secondary",
                borderTop: `1px solid ${theme.palette.divider}`,
              }}
            >
              {t("common:hoverToolForDescription")}
            </Typography>
            <HoverToolInfo
              anchorEl={hover.anchor}
              hoveredTool={hover.tool}
              handleMouseLeave={() => setHover({ anchor: null, tool: null })}
            />
            {selectedTool && (
              <ConfigureToolModal
                open
                handleClose={() => setSelectedTool(null)}
                tool={selectedTool}
                notebook={notebook}
                FormSection={
                  (selectedTool.type === "Converter"
                    ? FormConverterSection
                    : FormExplorerSection) as unknown as ComponentType<unknown>
                }
              />
            )}
            {droppedTool && (
              <ResolveDrop
                tool={droppedTool}
                handlers={handlers}
                onDone={clearDrop}
              />
            )}
            <CredentialsDialog
              open={credentialsOpen}
              onClose={() => setCredentialsOpen(false)}
            />
          </>
        ) : (
          <DatasetInsightsBody />
        )}
      </Box>
    </SideBar>
  );
}
