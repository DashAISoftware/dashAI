import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type Context,
  type ReactNode,
} from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import {
  Box,
  IconButton,
  MenuItem,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import AddIcon from "@mui/icons-material/Add";
import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import EditOutlinedIcon from "@mui/icons-material/EditOutlined";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import FileCopyOutlinedIcon from "@mui/icons-material/FileCopyOutlined";
import PlaylistAddIcon from "@mui/icons-material/PlaylistAdd";
import TextSnippetOutlinedIcon from "@mui/icons-material/TextSnippetOutlined";
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";
import {
  MaterialReactTable,
  useMaterialReactTable,
  type MRT_ColumnDef,
} from "material-react-table";
import ModuleContainer from "../../../components/layout/ModuleContainer";
import LeftPanel from "../../../components/threeSectionLayout/panels/LeftPanel";
import CenterPanel from "../../../components/threeSectionLayout/panels/CenterPanel";
import RightPanel from "../../../components/threeSectionLayout/panels/RightPanel";
import SideBar from "../../../components/threeSectionLayout/panelContainers/SideBar";
import RightBarEmpty from "../../../components/threeSectionLayout/panelContainers/RightBarEmpty";
import RightBarHeader from "../../../components/threeSectionLayout/panelContainers/RightBarHeader";
import SessionBar from "../../../components/generative/SessionBar";
import RAGBackCrumb from "../../../components/generative/RAG/RAGBackCrumb";
import DeleteConfirmationModal from "../../../components/threeSectionLayout/DeleteConfirmationModal";
import PromptLibraryCreateModal from "../../../components/generative/RAG/PromptLibraryCreateModal";
import PromptLibraryEditModal from "../../../components/generative/RAG/PromptLibraryEditModal";
import { useGenerativeSlice } from "../../../components/generative/generativeTypes";
import { ThreePanelLayoutContext } from "../../../components/threeSectionLayout/panels/ThreePanelLayoutContext";
import Callout from "../../../components/shared/Callout";
import DashButton from "../../../components/shared/DashButton";
import LoadingText from "../../../components/shared/LoadingText";
import EmptyStateMark from "../../../components/shared/logo/EmptyStateMark";
import { logoPatternSx } from "../../../components/shared/logo/logoPatternSx";
import { TagChip } from "../../../components/shared/TagChip";
import { FormSchemaProvider } from "../../../contexts/schema";
import { TourProvider } from "../../../components/tour/TourProvider";
import { TOUR_KEYS } from "../../../constants/tours";
import { useTaskDisplayName } from "../../../hooks/generative/useTaskDisplayName";
import { useThreePanelLayout } from "../../../hooks/useThreePanelsLayout";
import { RAG_WORKFLOW_NAME } from "../../../constants/generativeWorkflows";
import {
  deleteRAGPrompt,
  forkRAGPrompt,
  getLibraryPrompts,
  type IPromptSession,
  type IRAGPrompt,
} from "../../../api/rag";
import { getChildComponents } from "../../../api/component";
import { getApiErrorMessage } from "../../../utils/apiError";
import { useTableLocalization } from "../../../utils/useTableLocalization";
import { renderTemplateWithHighlights } from "../RAGSession/components/sectionUtils";
import {
  BASE_PROMPT_PARENT,
  getPromptDisplayName,
  resolveStoredPromptTemplate,
  storedPromptLanguages,
  storedPromptShape,
} from "../../../components/generative/RAG/promptSchema";
import SubtitleMark from "../../../components/shared/logo/SubtitleMark";
import LoadingMark from "../../../components/shared/logo/LoadingMark";

type PromptRow = IRAGPrompt;
type DeleteMode = "detach" | "cascade";
type PendingDelete = PromptRow & { sessions: IPromptSession[] };

interface LanguageChoice {
  promptId: number;
  language: string;
}

const LayoutContext = ThreePanelLayoutContext as unknown as Context<
  ReturnType<typeof useThreePanelLayout>
>;

const highlightTemplate = renderTemplateWithHighlights as unknown as (
  template: string,
  colors: { bg: string; text: string },
  fontFamily: string,
) => ReactNode;

const apiErrorMessage = getApiErrorMessage as unknown as (
  error: unknown,
  fallback: string,
) => string;

const readShape = storedPromptShape as unknown as (
  parameters: IRAGPrompt["parameters"] | undefined,
) => { usesTemplates: boolean; language: string | null };

const readLanguages = storedPromptLanguages as unknown as (
  parameters: IRAGPrompt["parameters"] | undefined,
) => string[];

const readTemplate = resolveStoredPromptTemplate as unknown as (
  parameters: IRAGPrompt["parameters"] | undefined,
  language: string | null,
) => string;

const promptComponentLabel = getPromptDisplayName as unknown as (
  component: unknown,
) => string;

function BarSection({
  title,
  count,
  children,
}: {
  title: string;
  count?: number;
  children: ReactNode;
}) {
  return (
    <Box component="section" aria-label={title}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 1.5 }}>
        <Typography
          variant="sectionLabel"
          component="h3"
          color="text.secondary"
          sx={{ flex: 1, minWidth: 0 }}
        >
          <SubtitleMark inline />
          {title}
        </Typography>
        {count !== undefined && (
          <Typography
            variant="code"
            component="span"
            sx={{
              color: "text.secondary",
            }}
          >
            {count}
          </Typography>
        )}
      </Box>
      {children}
    </Box>
  );
}

function CenteredState({ children }: { children: ReactNode }) {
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
        py: 8,
        px: 4,
        textAlign: "center",
        color: "text.secondary",
      }}
    >
      {children}
    </Box>
  );
}

export default function RAGPromptsPage() {
  const navigate = useNavigate();
  const { t } = useTranslation(["generative", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const theme = useTheme();
  const localization = useTableLocalization();
  const threePanelLayout = useThreePanelLayout({ storageKey: "generative" });
  const { sessions, deleteSessionById, fetchSessions } = useGenerativeSlice();
  const ragTitle = useTaskDisplayName(RAG_WORKFLOW_NAME) as string;

  const [prompts, setPrompts] = useState<PromptRow[]>([]);
  const [componentLabels, setComponentLabels] = useState<
    Record<string, string>
  >({});
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [createTemplate, setCreateTemplate] = useState("");
  const [createType, setCreateType] = useState("");
  const [createSubtype, setCreateSubtype] = useState("");
  const [editOpen, setEditOpen] = useState(false);
  const [editPromptId, setEditPromptId] = useState<number | null>(null);
  const [pendingDelete, setPendingDelete] = useState<PendingDelete | null>(
    null,
  );
  const [deleting, setDeleting] = useState(false);
  const [typeFilter, setTypeFilter] = useState("");
  const [subtypeFilter, setSubtypeFilter] = useState("");
  const [languageChoice, setLanguageChoice] = useState<LanguageChoice | null>(
    null,
  );

  const untitled = t("generative:rag.prompt.library.untitled");
  const promptName = useCallback(
    (prompt: PromptRow | null | undefined) => prompt?.name || untitled,
    [untitled],
  );
  const typeLabel = useCallback(
    (type: string) =>
      t(`generative:rag.prompt.library.types.${type}`, { defaultValue: type }),
    [t],
  );
  const subtypeLabel = useCallback(
    (subtype: string) =>
      t(`generative:rag.prompt.library.subtypes.${subtype}`, {
        defaultValue: subtype,
      }),
    [t],
  );

  const load = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    try {
      setPrompts(await getLibraryPrompts());
    } catch (error) {
      console.error("Failed to load prompt library:", error);
      setLoadFailed(true);
      enqueueSnackbar(t("generative:rag.prompt.library.loadError"), {
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [enqueueSnackbar, t]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    let cancelled = false;
    getChildComponents(BASE_PROMPT_PARENT, true)
      .then((list) => {
        if (cancelled) return;
        const labels: Record<string, string> = {};
        list.forEach((component) => {
          labels[component.name] =
            promptComponentLabel(component) || component.name;
        });
        setComponentLabels(labels);
      })
      .catch((error) => {
        console.error("Failed to load prompt components:", error);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const selected = useMemo(
    () => prompts.find((prompt) => prompt.id === selectedId) ?? null,
    [prompts, selectedId],
  );

  const storedShape = readShape(selected?.parameters);
  const templateLanguages = storedShape.usesTemplates
    ? readLanguages(selected?.parameters)
    : [];
  const configuredLanguage =
    storedShape.language && templateLanguages.includes(storedShape.language)
      ? storedShape.language
      : (templateLanguages[0] ?? null);
  const pickedLanguage =
    selected && languageChoice?.promptId === selected.id
      ? languageChoice.language
      : null;
  const visibleLanguage =
    pickedLanguage && templateLanguages.includes(pickedLanguage)
      ? pickedLanguage
      : configuredLanguage;
  const visibleTemplate = readTemplate(selected?.parameters, visibleLanguage);

  const typeOptions = useMemo(
    () => [
      ...new Set(
        prompts
          .map((prompt) => prompt.prompt_type)
          .filter((type): type is string => Boolean(type)),
      ),
    ],
    [prompts],
  );

  const subtypeOptions = useMemo(
    () => [
      ...new Set(
        prompts
          .filter((prompt) => !typeFilter || prompt.prompt_type === typeFilter)
          .map((prompt) => prompt.prompt_subtype)
          .filter((subtype): subtype is string => Boolean(subtype)),
      ),
    ],
    [prompts, typeFilter],
  );

  const filteredPrompts = useMemo(
    () =>
      prompts.filter(
        (prompt) =>
          (!typeFilter || prompt.prompt_type === typeFilter) &&
          (!subtypeFilter || prompt.prompt_subtype === subtypeFilter),
      ),
    [prompts, typeFilter, subtypeFilter],
  );

  const handleTypeFilterChange = (value: string) => {
    setTypeFilter(value);
    setSubtypeFilter("");
  };

  const handleCreated = useCallback(
    async (promptId: number) => {
      await load();
      setTypeFilter("");
      setSubtypeFilter("");
      setSelectedId(promptId);
    },
    [load],
  );

  const handleNewPrompt = () => {
    setCreateTemplate("");
    setCreateType("");
    setCreateSubtype("");
    setCreateOpen(true);
  };

  const handleUseAsBase = () => {
    if (!selected) return;
    setCreateTemplate(visibleTemplate);
    setCreateType(selected.prompt_type ?? "");
    setCreateSubtype(selected.prompt_subtype ?? "");
    setCreateOpen(true);
  };

  const handleCopyTemplate = async () => {
    if (!visibleTemplate) return;
    try {
      await navigator.clipboard.writeText(visibleTemplate);
      enqueueSnackbar(t("generative:rag.prompt.library.copied"), {
        variant: "success",
      });
    } catch (error) {
      console.error("Failed to copy prompt template:", error);
      enqueueSnackbar(t("generative:rag.prompt.library.copyError"), {
        variant: "error",
      });
    }
  };

  const handleEdit = useCallback((prompt: PromptRow) => {
    setEditPromptId(prompt.id);
    setEditOpen(true);
  }, []);

  const handleDuplicate = useCallback(
    async (prompt: PromptRow) => {
      if (!prompt?.is_default) return;
      const sourceName = promptName(prompt);
      const knownIds = new Set(prompts.map((item) => item.id));
      try {
        const created = await forkRAGPrompt(prompt.id, {
          name: `${sourceName}${t("generative:rag.prompt.library.copySuffix")}`,
        });
        await load();
        setTypeFilter("");
        setSubtypeFilter("");
        setSelectedId(created.id);
        setEditPromptId(created.id);
        setEditOpen(true);
        fetchSessions?.();
        const createdNow = !knownIds.has(created.id);
        enqueueSnackbar(
          createdNow
            ? t("generative:rag.prompt.library.duplicated")
            : t("generative:rag.prompt.library.duplicateExisting", {
                name: created.name || sourceName,
              }),
          { variant: createdNow ? "success" : "info" },
        );
      } catch (error) {
        console.error("Failed to duplicate prompt:", error);
        enqueueSnackbar(
          apiErrorMessage(
            error,
            t("generative:rag.prompt.library.createError"),
          ),
          { variant: "error" },
        );
      }
    },
    [prompts, load, t, enqueueSnackbar, fetchSessions, promptName],
  );

  const handleEditSaved = useCallback(
    async (promptId: number) => {
      await load();
      setSelectedId(promptId);
      fetchSessions?.();
    },
    [load, fetchSessions],
  );

  const handleDelete = async (mode?: DeleteMode) => {
    const prompt = pendingDelete;
    if (!prompt) return;
    setDeleting(true);
    try {
      await deleteRAGPrompt(prompt.id, mode === "cascade", mode === "detach");
      setPendingDelete(null);
      setPrompts((previous) =>
        previous.filter((item) => item.id !== prompt.id),
      );
      if (selectedId === prompt.id) setSelectedId(null);
      fetchSessions?.();
      enqueueSnackbar(t("generative:rag.prompt.library.deleted"), {
        variant: "success",
      });
    } catch (error) {
      const response = (
        error as {
          response?: {
            status?: number;
            data?: { detail?: { sessions?: IPromptSession[] } };
          };
        }
      ).response;
      const sessionsUsing = response?.data?.detail?.sessions;
      if (
        response?.status === 409 &&
        Array.isArray(sessionsUsing) &&
        sessionsUsing.length > 0
      ) {
        setPendingDelete({ ...prompt, sessions: sessionsUsing });
        return;
      }
      console.error("Failed to delete prompt:", error);
      enqueueSnackbar(
        apiErrorMessage(error, t("generative:rag.prompt.library.deleteError")),
        { variant: "error" },
      );
    } finally {
      setDeleting(false);
    }
  };

  const pendingDeleteSessions = pendingDelete?.sessions ?? [];
  const hasSessions = pendingDeleteSessions.length > 0;

  const deleteWarning = hasSessions
    ? t("generative:rag.prompt.library.deleteOptionsHelp", {
        sessions: pendingDeleteSessions
          .map((session) => session.name)
          .join(", "),
      })
    : t("generative:rag.prompt.library.deleteWarning");

  const placeholderColors = useMemo(
    () => ({
      bg: theme.palette.placeholder.bg,
      text: theme.palette.placeholder.text,
    }),
    [theme],
  );

  const columns = useMemo<MRT_ColumnDef<PromptRow>[]>(
    () => [
      {
        id: "name",
        header: t("common:name"),
        size: 140,
        minSize: 120,
        accessorFn: (prompt) => promptName(prompt),
        Cell: ({ row }) => (
          <Typography
            variant="subtitle1"
            title={promptName(row.original)}
            sx={{
              fontWeight: 500,
              lineHeight: 1.35,
              whiteSpace: "normal",
              overflowWrap: "anywhere",
              display: "-webkit-box",
              WebkitLineClamp: 2,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }}
          >
            {promptName(row.original)}
          </Typography>
        ),
      },
      {
        id: "prompt_type",
        header: t("generative:rag.prompt.library.filterType"),
        size: 176,
        minSize: 140,
        accessorFn: (prompt) =>
          [
            prompt.prompt_type ? typeLabel(prompt.prompt_type) : "",
            prompt.prompt_subtype ? subtypeLabel(prompt.prompt_subtype) : "",
          ].join(" "),
        Cell: ({ row }) => {
          const { prompt_type: type, prompt_subtype: subtype } = row.original;
          if (!type && !subtype) return null;
          return (
            <Box
              sx={{
                display: "flex",
                flexWrap: "wrap",
                gap: 1,
                minWidth: 0,
                py: 0.25,
              }}
            >
              {type && <TagChip label={typeLabel(type)} />}
              {subtype && <TagChip label={subtypeLabel(subtype)} />}
            </Box>
          );
        },
      },
      {
        id: "origin",
        header: t("generative:rag.prompt.library.origin"),
        enableSorting: false,
        size: 108,
        minSize: 100,
        Cell: ({ row }) => {
          if (row.original.is_default) {
            return (
              <TagChip label={t("generative:rag.prompt.library.builtin")} />
            );
          }
          if (row.original.is_library) {
            return (
              <TagChip
                label={t("generative:rag.prompt.library.library")}
                tone={theme.palette.primary.main}
              />
            );
          }
          return null;
        },
      },
      {
        id: "sessions",
        header: t("generative:rag.prompt.library.sessions"),
        accessorFn: (prompt) => (prompt.sessions ?? []).length,
        size: 106,
        minSize: 100,
        maxSize: 140,
        Cell: ({ row }) => {
          const count = (row.original.sessions ?? []).length;
          return (
            <Typography
              variant="subtitle2"
              component="span"
              aria-label={t("generative:rag.prompt.library.sessionCount", {
                count,
              })}
              sx={{
                fontFamily: "fontFamilyMono",
                fontWeight: count > 0 ? 600 : 400,
                color: count > 0 ? "text.primary" : "text.secondary",
              }}
            >
              {count}
            </Typography>
          );
        },
      },
      {
        id: "actions",
        header: t("common:actions"),
        enableSorting: false,
        size: 112,
        minSize: 100,
        Cell: ({ row }) => {
          const prompt = row.original;
          const name = promptName(prompt);
          const action = (
            key: string,
            label: string,
            icon: ReactNode,
            onClick: () => void,
            danger = false,
          ) => (
            <Tooltip key={key} title={label}>
              <IconButton
                size="small"
                aria-label={`${label}: ${name}`}
                onClick={(event) => {
                  event.stopPropagation();
                  onClick();
                }}
                sx={{
                  color: "text.secondary",
                  "&:hover": {
                    color: danger ? "error.main" : "text.primary",
                    bgcolor: danger
                      ? alpha(theme.palette.error.main, 0.08)
                      : undefined,
                  },
                }}
              >
                {icon}
              </IconButton>
            </Tooltip>
          );
          return (
            <Stack direction="row" spacing={0.25} alignItems="center">
              {action(
                "view",
                t("generative:rag.prompt.library.view"),
                <VisibilityOutlinedIcon fontSize="small" />,
                () => setSelectedId(prompt.id),
              )}
              {prompt.is_library &&
                !prompt.is_default &&
                action(
                  "edit",
                  t("generative:rag.prompt.library.edit"),
                  <EditOutlinedIcon fontSize="small" />,
                  () => handleEdit(prompt),
                )}
              {prompt.is_default &&
                action(
                  "duplicate",
                  t("generative:rag.prompt.library.duplicate"),
                  <FileCopyOutlinedIcon fontSize="small" />,
                  () => handleDuplicate(prompt),
                )}
              {prompt.is_library &&
                action(
                  "delete",
                  t("generative:rag.prompt.library.delete"),
                  <DeleteOutlineIcon fontSize="small" />,
                  () =>
                    setPendingDelete({
                      ...prompt,
                      sessions: prompt.sessions ?? [],
                    }),
                  true,
                )}
            </Stack>
          );
        },
      },
    ],
    [
      t,
      theme,
      handleEdit,
      handleDuplicate,
      promptName,
      typeLabel,
      subtypeLabel,
    ],
  );

  const headSx = {
    py: 1.5,
    px: 2,
    fontFamily: "fontFamilyMono",
    fontSize: "sectionLabel.fontSize",
    fontWeight: 500,
    letterSpacing: "0.12em",
    textTransform: "uppercase",
    color: "text.secondary",
    whiteSpace: "nowrap",
    bgcolor: "background.paper",
    borderBottom: `1px solid ${theme.palette.divider}`,
  };

  const table = useMaterialReactTable({
    columns,
    data: filteredPrompts,
    getRowId: (prompt) => String(prompt.id),
    localization,
    paginationDisplayMode: "pages",
    mrtTheme: { baseBackgroundColor: theme.palette.background.paper },
    layoutMode: "grid",
    defaultColumn: { minSize: 60, maxSize: 400 },
    muiTableProps: { sx: { tableLayout: "fixed", width: "100%" } },
    muiTablePaperProps: {
      elevation: 0,
      sx: {
        display: "flex",
        flexDirection: "column",
        maxHeight: "100%",
        width: "100%",
        border: `1px solid ${theme.palette.ui.border}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        backgroundImage: "none",
      },
    },
    muiTableContainerProps: {
      sx: { flex: 1, minHeight: 0, overflowX: "auto", overflowY: "auto" },
    },
    muiTableHeadCellProps: { align: "center", sx: headSx },
    muiTableBodyCellProps: {
      sx: {
        py: 1,
        px: 2,
        fontSize: "subtitle2.fontSize",
        overflow: "hidden",
        borderBottom: `1px solid ${theme.palette.divider}`,
      },
    },
    muiBottomToolbarProps: {
      sx: {
        boxShadow: "none",
        "& .MuiTypography-root, & .MuiInputBase-root, & .MuiFormLabel-root": {
          fontSize: "subtitle2.fontSize",
        },
        borderTop: `1px solid ${theme.palette.divider}`,
        bgcolor: "background.paper",
      },
    },
    muiTableBodyRowProps: ({ row }) => {
      const isSelected = selectedId === row.original.id;
      return {
        onClick: () => setSelectedId(row.original.id),
        "aria-selected": isSelected,
        sx: {
          cursor: "pointer",
          "& td": {
            backgroundColor: isSelected
              ? alpha(theme.palette.primary.main, 0.08)
              : "transparent",
          },
          "& td:first-of-type": {
            boxShadow: isSelected
              ? `inset 3px 0 0 ${theme.palette.primary.main}`
              : "none",
          },
          "&:hover td": {
            backgroundColor: alpha(
              theme.palette.primary.main,
              isSelected ? 0.1 : 0.05,
            ),
          },
        },
      };
    },
    initialState: {
      density: "compact",
      pagination: { pageSize: 10, pageIndex: 0 },
    },
    enablePagination: true,
    enableBottomToolbar: true,
    enableTopToolbar: false,
    enableColumnFilters: false,
    enableColumnActions: false,
    enableColumnResizing: false,
    enableGlobalFilter: false,
    enableRowSelection: false,
    enableDensityToggle: false,
    enableFullScreenToggle: false,
    enableHiding: false,
    muiPaginationProps: { rowsPerPageOptions: [5, 10, 25] },
    renderEmptyRowsFallback: () => (
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 2,
          px: 2,
          py: 6,
          textAlign: "center",
          ...logoPatternSx(theme),
        }}
      >
        <EmptyStateMark />
        <Typography
          variant="subtitle1"
          sx={{
            color: "text.secondary",
            mb: prompts.length === 0 ? 1 : 0,
          }}
        >
          {prompts.length === 0
            ? t("generative:rag.prompt.library.empty")
            : t("generative:rag.prompt.library.noMatches")}
        </Typography>
        {prompts.length === 0 && (
          <DashButton startIcon={<AddIcon />} onClick={handleNewPrompt}>
            {t("generative:rag.prompt.library.new")}
          </DashButton>
        )}
      </Box>
    ),
  });

  let tableArea: ReactNode;
  if (loading) {
    tableArea = (
      <CenteredState>
        <LoadingMark />
        <Typography variant="subtitle2">
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      </CenteredState>
    );
  } else if (loadFailed) {
    tableArea = (
      <Callout
        tone={theme.palette.error.main}
        Icon={ErrorOutlineIcon}
        title={t("generative:rag.prompt.library.loadError")}
      >
        <DashButton tone="text" onClick={load} sx={{ mt: 1.5 }}>
          {t("generative:rag.prompt.library.retry")}
        </DashButton>
      </Callout>
    );
  } else {
    tableArea = <MaterialReactTable table={table} />;
  }

  const selectedSessions = selected?.sessions ?? [];

  const rightBar = (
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
          title={t("generative:rag.prompt.library.details")}
          Icon={TextSnippetOutlinedIcon}
        />
        {!selected ? (
          <RightBarEmpty>
            {t("generative:rag.prompt.library.selectPrompt")}
          </RightBarEmpty>
        ) : (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
            <Stack spacing={4} sx={{ p: 4.5 }}>
              <Box sx={{ minWidth: 0 }}>
                <Typography
                  variant="h5"
                  component="h3"
                  sx={{ overflowWrap: "anywhere" }}
                >
                  {promptName(selected)}
                </Typography>
                <Typography
                  variant="subtitle2"
                  sx={{ color: "text.secondary", mt: 0.5 }}
                >
                  {componentLabels[selected.class_name] || selected.class_name}
                </Typography>
                <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1, mt: 2 }}>
                  {selected.prompt_type && (
                    <TagChip label={typeLabel(selected.prompt_type)} />
                  )}
                  {selected.prompt_subtype && (
                    <TagChip label={subtypeLabel(selected.prompt_subtype)} />
                  )}
                  {selected.is_default && (
                    <TagChip
                      label={t("generative:rag.prompt.library.builtin")}
                    />
                  )}
                  {selected.is_library && !selected.is_default && (
                    <TagChip
                      label={t("generative:rag.prompt.library.library")}
                      tone={theme.palette.primary.main}
                    />
                  )}
                </Box>
                <Box
                  sx={{ display: "flex", flexWrap: "wrap", gap: 1.5, mt: 3 }}
                >
                  <DashButton
                    tone="text"
                    startIcon={<ContentCopyIcon />}
                    onClick={handleCopyTemplate}
                    disabled={!visibleTemplate}
                  >
                    {t("generative:rag.prompt.library.copyTemplate")}
                  </DashButton>
                  <DashButton
                    tone="text"
                    startIcon={<PlaylistAddIcon />}
                    onClick={handleUseAsBase}
                  >
                    {t("generative:rag.prompt.library.useAsBase")}
                  </DashButton>
                </Box>
              </Box>

              <BarSection title={t("generative:rag.prompt.library.template")}>
                {templateLanguages.length > 1 && (
                  <TextField
                    select
                    size="small"
                    fullWidth
                    label={t("generative:rag.prompt.library.templateLanguage")}
                    value={visibleLanguage ?? ""}
                    onChange={(event) =>
                      setLanguageChoice({
                        promptId: selected.id,
                        language: event.target.value,
                      })
                    }
                    helperText={t(
                      "generative:rag.prompt.library.templatePreviewHelp",
                    )}
                    sx={{ mb: 2 }}
                  >
                    {templateLanguages.map((code) => (
                      <MenuItem key={code} value={code}>
                        {t(`generative:rag.prompt.languages.${code}`, {
                          defaultValue: code,
                        })}
                      </MenuItem>
                    ))}
                  </TextField>
                )}
                <Box
                  aria-live="polite"
                  sx={{
                    px: 3,
                    py: 2.5,
                    border: `1px solid ${theme.palette.ui.borderMed}`,
                    borderRadius: `${theme.layout.radius.control}px`,
                    bgcolor: "background.paper",
                    fontFamily: "fontFamilyMono",
                    fontSize: "subtitle2.fontSize",
                    whiteSpace: "pre-wrap",
                    wordBreak: "break-word",
                    lineHeight: 1.6,
                    maxHeight: 420,
                    overflowY: "auto",
                  }}
                >
                  {highlightTemplate(
                    visibleTemplate,
                    placeholderColors,
                    "fontFamilyMono",
                  ) ?? (
                    <Typography
                      variant="subtitle2"
                      sx={{ color: "text.secondary" }}
                    >
                      {t("generative:rag.prompt.library.noTemplate")}
                    </Typography>
                  )}
                </Box>
              </BarSection>

              <BarSection
                title={t("generative:rag.prompt.library.usedBy")}
                count={selectedSessions.length}
              >
                {selectedSessions.length === 0 ? (
                  <Typography
                    variant="subtitle2"
                    sx={{ color: "text.secondary" }}
                  >
                    {t("generative:rag.prompt.library.notUsed")}
                  </Typography>
                ) : (
                  <Box
                    component="ul"
                    sx={{
                      listStyle: "none",
                      m: 0,
                      p: 0,
                      border: `1px solid ${theme.palette.ui.borderMed}`,
                      borderRadius: `${theme.layout.radius.control}px`,
                      overflow: "hidden",
                    }}
                  >
                    {selectedSessions.map((session, index) => (
                      <Box
                        component="li"
                        key={session.id}
                        sx={{
                          px: 3,
                          py: 1.5,
                          fontSize: "subtitle2.fontSize",
                          overflowWrap: "anywhere",
                          borderTop:
                            index > 0
                              ? `1px solid ${theme.palette.divider}`
                              : "none",
                        }}
                      >
                        {session.name}
                      </Box>
                    ))}
                  </Box>
                )}
              </BarSection>
            </Stack>
          </Box>
        )}
      </Box>
    </SideBar>
  );

  return (
    <TourProvider tourKey={TOUR_KEYS.RAG_PROMPTS}>
      <FormSchemaProvider>
        <LayoutContext.Provider value={threePanelLayout}>
          <ModuleContainer>
            <LeftPanel data-tour="sessions-left-panel">
              <SessionBar
                sessions={sessions}
                handleSessionClick={(sessionId) =>
                  navigate(`/app/generative/rag/sessions/${sessionId}`)
                }
                handleSessionDelete={deleteSessionById}
                title={ragTitle}
                homeRoute="/app/generative/rag"
              />
            </LeftPanel>

            <CenterPanel data-tour="prompts-center-panel">
              <Box
                sx={{
                  display: "flex",
                  flexDirection: "column",
                  height: "100%",
                  width: "100%",
                  minHeight: 0,
                  px: 4,
                  pt: 4,
                  pb: 4,
                }}
              >
                <RAGBackCrumb page="prompts" />
                <Box
                  sx={{
                    display: "flex",
                    alignItems: "flex-start",
                    flexWrap: "wrap",
                    gap: 3,
                    mb: 3,
                  }}
                >
                  <Box sx={{ flex: "1 1 280px", minWidth: 0 }}>
                    <Typography component="h1" variant="h2">
                      {t("generative:rag.prompt.library.title")}
                    </Typography>
                    <Typography
                      variant="subtitle1"
                      sx={{ color: "text.secondary", mt: 0.5 }}
                    >
                      {t("generative:rag.prompt.library.subtitle")}
                    </Typography>
                  </Box>
                  <DashButton
                    tone="primary"
                    data-tour="rag-prompts-new"
                    startIcon={<AddIcon />}
                    onClick={handleNewPrompt}
                  >
                    {t("generative:rag.prompt.library.new")}
                  </DashButton>
                </Box>

                <Box
                  data-tour="rag-prompts-filters"
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    flexWrap: "wrap",
                    gap: 2,
                    mb: 3,
                  }}
                >
                  <TextField
                    select
                    size="small"
                    label={t("generative:rag.prompt.library.filterType")}
                    value={typeFilter}
                    onChange={(event) =>
                      handleTypeFilterChange(event.target.value)
                    }
                    sx={{ minWidth: 180 }}
                  >
                    <MenuItem value="">
                      {t("generative:rag.prompt.library.allTypes")}
                    </MenuItem>
                    {typeOptions.map((type) => (
                      <MenuItem key={type} value={type}>
                        {typeLabel(type)}
                      </MenuItem>
                    ))}
                  </TextField>
                  {subtypeOptions.length > 0 && (
                    <TextField
                      select
                      size="small"
                      label={t("generative:rag.prompt.library.filterSubtype")}
                      value={subtypeFilter}
                      onChange={(event) => setSubtypeFilter(event.target.value)}
                      sx={{ minWidth: 180 }}
                    >
                      <MenuItem value="">
                        {t("generative:rag.prompt.library.allSubtypes")}
                      </MenuItem>
                      {subtypeOptions.map((subtype) => (
                        <MenuItem key={subtype} value={subtype}>
                          {subtypeLabel(subtype)}
                        </MenuItem>
                      ))}
                    </TextField>
                  )}
                </Box>

                <Box
                  data-tour="rag-prompts-table"
                  sx={{
                    flex: 1,
                    minHeight: 0,
                    display: "flex",
                    flexDirection: "column",
                  }}
                >
                  {tableArea}
                </Box>
              </Box>
            </CenterPanel>

            <RightPanel toggleButtonTop="50%" data-tour="rag-prompts-details">
              {rightBar}
            </RightPanel>
          </ModuleContainer>

          <PromptLibraryCreateModal
            open={createOpen}
            onClose={() => setCreateOpen(false)}
            onCreated={handleCreated}
            initialTemplate={createTemplate}
            initialType={createType}
            initialSubtype={createSubtype}
          />

          <PromptLibraryEditModal
            open={editOpen}
            onClose={() => setEditOpen(false)}
            promptId={editPromptId}
            onSaved={handleEditSaved}
            componentLabels={componentLabels}
          />

          <DeleteConfirmationModal
            open={pendingDelete !== null}
            onClose={() => setPendingDelete(null)}
            onConfirm={() => handleDelete(hasSessions ? "cascade" : undefined)}
            confirmLabel={
              hasSessions
                ? t("generative:rag.prompt.library.deleteCascadeSessions")
                : undefined
            }
            confirmVariant={hasSessions ? "outlined" : "text"}
            onSecondary={hasSessions ? () => handleDelete("detach") : undefined}
            secondaryLabel={
              hasSessions
                ? t("generative:rag.prompt.library.deleteKeepSessions")
                : undefined
            }
            secondaryVariant={hasSessions ? "contained" : "outlined"}
            deleting={deleting}
            content={t("generative:rag.prompt.library.deleteConfirm", {
              name: promptName(pendingDelete),
            })}
            warning={deleteWarning}
            warningSeverity={hasSessions ? "warning" : "error"}
          />
        </LayoutContext.Provider>
      </FormSchemaProvider>
    </TourProvider>
  );
}
