import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type MouseEvent,
  type ReactNode,
} from "react";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Tab,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import PillTabs from "./shared/PillTabs";
import DeleteConfirmationModal from "./threeSectionLayout/DeleteConfirmationModal";
import {
  getDatasetInfo,
  getDatasetTypes,
  getTableRows,
  getTableRowsFiltered,
  type ITableSource,
} from "../api/datasets";
import { useTourContext } from "./tour/TourProvider";
import DatasetSpecSheet, {
  type DatasetInfoSummary,
} from "./notebooks/dataset/header/DatasetSpecSheet";
import OverviewTab from "./notebooks/dataset/tabs/OverviewTab";
import { NumericTab } from "./notebooks/dataset/tabs/NumericTab";
import { CategoricalTab } from "./notebooks/dataset/tabs/CategoricalTab";
import QualityTab from "./notebooks/dataset/tabs/QualityTab";
import CorrelationsTab from "./notebooks/dataset/tabs/CorrelationsTab";
import { QualityAlerts } from "./notebooks/dataset/QualityAlerts";
import { TextTab } from "./notebooks/dataset/tabs/TextTab";
import BackCrumb from "./shared/BackCrumb";
import { SpecStatus } from "./shared/SpecSheet";
import type { StatusMarkState } from "./shared/logo/StatusMark";
import { useDatasetsAndNotebooks } from "./custom/contexts/DatasetsAndNotebooksContext";
import { useModels } from "./models/ModelsContext";
import { dashButtonSx } from "../styles/dashButton";
import { cancelledAlertSx } from "../styles/cancelledTone";
import type { DataDataset, DataFolder } from "./notebooks/dataTypes/dataModule";
import LoadingText from "./shared/LoadingText";
import DataNotFoundState from "./shared/DataNotFoundState";
import { safeSessionStorage } from "../utils/storage";

type Stats = Record<string, unknown>;

interface DatasetInfo extends DatasetInfoSummary {
  nan?: Record<string, number>;
  numeric_stats?: Stats;
  categorical_stats?: Stats;
  text_stats?: Stats;
  correlations?: Stats;
  general_info?: {
    memory_usage_mb?: number;
    dtypes?: Record<string, string>;
  } | null;
  quality_info?: { data_quality_score?: number | null } | null;
}

interface FilterModel {
  items?: unknown[];
}

interface ViewContext {
  setDatasetInfo?: (info: DatasetInfo | null) => void;
  setDatasetInfoFailed?: (failed: boolean) => void;
  datasetTab?: number;
  setDatasetTab?: (tab: number) => void;
  scrollToColumn?: string | null;
  setScrollToColumn?: (column: string | null) => void;
  datasets?: DataDataset[];
  folders?: DataFolder[];
  deleteDatasetById?: (id: number) => Promise<boolean>;
  fetchDatasets?: () => void;
  removeNotebooksByDatasetId?: (id: number) => void;
  setSessions?: (
    updater: (prev: { dataset_id: number }[]) => { dataset_id: number }[],
  ) => void;
}

interface TourHandle {
  run?: boolean;
  startTour?: () => void;
  nextStep?: () => void;
}

interface DatasetVisualizationProps {
  dataset?: DataDataset | null;
  onNewItem?: () => void;
  newItemButtonText?: string;
  tourContextType?: string | null;
  onItemCreated?: unknown;
  existingItems?: unknown;
  crumb?: ReactNode;
}

export default function DatasetVisualization({
  dataset,
  onNewItem,
  newItemButtonText = "New Item",
  tourContextType = null,
  crumb: moduleCrumb = null,
}: DatasetVisualizationProps) {
  const { t } = useTranslation(["datasets", "common"]);
  const theme = useTheme();
  const navigate = useNavigate();
  const datasetsContext = useDatasetsAndNotebooks() as unknown as
    ViewContext | undefined;
  const modelsContext = useModels() as unknown as ViewContext | null;
  const inDataModule = Boolean(datasetsContext);

  const setSharedDatasetInfo =
    datasetsContext?.setDatasetInfo ??
    modelsContext?.setDatasetInfo ??
    (() => {});
  const setSharedInfoFailed =
    (!inDataModule && modelsContext?.setDatasetInfoFailed) || (() => {});
  const tab = datasetsContext?.datasetTab ?? modelsContext?.datasetTab ?? 0;
  const setTab =
    datasetsContext?.setDatasetTab ??
    modelsContext?.setDatasetTab ??
    (() => {});
  const scrollToColumn =
    datasetsContext?.scrollToColumn ?? modelsContext?.scrollToColumn ?? null;
  const setScrollToColumn =
    datasetsContext?.setScrollToColumn ??
    modelsContext?.setScrollToColumn ??
    (() => {});
  const contextDatasets =
    datasetsContext?.datasets ?? modelsContext?.datasets ?? [];
  const contextFolders =
    datasetsContext?.folders ?? modelsContext?.folders ?? [];
  const deleteDatasetById =
    datasetsContext?.deleteDatasetById ?? modelsContext?.deleteDatasetById;
  const fetchDatasets =
    datasetsContext?.fetchDatasets ?? modelsContext?.fetchDatasets;

  const [datasetInfo, setDatasetInfo] = useState<DatasetInfo | null>(null);
  const [columnTypes, setColumnTypes] = useState<Record<string, unknown>>({});
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const tourContext = useTourContext() as unknown as TourHandle | null;
  const tourContextRef = useRef(tourContext);
  tourContextRef.current = tourContext;

  const status = dataset?.status;
  const finished = status === 3;
  const failed = status === 4;
  const cancelled = status === 5;
  const isProcessing = Boolean(dataset) && !(finished || failed || cancelled);
  const datasetReady =
    (finished || failed || cancelled) && Boolean(datasetInfo);

  useEffect(() => {
    if (!datasetReady) return;
    if (safeSessionStorage.getItem("startDatasetViewTour") === "true") {
      safeSessionStorage.removeItem("startDatasetViewTour");
      setTimeout(() => {
        const context = tourContextRef.current;
        if (
          context &&
          !context.run &&
          typeof context.startTour === "function"
        ) {
          context.startTour();
        }
      }, 1500);
    }
  }, [datasetReady]);

  const loadInfo = useCallback(async () => {
    if (!dataset) return;
    if (![3, 4, 5].includes(dataset.status)) {
      if (fetchDatasets) setTimeout(() => fetchDatasets(), 1000);
      return;
    }
    try {
      setDatasetInfo((await getDatasetInfo(Number(dataset.id))) as DatasetInfo);
    } catch {
      setDatasetInfo(null);
    }
  }, [dataset, fetchDatasets]);

  useEffect(() => {
    setTab(0);
    setSharedInfoFailed(false);
    if (!dataset || dataset.status !== 3) {
      setDatasetInfo(null);
      setSharedDatasetInfo(null);
      setColumnTypes({});
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const info = (await getDatasetInfo(Number(dataset.id))) as DatasetInfo;
        if (cancelled) return;
        setDatasetInfo(info);
        setSharedDatasetInfo(info);
      } catch {
        if (cancelled) return;
        setDatasetInfo(null);
        setSharedDatasetInfo(null);
        setSharedInfoFailed(true);
      }
    })();
    (async () => {
      try {
        const types = (await getDatasetTypes(Number(dataset.id))) as Record<
          string,
          unknown
        >;
        if (!cancelled) setColumnTypes(types);
      } catch {
        if (!cancelled) setColumnTypes({});
      }
    })();
    return () => {
      cancelled = true;
      setSharedDatasetInfo(null);
      setSharedInfoFailed(false);
    };
  }, [dataset?.id, dataset?.status]);

  const fetchDatasetPage = useCallback(
    async (
      page: number,
      pageSize: number,
      filterModel?: FilterModel,
      sortModel?: unknown[],
    ) => {
      if (!dataset || isProcessing) return { rows: [], total: 0 };
      try {
        const hasFilters =
          (filterModel?.items?.length ?? 0) > 0 ||
          (sortModel && sortModel.length > 0);
        const table: ITableSource = {
          source: "dataset",
          id: Number(dataset.id),
        };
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
        ) as { rows?: unknown[]; total?: number };
        return { rows: data.rows ?? [], total: data.total ?? 0 };
      } catch {
        return { rows: [], total: 0 };
      }
    },
    [dataset?.status, dataset?.id, isProcessing],
  );

  const updateDatasetInfo = async () => {
    await loadInfo();
    if (!dataset) return;
    try {
      setColumnTypes(
        (await getDatasetTypes(Number(dataset.id))) as Record<string, unknown>,
      );
    } catch {
      return;
    }
  };

  const handleDeleteFailedDataset = async () => {
    setDeleteDialogOpen(false);
    if (!dataset || !deleteDatasetById) return;
    const datasetId = dataset.id;
    const success = await deleteDatasetById(datasetId);
    if (!success) return;
    if (datasetsContext) {
      datasetsContext.removeNotebooksByDatasetId?.(datasetId);
      navigate("/app/data");
    } else {
      modelsContext?.setSessions?.((prev) =>
        prev.filter((session) => session.dataset_id !== datasetId),
      );
      navigate("/app/models");
    }
  };

  const handleNewItem = (event: MouseEvent<HTMLButtonElement>) => {
    event.stopPropagation();
    onNewItem?.();
    const context = tourContext;
    if (context && context.run) {
      const waitForNoteBox = (attempts = 0) => {
        const noteBox = document.querySelector(".notebook-note-box");
        if (noteBox) {
          setTimeout(() => context.nextStep?.(), 300);
        } else if (attempts < 50) {
          setTimeout(() => waitForNoteBox(attempts + 1), 100);
        } else {
          context.nextStep?.();
        }
      };
      waitForNoteBox();
    }
  };

  const crumb = inDataModule ? (
    <BackCrumb
      onBack={() => navigate("/app/data")}
      items={[
        { label: t("common:data"), onClick: () => navigate("/app/data") },
        ...(dataset ? [{ label: dataset.name }] : []),
      ]}
    />
  ) : (
    moduleCrumb
  );
  const framed = Boolean(crumb);

  const frame = (children: ReactNode) => (
    <Box sx={{ px: framed ? 5 : 2, pt: framed ? 3 : 4, pb: 6 }}>
      {crumb}
      {children}
    </Box>
  );

  if (!dataset) {
    if (contextDatasets.length > 0) {
      return frame(
        <DataNotFoundState
          message={t("common:datasetNotFound")}
          backTo={inDataModule ? "/app/data" : "/app/models"}
          backLabel={
            inDataModule ? t("common:backToData") : t("common:backToModels")
          }
        />,
      );
    }
    return (
      <Box
        role="status"
        sx={{
          height: "100%",
          minHeight: 240,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 3,
        }}
      >
        <CircularProgress size={24} />
        <Typography variant="body1" color="text.secondary">
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      </Box>
    );
  }

  const statusLine = (label: string, tone: string, state?: StatusMarkState) => (
    <SpecStatus label={label} tone={tone} state={state} />
  );

  const newItemButton = (
    <Tooltip
      title={isProcessing ? t("datasets:error.datasetNotReadyForNotebook") : ""}
    >
      <Box component="span" sx={{ display: "inline-flex" }}>
        <Box
          component="button"
          type="button"
          disabled={isProcessing}
          className="new-notebook-button"
          {...(tourContextType === "datasets"
            ? { "data-tour": "datasets-new-notebook-button" }
            : {})}
          onClick={handleNewItem}
          sx={dashButtonSx(theme, "primary")}
        >
          <AddIcon />
          {newItemButtonText}
        </Box>
      </Box>
    </Tooltip>
  );

  if (failed || cancelled) {
    return frame(
      <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <DatasetSpecSheet
          dataset={dataset}
          folders={contextFolders}
          status={
            cancelled
              ? statusLine(
                  t("common:cancelled"),
                  theme.palette.cancelled.main,
                  "partial",
                )
              : statusLine(t("common:error"), theme.palette.error.main)
          }
        />
        <Alert
          severity={cancelled ? "info" : "error"}
          icon={cancelled ? <DoNotDisturbOnOutlinedIcon /> : undefined}
          sx={[
            { borderRadius: `${theme.layout.radius.surface}px` },
            cancelled ? cancelledAlertSx(theme) : {},
          ]}
          action={
            <Button
              color="inherit"
              size="small"
              startIcon={<DeleteIcon />}
              disabled={!deleteDatasetById}
              onClick={() => setDeleteDialogOpen(true)}
            >
              {t("common:delete")}
            </Button>
          }
        >
          {cancelled
            ? t("datasets:message.datasetCancelled")
            : t("datasets:error.datasetNotCreated")}
        </Alert>
        <DeleteConfirmationModal
          open={deleteDialogOpen}
          onClose={() => setDeleteDialogOpen(false)}
          onConfirm={handleDeleteFailedDataset}
          content={t("datasets:label.confirmDeleteDataset", {
            name: dataset.name,
          })}
          warning={t("datasets:label.confirmDeleteDatasetLinkedWarning")}
        />
      </Box>,
    );
  }

  if (isProcessing) {
    return frame(
      <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <DatasetSpecSheet
          dataset={dataset}
          folders={contextFolders}
          status={statusLine(
            t("datasets:label.processingTitle"),
            theme.palette.info.main,
            "active",
          )}
          actions={newItemButton}
        />
        <Box
          role="status"
          sx={{
            minHeight: 200,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 3,
            border: `1px dashed ${theme.palette.ui.borderMed}`,
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
            p: 6,
          }}
        >
          <CircularProgress color="primary" size={28} />
          <Typography variant="body1" sx={{ fontWeight: 600 }}>
            <LoadingText>{t("datasets:label.processingTitle")}</LoadingText>
          </Typography>
          <Typography variant="body2" color="text.secondary" textAlign="center">
            {t("datasets:label.processingMessage")}
          </Typography>
        </Box>
      </Box>,
    );
  }

  const hasStats = (stats?: Stats) =>
    Boolean(stats) && Object.keys(stats ?? {}).length > 0;

  return frame(
    <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
      <DatasetSpecSheet
        dataset={dataset}
        datasetInfo={datasetInfo}
        folders={contextFolders}
        actions={newItemButton}
      />
      {datasetInfo && (
        <>
          {!datasetInfo.general_info && (
            <Alert
              severity="info"
              sx={{ borderRadius: `${theme.layout.radius.surface}px` }}
            >
              {t("datasets:computeMetadata.missingNotice")}
            </Alert>
          )}
          <QualityAlerts
            key={dataset.id}
            qualityInfo={datasetInfo.quality_info}
            generalInfo={datasetInfo.general_info}
            missingValues={datasetInfo.nan}
            onNavigateTab={setTab}
          />
          <PillTabs value={tab} onChange={(_, value: number) => setTab(value)}>
            <Tab label={t("datasets:label.overview")} />
            <Tab
              label={t("datasets:label.numericalAnalysis")}
              disabled={!hasStats(datasetInfo.numeric_stats)}
            />
            <Tab
              label={t("datasets:label.categorical")}
              disabled={!hasStats(datasetInfo.categorical_stats)}
            />
            <Tab
              label={t("datasets:label.text")}
              disabled={!hasStats(datasetInfo.text_stats)}
            />
            <Tab
              label={t("datasets:label.dataQuality")}
              disabled={!datasetInfo.quality_info}
            />
            <Tab
              label={t("datasets:label.correlations")}
              disabled={!hasStats(datasetInfo.correlations)}
            />
          </PillTabs>
          <Box sx={{ pt: 1 }}>
            {tab === 0 && (
              <OverviewTab
                dataset={dataset}
                dtypes={datasetInfo.general_info?.dtypes}
                columnTypes={columnTypes}
                nan={datasetInfo.nan}
                total_rows={datasetInfo.total_rows}
                onEditColumnName={updateDatasetInfo}
                fetchDatasetPage={fetchDatasetPage}
              />
            )}
            {tab === 1 && (
              <NumericTab
                numericStats={datasetInfo.numeric_stats}
                scrollToColumn={scrollToColumn}
                setScrollToColumn={setScrollToColumn}
              />
            )}
            {tab === 2 && (
              <CategoricalTab
                categoricalStats={datasetInfo.categorical_stats}
                columnTypes={columnTypes}
              />
            )}
            {tab === 3 && (
              <TextTab
                textStats={datasetInfo.text_stats}
                scrollToColumn={scrollToColumn}
                setScrollToColumn={setScrollToColumn}
              />
            )}
            {tab === 4 && (
              <QualityTab
                qualityInfo={datasetInfo.quality_info}
                totalRows={datasetInfo.total_rows}
              />
            )}
            {tab === 5 && (
              <CorrelationsTab correlations={datasetInfo.correlations} />
            )}
          </Box>
        </>
      )}
    </Box>,
  );
}
