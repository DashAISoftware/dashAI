import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import {
  Box,
  Collapse,
  IconButton,
  Link,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import AddIcon from "@mui/icons-material/Add";
import HistoryIcon from "@mui/icons-material/History";
import AutoStoriesOutlinedIcon from "@mui/icons-material/AutoStoriesOutlined";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import { useNavigate } from "react-router-dom";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import BackCrumb from "../../shared/BackCrumb";
import SpecSheet from "../../shared/SpecSheet";
import SectionHeader from "../../threeSectionLayout/SectionHeader";
import LoadingText from "../../shared/LoadingText";
import NotebookSteps from "./NotebookSteps";
import DatasetTableView from "../dataset/DatasetTable";
import { SaveDatasetModal as SaveDatasetModalView } from "../datasetCreation/SaveDatasetModal";
import { NotebookHistoryModal as NotebookHistoryModalView } from "./NotebookHistoryModal";
import { getDataset, getDatasetFileFiltered } from "../../../api/datasets";
import { enqueueDatasetJob } from "../../../api/job";
import { startJobPolling } from "../../../utils/jobPoller";
import { useTourContext } from "../../tour/TourProvider";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";
import { dashButtonSx } from "../../../styles/dashButton";
import {
  isActiveStatus,
  useStepsContext,
  type NotebookRecord,
  type NotebookStep,
} from "./notebookTypes";
import redactPaths from "../../../utils/redactPaths";

interface DatasetRef {
  id: number;
  name: string;
}

interface DataContext {
  createDataset: (name: string) => Promise<DatasetRef>;
  clearSelectedDataset: () => void;
  deleteDataset: (id: number) => Promise<unknown>;
  fetchDatasets: () => Promise<unknown>;
  replaceDatasets: (updater: (previous: DatasetRef[]) => DatasetRef[]) => void;
}

interface TourHandle {
  run?: boolean;
  nextStep?: () => void;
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

const SaveDatasetModal = SaveDatasetModalView as unknown as ComponentType<{
  open: boolean;
  onClose: () => void;
  onSaveDataset: (
    name: string,
    options: { compute_metadata?: boolean },
  ) => void;
  appliedConverters: NotebookStep[];
  existingDatasets: DatasetRef[];
  notebook: NotebookRecord;
  hasNoColumns: boolean;
}>;

const NotebookHistoryModal =
  NotebookHistoryModalView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    notebook: NotebookRecord;
    converters: NotebookStep[];
    documentMode?: boolean;
  }>;

const pollJob = startJobPolling as unknown as (
  jobId: unknown,
  onSuccess: () => Promise<void> | void,
  onError: (result?: {
    status?: string;
    error_msg?: string;
  }) => Promise<void> | void,
) => void;

function DataPanel({
  notebook,
  busy,
  converterKey,
  totalRows,
  columnCount,
}: {
  notebook: NotebookRecord;
  busy: boolean;
  converterKey: string;
  totalRows: number | null;
  columnCount: number;
}) {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["datasets", "common"]);
  const { convertersLoaded, columnTypes } = useStepsContext();
  const [open, setOpen] = useState(true);
  const numbers = new Intl.NumberFormat(i18n.language);

  const fetchPage = useCallback(
    async (
      page: number,
      pageSize: number,
      filterModel: unknown,
      sortModel: unknown,
    ) => {
      const data = (await getDatasetFileFiltered(
        notebook.file_path ?? "",
        page,
        pageSize,
        filterModel as never,
        sortModel as never,
      )) as { rows?: unknown[]; total?: number };
      return { rows: data.rows ?? [], total: data.total ?? 0 };
    },
    [notebook.id, notebook.file_path],
  );

  return (
    <Box
      component="section"
      data-tour="dataset-preview-section"
      aria-label={t("datasets:notebook.data")}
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
            label={t("datasets:notebook.data")}
            onClick={() => setOpen((value) => !value)}
            expanded={open}
          />
        </Box>
        <Typography sx={{ fontSize: 12, color: "text.secondary", mr: 1 }}>
          {totalRows != null &&
            t("datasets:notebook.dataSize", {
              rows: numbers.format(totalRows),
              columns: numbers.format(columnCount),
            })}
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
        <Box sx={{ position: "relative", px: 3, pb: 3 }}>
          {busy && (
            <Box
              role="status"
              sx={{
                position: "absolute",
                inset: 0,
                zIndex: 2,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                gap: 1.5,
                bgcolor: (themed) => `${themed.palette.background.paper}cc`,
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
          {convertersLoaded && (
            <DatasetTable
              fetchPage={fetchPage}
              deps={[notebook.file_path, converterKey]}
              initialPageSize={5}
              datasetPath={notebook.file_path}
              columnTypes={columnTypes as Record<string, unknown>}
              enableTopToolbar={false}
              enableRowsPerPageSelector={false}
            />
          )}
        </Box>
      </Collapse>
    </Box>
  );
}

interface DatasetNotebookProps {
  notebook: NotebookRecord;
  existingDatasets: DatasetRef[];
}

export default function DatasetNotebook({
  notebook,
  existingDatasets,
}: DatasetNotebookProps) {
  const theme = useTheme();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation(["datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext() as unknown as TourHandle | null;
  const {
    createDataset,
    clearSelectedDataset,
    deleteDataset,
    fetchDatasets,
    replaceDatasets,
  } = useDatasetsAndNotebooks() as unknown as DataContext;
  const { explorersAndConverters, convertersLoaded, columnTypes } =
    useStepsContext();
  const [saveOpen, setSaveOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [totalRows, setTotalRows] = useState<number | null>(null);
  const numbers = new Intl.NumberFormat(i18n.language);

  const converters = useMemo(
    () => explorersAndConverters.filter((item) => item.type === "converter"),
    [explorersAndConverters],
  );
  const applied = useMemo(
    () => converters.filter((item) => item.status === 3),
    [converters],
  );
  const explorations = useMemo(
    () =>
      explorersAndConverters.filter((item) => item.type === "explorer").length,
    [explorersAndConverters],
  );
  const busy = converters.some((item) => isActiveStatus(item.status));
  const converterKey = useMemo(
    () => converters.map((item) => `${item.id}:${item.status}`).join("|"),
    [converters],
  );
  const columnCount = Object.keys(columnTypes ?? {}).length;
  const source = existingDatasets.find(
    (dataset) => dataset.id === notebook.dataset_id,
  );

  useEffect(() => {
    if (!notebook.file_path) return;
    let cancelled = false;
    (
      getDatasetFileFiltered(
        notebook.file_path,
        0,
        1,
        null as never,
        null as never,
      ) as Promise<{
        total?: number;
      }>
    )
      .then((data) => {
        if (!cancelled) setTotalRows(data.total ?? 0);
      })
      .catch(() => {
        if (!cancelled) setTotalRows(null);
      });
    return () => {
      cancelled = true;
    };
  }, [converterKey, notebook.file_path]);

  const pollForDataset = (
    datasetId: number,
    datasetName: string,
    jobId: unknown,
  ) => {
    if (!jobId) return;
    pollJob(
      jobId,
      async () => {
        enqueueSnackbar(
          t("datasets:message.datasetCreationSuccess", { datasetName }),
          {
            variant: "success",
          },
        );
      },
      async (result) => {
        if (result?.status === "cancelled") {
          enqueueSnackbar(t("common:jobQueue.jobCancelled"), {
            variant: "info",
          });
          fetchDatasets().catch(console.error);
          return;
        }
        try {
          const persisted = (await getDataset(datasetId)) as unknown as {
            status?: number;
          };
          if (persisted?.status === 3) {
            enqueueSnackbar(
              t("datasets:message.datasetCreationSuccess", { datasetName }),
              {
                variant: "success",
              },
            );
            fetchDatasets().catch(console.error);
            return;
          }
        } catch (error) {
          console.error(
            "Failed to verify dataset state after poll error:",
            error,
          );
        }
        enqueueSnackbar(
          t("datasets:error.failedToCreateDataset", {
            error:
              redactPaths(result?.error_msg || "") || t("common:unknownError"),
          }),
          { variant: "error" },
        );
        try {
          await deleteDataset(datasetId);
          replaceDatasets((previous) =>
            previous.filter((item) => item.id !== datasetId),
          );
        } catch (error) {
          console.error(error);
          fetchDatasets().catch(console.error);
        }
        clearSelectedDataset();
      },
    );
  };

  const saveAsDataset = async (
    name: string,
    options: { compute_metadata?: boolean },
  ) => {
    try {
      const dataset = await createDataset(name);
      enqueueSnackbar(t("datasets:message.datasetCreationStarted"), {
        variant: "success",
      });
      replaceDatasets((previous) => [...previous, dataset]);
      navigate(`/app/data/datasets/${dataset.id}`);
      const job = (await enqueueDatasetJob(
        dataset.id as never,
        null as never,
        "",
        { compute_metadata: options.compute_metadata ?? true } as never,
        notebook.id as never,
      )) as unknown as { id: unknown };
      pollForDataset(dataset.id, name, job.id);
    } catch (error) {
      enqueueSnackbar(t("datasets:error.failedToCreateDatasetFromNotebook"), {
        variant: "error",
      });
      console.error("Failed to create dataset from notebook:", error);
    }
  };

  const status: ReactNode = source ? (
    <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
      {t("datasets:notebook.fromDataset")}{" "}
      <Link
        component="button"
        type="button"
        underline="hover"
        onClick={() => navigate(`/app/data/datasets/${source.id}`)}
        sx={{ fontSize: 12.5, verticalAlign: "baseline" }}
      >
        {source.name}
      </Link>
    </Typography>
  ) : null;

  const actions = (
    <>
      <Box
        component="button"
        type="button"
        onClick={() => setHistoryOpen(true)}
        sx={dashButtonSx(theme, "secondary")}
      >
        <HistoryIcon />
        {t("datasets:notebook.appliedSteps")}
      </Box>
      <Box
        component="button"
        type="button"
        className="save-dataset-button"
        onClick={() => {
          setSaveOpen(true);
          if (tourContext?.run) setTimeout(() => tourContext.nextStep?.(), 500);
        }}
        sx={dashButtonSx(theme, "primary")}
      >
        <AddIcon />
        {t("datasets:button.saveAsNewDataset")}
      </Box>
    </>
  );

  return (
    <Box
      data-notebook-container
      sx={{
        display: "flex",
        flexDirection: "column",
        gap: 3,
        px: 5,
        pt: 3,
        pb: 4,
        minHeight: 0,
      }}
    >
      <Box sx={{ flexShrink: 0 }}>
        <BackCrumb
          onBack={() => navigate("/app/data")}
          items={[
            { label: t("common:data"), onClick: () => navigate("/app/data") },
            { label: notebook.name },
          ]}
        />
        <SpecSheet
          title={notebook.name}
          Icon={AutoStoriesOutlinedIcon}
          iconColor={theme.palette.accent.amber}
          status={status}
          actions={actions}
          minCellWidth={140}
          cells={[
            {
              key: "rows",
              label: t("datasets:spec.rows"),
              value: totalRows != null ? numbers.format(totalRows) : null,
              mono: true,
            },
            {
              key: "columns",
              label: t("datasets:spec.columns"),
              value: convertersLoaded ? numbers.format(columnCount) : null,
              mono: true,
            },
            {
              key: "explorations",
              label: t("datasets:notebook.explorations"),
              value: numbers.format(explorations),
              mono: true,
            },
            {
              key: "transformations",
              label: t("datasets:notebook.appliedTransformations"),
              value: numbers.format(applied.length),
              mono: true,
            },
          ]}
        />
      </Box>
      <DataPanel
        notebook={notebook}
        busy={busy}
        converterKey={converterKey}
        totalRows={totalRows}
        columnCount={columnCount}
      />
      <NotebookSteps notebook={notebook} />
      <SaveDatasetModal
        open={saveOpen}
        onClose={() => setSaveOpen(false)}
        onSaveDataset={(name, options) => void saveAsDataset(name, options)}
        appliedConverters={applied}
        existingDatasets={existingDatasets}
        notebook={notebook}
        hasNoColumns={convertersLoaded && totalRows === 0}
      />
      <NotebookHistoryModal
        open={historyOpen}
        onClose={() => setHistoryOpen(false)}
        notebook={notebook}
        converters={applied}
      />
    </Box>
  );
}
