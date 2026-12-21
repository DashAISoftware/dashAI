import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ComponentType,
} from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";

import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import DatasetTableView from "../notebooks/dataset/DatasetTable";
import UnseenCategoriesAlertView from "../predictions/UnseenCategoriesAlert";
import { deletePrediction } from "../../api/predict";
import {
  exportTableCsv,
  getTableRows,
  getTableRowsFiltered,
  getTableTypes,
  type ITableSource,
} from "../../api/datasets";
import {
  formatPredictionRows,
  getTargetDecimals,
} from "../../utils/predictionFormat";
import LoadingText from "../shared/LoadingText";
import { TagChip } from "../shared/TagChip";
import OperationCard, { OperationAction } from "./runResults/OperationCard";
import OperationState from "./runResults/OperationState";
import useJobError from "./runResults/useJobError";

const RUNNING_STATUSES = [1, 2];

interface FilterModel {
  items?: unknown[];
}

type FetchPage = (
  page: number,
  pageSize: number,
  filterModel?: FilterModel,
  sortModel?: object[],
) => Promise<{ rows: unknown[]; total: number }>;

const DatasetTable = DatasetTableView as unknown as ComponentType<{
  fetchPage: FetchPage;
  initialPageSize: number;
  tableSource: ITableSource;
  columnTypes: object;
  showExportButton: boolean;
  baseBackgroundColor: string;
  showBorder: boolean;
  targetColumn: string | null;
}>;

const UnseenCategoriesAlert =
  UnseenCategoriesAlertView as unknown as ComponentType<{
    unseen?: object[] | null;
  }>;

export interface PredictionRecord {
  id: number;
  status: number;
  created?: string;
  split?: string | null;
  huey_id?: string | null;
  results_path?: string | null;
  unseen_categories?: object[] | null;
  dataset?: { name?: string | null } | null;
}

interface PredictionCardProps {
  prediction: PredictionRecord;
  onDelete?: () => void;
  targetColumn?: string | null;
  datasetSample?: unknown;
  displayNumber?: number | null;
}

export default function PredictionCard({
  prediction,
  onDelete,
  targetColumn = null,
  datasetSample = null,
  displayNumber = null,
}: PredictionCardProps) {
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [columnTypes, setColumnTypes] = useState<object>({});
  const theme = useTheme();
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["prediction", "datasets", "common"]);
  const hasResults = Boolean(prediction.results_path);
  const resultsTable = useMemo<ITableSource | null>(
    () => (hasResults ? { source: "prediction", id: prediction.id } : null),
    [hasResults, prediction.id],
  );
  const status = prediction.status;
  const isRunning = RUNNING_STATUSES.includes(status);
  const isFinished = status === 3;
  const failure = useJobError(prediction.huey_id, status === 4);

  useEffect(() => {
    if (!resultsTable) return;
    getTableTypes(resultsTable)
      .then(setColumnTypes)
      .catch(() => {});
  }, [resultsTable]);

  const handleDelete = async () => {
    try {
      await deletePrediction(String(prediction.id));
      enqueueSnackbar(t("prediction:message.deletedSuccessfully"), {
        variant: "success",
      });
      setDeleteDialogOpen(false);
      onDelete?.();
    } catch (error) {
      console.error("Error deleting prediction:", error);
      enqueueSnackbar(t("prediction:error.errorDeleting"), {
        variant: "error",
      });
    }
  };

  const handleDownload = async () => {
    if (!resultsTable) return;
    try {
      const blob = await exportTableCsv(resultsTable);
      const ext = blob.type === "application/zip" ? "zip" : "csv";
      const created = prediction.created
        ? new Date(prediction.created).toISOString().split("T")[0]
        : "";
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute(
        "download",
        `prediction-${prediction.id}${created ? `-${created}` : ""}.${ext}`,
      );
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
      enqueueSnackbar(t("prediction:message.downloadedSuccessfully"), {
        variant: "success",
      });
    } catch (error) {
      console.error("Error downloading prediction:", error);
      enqueueSnackbar(t("prediction:error.errorDownloading"), {
        variant: "error",
      });
    }
  };

  const fetchPage = useCallback<FetchPage>(
    async (page, pageSize, filterModel, sortModel) => {
      if (!resultsTable) return { rows: [], total: 0 };
      const hasFilters =
        (filterModel?.items?.length ?? 0) > 0 ||
        (sortModel != null && sortModel.length > 0);
      const data = hasFilters
        ? await getTableRowsFiltered(
            resultsTable,
            page,
            pageSize,
            filterModel,
            sortModel,
          )
        : await getTableRows(resultsTable, page, pageSize);
      const targetDecimals = getTargetDecimals(datasetSample, targetColumn);
      return {
        rows: formatPredictionRows(
          data.rows ?? [],
          targetColumn,
          targetDecimals,
        ),
        total: data.total ?? 0,
      };
    },
    [resultsTable, datasetSample, targetColumn],
  );

  const datasetName = prediction.dataset?.name ?? null;
  const split = prediction.split ?? null;
  const meta =
    datasetName || split ? (
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, minWidth: 0 }}>
        {datasetName && (
          <Typography
            variant="body2"
            sx={{
              color: "text.secondary",
              overflowWrap: "anywhere",
            }}
          >
            {datasetName}
          </Typography>
        )}
        {split && (
          <TagChip
            label={t(`common:${split === "val" ? "validation" : split}`, {
              defaultValue: split,
            })}
          />
        )}
      </Box>
    ) : null;

  return (
    <>
      <OperationCard
        title={`${t("prediction:label.prediction")} #${displayNumber ?? prediction.id}`}
        status={status}
        meta={meta}
        actions={
          <OperationAction
            label={t("prediction:button.downloadResults")}
            onClick={handleDownload}
            disabled={!isFinished || !resultsTable}
          >
            <DownloadRoundedIcon />
          </OperationAction>
        }
        onDelete={() => setDeleteDialogOpen(true)}
        deleteDisabled={isRunning}
      >
        {isFinished && resultsTable && (
          <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
            <UnseenCategoriesAlert unseen={prediction.unseen_categories} />
            <DatasetTable
              fetchPage={fetchPage}
              initialPageSize={5}
              tableSource={resultsTable}
              columnTypes={columnTypes}
              showExportButton={false}
              baseBackgroundColor={theme.palette.background.paper}
              showBorder={false}
              targetColumn={targetColumn}
            />
          </Box>
        )}
        {isRunning && (
          <OperationState kind="running">
            <LoadingText>
              {t("prediction:label.predictionInProgress")}
            </LoadingText>
          </OperationState>
        )}
        {status === 4 && (
          <OperationState kind="failed" detail={failure}>
            {t("prediction:message.predictionFailedState")}
          </OperationState>
        )}
        {status === 5 && (
          <OperationState kind="cancelled">
            {t("prediction:message.predictionCancelled")}
          </OperationState>
        )}
      </OperationCard>

      <DeleteConfirmationModal
        open={deleteDialogOpen}
        onClose={() => setDeleteDialogOpen(false)}
        onConfirm={handleDelete}
        content={t("prediction:label.confirmDeletion")}
      />
    </>
  );
}
