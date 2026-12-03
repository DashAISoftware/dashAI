import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ComponentType,
} from "react";
import { Box, IconButton, InputBase, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import ViewListIcon from "@mui/icons-material/ViewList";
import ViewModuleIcon from "@mui/icons-material/ViewModule";
import TransformIcon from "@mui/icons-material/Transform";
import type { TFunction } from "i18next";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import RightBarHeader from "../../threeSectionLayout/panelContainers/RightBarHeader";
import SectionHeader from "../../threeSectionLayout/SectionHeader";
import ToolRow, {
  type NotebookTool,
  type ToolHandlers,
} from "../../notebooks/tool/ToolRow";
import HoverToolInfoView from "../../notebooks/tool/HoverToolInfo";
import ConfigureToolModalView from "../../notebooks/tool/ConfigureToolModal";
import CredentialsDialogView from "../../credentials/CredentialsDialog";
import {
  groupByCategory,
  sortCategories,
} from "../../notebooks/tool/toolCategories";
import { useToolGate as useToolGateJs } from "../../notebooks/tool/useToolGate";
import { startComponentDownload } from "../model/ComponentDownloadControl";
import { evaluateColumnEligibility as evaluateJs } from "../../../utils/columnEligibility";
import { getComponents } from "../../../api/component";
import { useExplorersAndConverters } from "../../notebooks/context/ExplorersAndConvertersContext";
import FormSessionConverterSection from "./FormSessionConverterSection";
import {
  buildStepDisplayNames as buildStepDisplayNamesJs,
  stateToOptions as stateToOptionsJs,
} from "./sessionColumnRefs";
import type {
  PreprocessingStructure,
  SessionStep,
} from "./AppliedConvertersView";

interface SessionDraft {
  preprocessing?: SessionStep[];
  [key: string]: unknown;
}

interface SessionDataset {
  id: number;
  name: string;
  file_path?: string;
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

const evaluateColumnEligibility = evaluateJs as unknown as (
  metadata: unknown,
  columns: DatasetColumn[],
  options: { unknownLabel: string },
) => Eligibility;

const buildStepDisplayNames = buildStepDisplayNamesJs as unknown as (
  steps: SessionStep[],
  meta: Record<string, NotebookTool>,
) => string[];

const stateToOptions = stateToOptionsJs as unknown as (
  state: unknown[] | undefined,
  names: string[],
  t: TFunction,
) => { columnTypes: Record<string, { type?: string; dtype?: string }> };

const HoverToolInfo = HoverToolInfoView as unknown as ComponentType<{
  anchorEl: HTMLElement | null;
  hoveredTool: NotebookTool | null;
  handleMouseLeave: () => void;
}>;

const ConfigureToolModal = ConfigureToolModalView as unknown as ComponentType<{
  open: boolean;
  handleClose: () => void;
  tool: NotebookTool;
  notebook: { file_path?: string; name?: string };
  FormSection: ComponentType<unknown>;
  columnTypes?: Record<string, unknown>;
}>;

const CredentialsDialog = CredentialsDialogView as unknown as ComponentType<{
  open: boolean;
  onClose: () => void;
}>;

const SessionFormSection =
  FormSessionConverterSection as unknown as ComponentType<
    Record<string, unknown>
  >;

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

interface SessionConvertersBarProps {
  newExp: SessionDraft;
  setNewExp: (next: SessionDraft) => void;
  dataset: SessionDataset | null;
  datasetTypes?: Record<string, unknown>;
  structure: PreprocessingStructure | null;
}

export default function SessionConvertersBar({
  newExp,
  setNewExp,
  dataset,
  datasetTypes,
  structure,
}: SessionConvertersBarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const { pendingDropTool, setPendingDropTool } =
    useExplorersAndConverters() as unknown as {
      pendingDropTool: NotebookTool | null;
      setPendingDropTool: (tool: NotebookTool | null) => void;
    };
  const [converters, setConverters] = useState<NotebookTool[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [search, setSearch] = useState("");
  const [viewMode, setViewMode] = useState<"list" | "grid">("list");
  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());
  const [hover, setHover] = useState<{
    anchor: HTMLElement | null;
    tool: NotebookTool | null;
  }>({ anchor: null, tool: null });
  const [selectedTool, setSelectedTool] = useState<NotebookTool | null>(null);
  const [credentialsOpen, setCredentialsOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (
      getComponents({
        selectTypes: ["Converter"],
        dataKind: "dataset",
        inSession: true,
      } as never) as unknown as Promise<NotebookTool[]>
    )
      .then((data) => {
        if (!cancelled) setConverters(Array.isArray(data) ? data : []);
      })
      .catch((error) => {
        console.error("Failed to fetch converters:", error);
        enqueueSnackbar(t("datasets:error.fetchingConverters"), {
          variant: "error",
        });
      })
      .finally(() => {
        if (!cancelled) setLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, [t, enqueueSnackbar]);

  const convertersMeta = useMemo(
    () => Object.fromEntries(converters.map((item) => [item.name, item])),
    [converters],
  );
  const steps = useMemo(
    () => newExp.preprocessing || [],
    [newExp.preprocessing],
  );
  const stepDisplayNames = useMemo(
    () => buildStepDisplayNames(steps, convertersMeta),
    [steps, convertersMeta],
  );
  const finalState = structure?.final;

  const datasetColumns = useMemo<DatasetColumn[]>(() => {
    const { columnTypes } = stateToOptions(finalState, stepDisplayNames, t);
    return Object.entries(columnTypes || {}).map(
      ([columnName, info], index) => ({
        id: index,
        columnName,
        valueType: info.type || t("common:unknown"),
        dataType: info.dtype || t("common:unknown"),
        order: index,
      }),
    );
  }, [finalState, stepDisplayNames, t]);

  const validated = useMemo(
    () =>
      converters.map((converter) => {
        const description =
          converter.description || converter.metadata?.short_description || "";
        if (!datasetColumns.length) {
          return { ...converter, disabled: false, tooltip: description };
        }
        const { validColumns, shortfall, restrictions, restricted } =
          evaluateColumnEligibility(converter.metadata, datasetColumns, {
            unknownLabel: t("common:unknown"),
          });
        let disabled = shortfall !== null;
        let tooltip = description;
        if (shortfall !== null) {
          tooltip += `\n\n${t(
            shortfall.kind === "exact"
              ? "datasets:error.requiresExactColumns"
              : "datasets:error.requiresMinColumns",
            {
              required: shortfall.required,
              available: shortfall.available,
              count: shortfall.required,
            },
          )}`;
        }
        if (validColumns.length === 0 && restricted && restrictions.length) {
          disabled = true;
          tooltip += `\n\n${t(
            "datasets:error.noValidColumnsWithDtypesMentioned",
            { dtypes: restrictions.join(", ") },
          )}`;
        }
        return { ...converter, disabled, tooltip, validColumns };
      }),
    [converters, datasetColumns, t],
  );

  const shown = useMemo(() => {
    const tokens = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!tokens.length) return validated;
    return validated.filter((item) => {
      const name = (item.display_name || item.name || "").toLowerCase();
      return tokens.every((token) => name.includes(token));
    });
  }, [search, validated]);

  const handlers = useMemo<ToolHandlers>(
    () => ({
      onUse: (tool) => {
        setHover({ anchor: null, tool: null });
        setSelectedTool(tool);
      },
      onDownload: (tool) =>
        startDownload({ component: tool, enqueueSnackbar, t }),
      onNeedsCredentials: () => setCredentialsOpen(true),
      onHover: (anchor, tool) => setHover({ anchor, tool }),
    }),
    [enqueueSnackbar, t],
  );

  const droppedTool = useMemo(
    () =>
      pendingDropTool
        ? (validated.find((tool) => tool.name === pendingDropTool.name) ?? null)
        : null,
    [pendingDropTool, validated],
  );
  const clearDrop = useCallback(
    () => setPendingDropTool(null),
    [setPendingDropTool],
  );

  const FormSection = useMemo(() => {
    function Wrapped(sectionProps: Record<string, unknown>) {
      return (
        <SessionFormSection
          {...sectionProps}
          newExp={newExp}
          setNewExp={setNewExp}
          finalState={finalState || []}
          stepDisplayNames={stepDisplayNames}
          filePath={dataset?.file_path}
        />
      );
    }
    return Wrapped;
  }, [newExp, setNewExp, finalState, stepDisplayNames, dataset]);

  const toggleSection = (key: string) =>
    setCollapsed((previous) => {
      const next = new Set(previous);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  const grouped = groupByCategory(shown) as Record<string, NotebookTool[]>;
  const categories = sortCategories(Object.keys(grouped)) as string[];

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
    <Box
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
        title={t("models:sessionConfig.convertersTitle")}
        Icon={TransformIcon}
        actions={viewToggle}
      />
      <Box sx={{ px: 3, pt: 3 }}>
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
            placeholder={t("datasets:label.searchConverters")}
            inputProps={{ "aria-label": t("datasets:label.searchConverters") }}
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
      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", py: 1.5 }}>
        {loaded && categories.length === 0 ? (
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
        ) : (
          categories.map((category) => {
            const tools = [...grouped[category]].sort(byName);
            const isCollapsed = collapsed.has(category);
            return (
              <Box component="section" key={category} sx={{ pb: 1.5 }}>
                <SectionHeader
                  label={category}
                  count={tools.length}
                  onClick={() => toggleSection(category)}
                  expanded={!isCollapsed}
                />
                {!isCollapsed && (
                  <Box
                    component="ul"
                    sx={{
                      listStyle: "none",
                      m: 0,
                      px: 2,
                      pt: 0.5,
                      display: "grid",
                      gap: viewMode === "grid" ? 1.5 : 0.25,
                      gridTemplateColumns:
                        viewMode === "grid"
                          ? "repeat(auto-fill, minmax(116px, 1fr))"
                          : "minmax(0, 1fr)",
                    }}
                  >
                    {tools.map((tool) => (
                      <ToolRow
                        key={tool.name}
                        tool={tool}
                        variant={viewMode}
                        handlers={handlers}
                      />
                    ))}
                  </Box>
                )}
              </Box>
            );
          })
        )}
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
        {t("models:sessionConfig.convertersFooter")}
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
          notebook={{ file_path: dataset?.file_path, name: dataset?.name }}
          FormSection={FormSection as unknown as ComponentType<unknown>}
          columnTypes={datasetTypes}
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
    </Box>
  );
}
