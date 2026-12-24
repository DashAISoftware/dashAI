import {
  useCallback,
  useId,
  useMemo,
  useState,
  type ComponentType,
} from "react";
import {
  Box,
  ButtonBase,
  Dialog,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import CloseIcon from "@mui/icons-material/Close";
import AnalyticsOutlinedIcon from "@mui/icons-material/AnalyticsOutlined";
import TransformIcon from "@mui/icons-material/Transform";
import ZoomInIcon from "@mui/icons-material/ZoomIn";
import { useTranslation } from "react-i18next";
import SectionHeader from "../../threeSectionLayout/SectionHeader";
import ImagePreviewDialog from "../../shared/ImagePreviewDialog";
import DatasetTableView from "../dataset/DatasetTable";
import DocumentCompositionView from "../documentNotebook/DocumentComposition";
import { CategoryIcon as CategoryIconView } from "./CategoryIcon";
import api from "../../../api/api";
import {
  getTableRows,
  getTableRowsFiltered,
  type ITableSource,
} from "../../../api/datasets";
import { notebookTable } from "../../../utils/tableSource";
import { hasScopeStep as hasScopeStepJs } from "../../../utils/columnEligibility";
import { isDocumentNotebook as isDocumentNotebookJs } from "../notebookColumns";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import {
  dialogSurfaceSx,
  iconTileSx,
  modalBackdropSx,
} from "../../../styles/surfaces";

interface ToolShape {
  name: string;
  type?: string;
  display_name?: string;
  description?: string;
  schema?: { properties?: Record<string, unknown> };
  metadata?: {
    icon?: string;
    color?: string;
    input_cardinality?: { exact?: number; min?: number; max?: number };
  };
  [key: string]: unknown;
}

interface NotebookShape {
  id?: number;
  name?: string;
  file_path?: string;
  tableSource?: ITableSource;
  data_kind?: string;
  [key: string]: unknown;
}

interface ConfigureToolModalProps {
  tool: ToolShape | null;
  open: boolean;
  handleClose: () => void;
  notebook: NotebookShape;
  FormSection: ComponentType<{
    step: number;
    setStep: (step: number) => void;
    handleClose: () => void;
    tool: ToolShape;
    notebook: NotebookShape;
  }>;
  columnTypes?: Record<string, unknown>;
}

const DatasetTable = DatasetTableView as unknown as ComponentType<{
  fetchPage: (
    page: number,
    pageSize: number,
    filterModel: unknown,
    sortModel: unknown,
  ) => Promise<{ rows: unknown[]; total: number }>;
  deps: unknown[];
  initialPageSize: number;
  tableSource?: ITableSource | null;
  columnTypes: Record<string, unknown>;
  enableTopToolbar: boolean;
  enableRowsPerPageSelector: boolean;
  cleanCategories: boolean;
}>;

const DocumentComposition =
  DocumentCompositionView as unknown as ComponentType<{
    columnTypes: Record<string, unknown>;
  }>;

const isDocumentNotebook = isDocumentNotebookJs as unknown as (
  notebook: NotebookShape,
) => boolean;

const hasScopeStep = hasScopeStepJs as unknown as (
  metadata: ToolShape["metadata"],
) => boolean;

const CategoryIcon = CategoryIconView as unknown as ComponentType<{
  icon?: string;
  color?: string;
}>;

export function StepChip({
  index,
  label,
  active,
  done,
}: {
  index: number;
  label: string;
  active: boolean;
  done: boolean;
}) {
  const theme = useTheme();
  return (
    <Box
      component="li"
      aria-current={active ? "step" : undefined}
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1.5,
        height: 28,
        pl: 1,
        pr: 3,
        borderRadius: `${theme.layout.radius.pill}px`,
        bgcolor: active
          ? alpha(theme.palette.primary.main, 0.1)
          : "transparent",
        color: active ? "primary.main" : "text.secondary",
        fontSize: "subtitle2.fontSize",
        fontWeight: active ? 600 : 500,
        whiteSpace: "nowrap",
      }}
    >
      <Box
        component="span"
        sx={{
          width: 20,
          height: 20,
          borderRadius: "50%",
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: "body2.fontSize",
          fontWeight: 600,
          bgcolor: active || done ? "primary.main" : "transparent",
          color: active || done ? "primary.contrastText" : "text.secondary",
          border:
            active || done
              ? "none"
              : `1px solid ${theme.palette.ui.borderDark}`,
        }}
      >
        {index}
      </Box>
      {label}
    </Box>
  );
}

export default function ConfigureToolModal({
  tool,
  open,
  handleClose,
  notebook,
  FormSection,
  columnTypes: columnTypesOverride,
}: ConfigureToolModalProps) {
  const theme = useTheme();
  const titleId = useId();
  const { t } = useTranslation(["datasets", "common"]);
  // A tool that takes no scope starts on its parameters, step 1: the form
  // sections number their steps 0, scope, and 1, parameters, either way.
  const withScope = hasScopeStep(tool?.metadata);
  const firstStep = withScope ? 0 : 1;
  const [step, setStep] = useState(firstStep);
  const [imageOpen, setImageOpen] = useState(false);
  const [failedImageUrl, setFailedImageUrl] = useState<string | null>(null);
  const { columnTypes: contextColumnTypes } =
    useExplorersAndConverters() as unknown as {
      columnTypes: Record<string, unknown>;
    };
  const columnTypes = columnTypesOverride ?? contextColumnTypes;
  const notebookSource = notebookTable(notebook) as ITableSource | null;
  const tableKind = notebookSource?.source;
  const tableId = notebookSource?.id;
  const table = useMemo<ITableSource | null>(
    () =>
      tableKind && tableId != null ? { source: tableKind, id: tableId } : null,
    [tableKind, tableId],
  );

  const fetchDatasetPage = useCallback(
    async (
      page: number,
      pageSize: number,
      filterModel: unknown,
      sortModel: unknown,
    ) => {
      const filters = filterModel as { items?: unknown[] } | null;
      const sorts = sortModel as unknown[] | null;
      const hasFilters =
        (filters?.items?.length ?? 0) > 0 || (sorts?.length ?? 0) > 0;
      if (!table) return { rows: [], total: 0 };
      const data = (
        hasFilters
          ? await getTableRowsFiltered(
              table,
              page,
              pageSize,
              filterModel as never,
              sortModel as never,
            )
          : await getTableRows(table, page, pageSize)
      ) as {
        rows?: unknown[];
        total?: number;
      };
      return { rows: data.rows ?? [], total: data.total ?? 0 };
    },
    [table],
  );

  // Going back before the first step, as the parameters' cancel does when
  // there is no scope step, closes the dialog. The form sections also pass
  // an updater function, as to React's setState.
  const goToStep = (next: number | ((current: number) => number)) => {
    const target = typeof next === "function" ? next(step) : next;
    if (target < firstStep) handleClose();
    else setStep(target);
  };

  if (!tool) return null;

  const hasParameters = Object.values(tool.schema?.properties ?? {}).length > 0;
  const steps = [
    ...(withScope ? [t("datasets:label.configureScope")] : []),
    ...(hasParameters || !withScope
      ? [t("datasets:label.configureParameters")]
      : []),
  ];
  const totalColumns = Object.keys(columnTypes ?? {}).length;
  const isDocument = isDocumentNotebook(notebook);
  const imageUrl = `${api.defaults.baseURL}/v1/component/image/${tool.name}/`;
  const imageFailed = failedImageUrl === imageUrl;
  const imageTone = tool.metadata?.color || theme.palette.primary.main;
  const dark = theme.palette.mode === "dark";
  const toolName = tool.display_name || tool.name;
  const isConverter = tool.type === "Converter";

  return (
    <Dialog
      open={open}
      onClose={() => {}}
      aria-labelledby={titleId}
      slotProps={{
        backdrop: {
          sx: modalBackdropSx(theme),
        },
        paper: {
          sx: [
            dialogSurfaceSx(theme),
            {
              width: { xs: "95%", md: "1400px" },
              maxWidth: "100%",
              height: "90vh",
              display: "flex",
              flexDirection: "column",
            },
          ],
        },
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 3,
          flexWrap: "wrap",
          px: 5,
          py: 3,
          borderBottom: `1px solid ${theme.palette.divider}`,
          flexShrink: 0,
        }}
      >
        <Box
          sx={iconTileSx(
            theme,
            isConverter
              ? theme.palette.accent.teal
              : theme.palette.primary.main,
            36,
          )}
        >
          {isConverter ? (
            <TransformIcon sx={{ fontSize: 20 }} />
          ) : (
            <AnalyticsOutlinedIcon sx={{ fontSize: 20 }} />
          )}
        </Box>
        <Typography
          variant="h5"
          id={titleId}
          component="h2"
          noWrap
          sx={{ minWidth: 0, flexShrink: 1 }}
        >
          {t(
            isConverter
              ? "datasets:label.configureConverterTitle"
              : "datasets:label.configureExplorerTitle",
            { toolName },
          )}
        </Typography>
        <Box
          component="ol"
          aria-label={t("datasets:notebook.steps")}
          sx={{
            display: "flex",
            gap: 1,
            listStyle: "none",
            m: 0,
            p: 0,
            ml: "auto",
          }}
        >
          {steps.map((label, index) => (
            <StepChip
              key={label}
              index={index + 1}
              label={label}
              active={step - firstStep === index}
              done={step - firstStep > index}
            />
          ))}
        </Box>
        <Tooltip title={t("common:close")}>
          <IconButton aria-label={t("common:close")} onClick={handleClose}>
            <CloseIcon />
          </IconButton>
        </Tooltip>
      </Box>

      <Box sx={{ flex: 1, display: "flex", overflow: "hidden", minHeight: 0 }}>
        <Box
          sx={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            overflow: "hidden",
            px: 5,
            pt: 5,
            pb: 3,
            minWidth: 0,
            minHeight: 0,
          }}
        >
          <FormSection
            step={step}
            setStep={goToStep}
            handleClose={handleClose}
            tool={tool}
            notebook={notebook}
          />
        </Box>

        <Box
          component="aside"
          sx={{
            width: { xs: "100%", md: 440 },
            flexShrink: 0,
            display: "flex",
            flexDirection: "column",
            overflow: "hidden",
            bgcolor: "background.box",
            borderLeft: `1px solid ${theme.palette.divider}`,
          }}
        >
          <Box
            sx={{
              flex: 1,
              minHeight: 0,
              overflow: "auto",
              pt: 3.5,
              pb: 4,
              borderBottom: `1px solid ${theme.palette.divider}`,
            }}
          >
            <SectionHeader
              label={t("datasets:label.aboutTool", { toolName })}
            />
            <Box sx={{ px: 4, pt: 1.5 }}>
              <Typography
                variant="subtitle2"
                sx={{
                  lineHeight: 1.6,
                  color: "text.secondary",
                  mb: 3,
                }}
              >
                {tool.description || t("common:noDescription")}
              </Typography>
              {imageFailed ? (
                <Box
                  sx={{
                    height: 160,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    borderRadius: `${theme.layout.radius.surface}px`,
                    bgcolor: alpha(imageTone, dark ? 0.08 : 0.05),
                    border: `1px solid ${theme.palette.ui.borderMed}`,
                  }}
                >
                  <Box
                    aria-hidden
                    sx={{
                      width: 64,
                      height: 64,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      borderRadius: `${theme.layout.radius.sheet}px`,
                      bgcolor: alpha(imageTone, dark ? 0.2 : 0.12),
                      boxShadow: `inset 0 0 0 1px ${alpha(imageTone, 0.16)}`,
                      "& svg": { fontSize: "32px !important" },
                    }}
                  >
                    <CategoryIcon
                      icon={tool.metadata?.icon}
                      color={imageTone}
                    />
                  </Box>
                </Box>
              ) : (
                <ButtonBase
                  onClick={() => setImageOpen(true)}
                  aria-label={t("datasets:notebook.enlargeImage")}
                  sx={{
                    position: "relative",
                    width: "100%",
                    display: "block",
                    p: 2,
                    borderRadius: `${theme.layout.radius.surface}px`,
                    bgcolor: "background.paper",
                    border: `1px solid ${theme.palette.ui.borderMed}`,
                    "&:hover .zoom": { opacity: 1 },
                    "&.Mui-focusVisible": {
                      outline: `2px solid ${theme.palette.primary.main}`,
                    },
                  }}
                >
                  <Box
                    component="img"
                    src={imageUrl}
                    alt={toolName}
                    onError={() => setFailedImageUrl(imageUrl)}
                    sx={{
                      width: "100%",
                      height: "auto",
                      maxHeight: 200,
                      objectFit: "contain",
                      display: "block",
                    }}
                  />
                  <ZoomInIcon
                    className="zoom"
                    sx={{
                      position: "absolute",
                      right: 8,
                      bottom: 8,
                      fontSize: 20,
                      color: "text.secondary",
                      opacity: 0,
                      transition: "opacity 0.2s",
                    }}
                  />
                </ButtonBase>
              )}
            </Box>
          </Box>

          <Box
            sx={{
              flex: 1,
              minHeight: 0,
              display: "flex",
              flexDirection: "column",
              overflow: "hidden",
              pt: 3.5,
              pb: 4,
            }}
          >
            {isDocument ? (
              <>
                <SectionHeader
                  label={t("datasets:documentNotebook.documentItems")}
                />
                <Box
                  sx={{
                    flex: 1,
                    minHeight: 0,
                    overflow: "auto",
                    px: 4,
                    pt: 1.5,
                  }}
                >
                  <DocumentComposition columnTypes={columnTypes} />
                </Box>
              </>
            ) : (
              <>
                <Box sx={{ display: "flex", alignItems: "center", pr: 4 }}>
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <SectionHeader label={t("datasets:label.datasetPreview")} />
                  </Box>
                  <Typography
                    variant="body2"
                    noWrap
                    sx={{
                      color: "text.secondary",
                      maxWidth: "55%",
                    }}
                  >
                    {t("datasets:notebook.previewCaption", {
                      name: notebook?.name ?? "",
                      total: totalColumns,
                    })}
                  </Typography>
                </Box>
                <Box
                  sx={{
                    flex: 1,
                    overflow: "auto",
                    minHeight: 0,
                    px: 4,
                    pt: 1.5,
                  }}
                >
                  <DatasetTable
                    fetchPage={fetchDatasetPage}
                    deps={[table?.source, table?.id]}
                    initialPageSize={3}
                    tableSource={table}
                    columnTypes={columnTypes}
                    enableTopToolbar={false}
                    enableRowsPerPageSelector={false}
                    cleanCategories
                  />
                </Box>
              </>
            )}
          </Box>
        </Box>
      </Box>

      <ImagePreviewDialog
        open={imageOpen && !imageFailed}
        onClose={() => setImageOpen(false)}
        src={imageUrl}
        alt={toolName}
        title={toolName}
      />
    </Dialog>
  );
}
