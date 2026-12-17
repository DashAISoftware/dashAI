import { useCallback, useId, useState, type ComponentType } from "react";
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
import DatasetTableView from "../dataset/DatasetTable";
import DocumentCompositionView from "../documentNotebook/DocumentComposition";
import { CategoryIcon as CategoryIconView } from "./CategoryIcon";
import api from "../../../api/api";
import { getDatasetFile, getDatasetFileFiltered } from "../../../api/datasets";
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
  metadata?: { icon?: string; color?: string };
  [key: string]: unknown;
}

interface NotebookShape {
  name?: string;
  file_path?: string;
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
  datasetPath?: string;
  columnTypes: Record<string, unknown>;
  enableTopToolbar: boolean;
  enableRowsPerPageSelector: boolean;
}>;

const DocumentComposition =
  DocumentCompositionView as unknown as ComponentType<{
    columnTypes: Record<string, unknown>;
  }>;

const isDocumentNotebook = isDocumentNotebookJs as unknown as (
  notebook: NotebookShape,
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
  const [step, setStep] = useState(0);
  const [imageOpen, setImageOpen] = useState(false);
  const [failedImageUrl, setFailedImageUrl] = useState<string | null>(null);
  const { columnTypes: contextColumnTypes } =
    useExplorersAndConverters() as unknown as {
      columnTypes: Record<string, unknown>;
    };
  const columnTypes = columnTypesOverride ?? contextColumnTypes;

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
      const data = (
        hasFilters
          ? await getDatasetFileFiltered(
              notebook.file_path ?? "",
              page,
              pageSize,
              filterModel as never,
              sortModel as never,
            )
          : await getDatasetFile(notebook.file_path ?? "", page, pageSize)
      ) as {
        rows?: unknown[];
        total?: number;
      };
      return { rows: data.rows ?? [], total: data.total ?? 0 };
    },
    [notebook?.file_path],
  );

  if (!tool) return null;

  const steps =
    Object.values(tool.schema?.properties ?? {}).length > 0
      ? [
          t("datasets:label.configureScope"),
          t("datasets:label.configureParameters"),
        ]
      : [t("datasets:label.configureScope")];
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
              active={step === index}
              done={step > index}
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
            setStep={setStep}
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
                    deps={[notebook?.file_path]}
                    initialPageSize={3}
                    datasetPath={notebook?.file_path}
                    columnTypes={columnTypes}
                    enableTopToolbar={false}
                    enableRowsPerPageSelector={false}
                  />
                </Box>
              </>
            )}
          </Box>
        </Box>
      </Box>

      <Dialog
        open={imageOpen && !imageFailed}
        onClose={() => setImageOpen(false)}
        maxWidth={false}
        slotProps={{
          backdrop: { sx: { backgroundColor: "rgba(0, 0, 0, 0.85)" } },
          paper: {
            sx: {
              bgcolor: "transparent",
              boxShadow: "none",
              backgroundImage: "none",
              overflow: "visible",
            },
          },
        }}
      >
        <Box sx={{ position: "relative" }}>
          <IconButton
            aria-label={t("common:close")}
            onClick={() => setImageOpen(false)}
            sx={{
              position: "absolute",
              top: -40,
              right: -40,
              color: "common.white",
            }}
          >
            <CloseIcon />
          </IconButton>
          <Box
            component="img"
            src={imageUrl}
            alt={toolName}
            sx={{
              maxWidth: "90vw",
              maxHeight: "85vh",
              objectFit: "contain",
              display: "block",
              borderRadius: `${theme.layout.radius.control}px`,
            }}
          />
        </Box>
      </Dialog>
    </Dialog>
  );
}
