import React, { useEffect, useMemo, useState } from "react";
import { useStrategyKind } from "../../hooks/useStrategyKind";
import { STRATEGY_KINDS } from "../../utils/splitsPayload";
import PropTypes from "prop-types";
import {
  MaterialReactTable,
  useMaterialReactTable,
} from "material-react-table";
import { useTheme } from "@mui/material/styles";
import { Box, Stack, Tooltip, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import DeleteRoundedIcon from "@mui/icons-material/DeleteRounded";
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";
import RunAction from "./session/RunAction";
import { useTranslation } from "react-i18next";
import { useTableLocalization } from "../../utils/useTableLocalization";
import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import {
  getComponentDownloadState,
  subscribeAnyDownloadState,
} from "./model/ComponentDownloadControl";
import {
  useCredentialStatuses,
  getComponentCredentialState,
} from "../credentials/credentialStatus";
import { canTrainRun, isRunActive } from "../../utils/runStatus";
import { richTooltipSlotProps } from "../../styles/surfaces";
import { useModels } from "./ModelsContext";
import {
  DATA_TABLE_HEAD_TRACKING,
  dataTableBodyCellSx,
  dataTableHeadSx,
  dataTablePaperProps,
} from "../../styles/dataTable";

const HEADER_MAX_LINES = 3;
const HEADER_MIN_LINE_LENGTH = 16;

function countHeaderLines(wordLengths, lineLength) {
  let lines = 1;
  let current = 0;
  wordLengths.forEach((length) => {
    if (current === 0) {
      current = length;
    } else if (current + 1 + length <= lineLength) {
      current += 1 + length;
    } else {
      lines += 1;
      current = length;
    }
  });
  return lines;
}

function headerLineLength(wordLengths) {
  const total = wordLengths.reduce(
    (sum, length) => sum + length,
    wordLengths.length - 1,
  );
  let lineLength = Math.max(
    ...wordLengths,
    Math.ceil(total / HEADER_MAX_LINES),
    Math.min(total, HEADER_MIN_LINE_LENGTH),
  );
  while (countHeaderLines(wordLengths, lineLength) > HEADER_MAX_LINES) {
    lineLength += 1;
  }
  return lineLength;
}

function EmptyMetric({ label, reason = null }) {
  const content = (
    <Box
      component="span"
      aria-label={reason ?? label}
      sx={{
        fontSize: "body2.fontSize",
        color: "text.secondary",
        cursor: reason ? "help" : "default",
      }}
    >
      {label}
    </Box>
  );
  return reason ? (
    <Tooltip title={reason} arrow placement="top">
      {content}
    </Tooltip>
  ) : (
    content
  );
}

EmptyMetric.propTypes = {
  label: PropTypes.string.isRequired,
  reason: PropTypes.string,
};

/**
 * Compact comparison table showing all runs in a session.
 * Renders at its natural content height — the page scrolls, not the table.
 *
 * Scores are computed server-side and fetched from the backend.
 */
function ModelComparisonTable({
  runs: initialRuns = [],
  onTrain,
  onViewDetails,
  onDelete,
  onRowClick,
  metricSplit = "test",
}) {
  const { allModels: models, allMetrics: metrics } = useModels();
  const [runs, setRuns] = useState(initialRuns);
  const [runToDelete, setRunToDelete] = useState(null);
  // Bump to re-render when a download finishes so the train button enables.
  const [, setDownloadVersion] = useState(0);
  // Get the selected session from context to determine if cross-validation is used.
  const { selectedSession } = useModels();

  useEffect(
    () => subscribeAnyDownloadState(() => setDownloadVersion((v) => v + 1)),
    [],
  );

  // Live credential statuses so the train button re-enables the instant a
  // required credential is verified.
  const { statuses: credentialStatuses, loaded: credentialsLoaded } =
    useCredentialStatuses();

  // A run is trainable only if its model needs no download or the download is
  // present and not in progress (live state overrides a stale fetched flag).
  const isModelReady = (modelName) => {
    const model = models.find((m) => m.name === modelName);
    if (!model?.metadata?.requires_download) return true;
    const cached = getComponentDownloadState(modelName);
    const downloaded = cached?.downloaded ?? Boolean(model.downloaded);
    const downloading = Boolean(cached?.downloading);
    return downloaded && !downloading;
  };

  // Whether a run's model still needs its required credentials authenticated.
  const isModelLocked = (modelName) => {
    const model = models.find((m) => m.name === modelName);
    return getComponentCredentialState(
      model || {},
      credentialStatuses,
      credentialsLoaded,
    ).locked;
  };

  const { t } = useTranslation(["models", "common", "credentials"]);
  const theme = useTheme();
  const localization = useTableLocalization();

  // ────────────────────────────────────────────────────────────────────────
  // Sync initial runs prop with local state
  // ────────────────────────────────────────────────────────────────────────

  useEffect(() => {
    setRuns(initialRuns);
  }, [initialRuns]);

  // ────────────────────────────────────────────────────────────────────────
  // Build columns
  // ────────────────────────────────────────────────────────────────────────

  const isCrossValidation =
    useStrategyKind(selectedSession?.evaluation_strategy) === STRATEGY_KINDS.CV;

  // Run type color using existing theme.palette.accent tokens
  const getRunType = (run) => {
    if (run.nested) return "nestedCv";
    if (run.optimizer_name) return "withHpo";
    return "withoutHpo";
  };

  const runTypeStyles = {
    withoutHpo: {
      bg: "transparent",
    },
    withHpo: {
      bg: theme.palette.accentInverse.tealDim,
    },
    nestedCv: {
      bg: theme.palette.accentInverse.brownDim,
    },
  };

  const runTypeLegend = Object.entries(runTypeStyles)
    .filter(([key]) => key !== "nestedCv" || isCrossValidation)
    .map(([key, value]) => ({
      key,
      ...value,
    }));

  const getMetricColumns = () => {
    const metricsSet = new Set();
    const prefix = metricSplit === "validation" ? "val" : metricSplit;

    runs.forEach((run) => {
      // A metric with no value on a run (MAPE on a zero) still has its
      // column: the run says why, under {split}_metrics_unavailable.
      [
        run[`${metricSplit}_metrics`],
        run[`${metricSplit}_metrics_unavailable`],
      ].forEach((values) => {
        Object.keys(values ?? {}).forEach((key) =>
          metricsSet.add(`${prefix}_${key}`),
        );
      });
    });

    // A metric the backend declares not optimizable (interval coverage) has
    // no direction that makes it better, so no run is the best by it.
    const directionOf = (metricInfo) =>
      metricInfo?.metadata?.optimizable === false
        ? undefined
        : metricInfo?.metadata?.maximize;

    // Compute best value per metric field
    const bestValues = {};
    Array.from(metricsSet).forEach((metricField) => {
      const metricName = metricField.replace(/^(test|train|val|full)_/, "");
      const metricInfo = metrics.find((m) => m.name === metricName);
      const maximize = directionOf(metricInfo);
      if (maximize === undefined || maximize === null) return;

      const metricsKey = `${metricSplit}_metrics`;
      const values = runs
        .filter(
          (run) =>
            run[metricsKey]?.[metricName] !== undefined &&
            run[metricsKey]?.[metricName] !== null,
        )
        .map((run) => Number(run[metricsKey][metricName]))
        .filter((v) => !isNaN(v));

      if (values.length > 0) {
        bestValues[metricField] = maximize
          ? Math.max(...values)
          : Math.min(...values);
      }
    });

    return Array.from(metricsSet).map((metricField) => {
      const metricName = metricField.replace(/^(test|train|val|full)_/, "");
      const metricInfo = metrics.find((m) => m.name === metricName);
      const metricLabel = metricInfo?.display_name || metricName;
      const metricDescription = metricInfo?.description || metricLabel;
      const maximize = directionOf(metricInfo);

      const directionArrow =
        maximize === true ? "↑" : maximize === false ? "↓" : "";
      const directionLabel =
        maximize === true
          ? t("models:label.higherIsBetter")
          : maximize === false
            ? t("models:label.lowerIsBetter")
            : "";

      const tooltipContent = (
        <Box>
          <Box sx={{ fontSize: "subtitle2.fontSize", fontWeight: 700 }}>
            {metricLabel}
          </Box>
          {metricDescription !== metricLabel && (
            <Box sx={{ mt: 1, color: "text.secondary" }}>
              {metricDescription}
            </Box>
          )}
          {directionLabel && (
            <Box sx={{ mt: 2, fontWeight: 600, color: "primary.main" }}>
              {`${directionArrow} ${directionLabel}`}
            </Box>
          )}
        </Box>
      );

      const bestVal = bestValues[metricField];
      const metricsKey = `${metricSplit}_metrics`;

      const labelWords = metricLabel.trim().split(/\s+/);
      const lastWord = labelWords.pop();
      const lineLength = headerLineLength([
        ...labelWords.map((word) => word.length),
        lastWord.length + (directionArrow ? 2 : 0),
      ]);

      return {
        id: metricField,
        accessorFn: (row) => row[metricsKey]?.[metricName],
        header: `${metricLabel} ${directionArrow}`.trim(),
        size: 120,
        Header: () => (
          <Tooltip
            title={tooltipContent}
            arrow
            placement="top"
            slotProps={richTooltipSlotProps(theme)}
          >
            <Box
              sx={{
                cursor: "help",
                width: `calc(${lineLength} * (1ch + ${DATA_TABLE_HEAD_TRACKING}))`,
                whiteSpace: "normal",
                textWrap: "balance",
                lineHeight: 1.5,
              }}
            >
              {labelWords.length > 0 && `${labelWords.join(" ")} `}
              <Box component="span" sx={{ whiteSpace: "nowrap" }}>
                {lastWord}
                {directionArrow && (
                  <Box component="span" sx={{ ml: 1, opacity: 0.7 }}>
                    {directionArrow}
                  </Box>
                )}
              </Box>
            </Box>
          </Tooltip>
        ),
        Cell: ({ row, cell }) => {
          const { status } = row.original;
          const isRunning = isRunActive(status);

          if (isRunning)
            return <EmptyMetric label={t("models:compare.training")} />;
          if (status === 5)
            return <EmptyMetric label={t("common:cancelled")} />;
          const val = cell.getValue();
          if (val === null || val === undefined) {
            const reason =
              row.original[`${metricSplit}_metrics_unavailable`]?.[metricName];
            return (
              <EmptyMetric
                label={t("models:compare.noValue")}
                reason={reason}
              />
            );
          }

          const value = Number(val);
          if (isNaN(value)) return val;

          const formatted = value.toFixed(4);
          const isBest =
            bestVal !== undefined && Math.abs(value - bestVal) < 1e-9;

          // Aggregated fold metrics carry a standard deviation; a single
          // score such as the one on the reserved rows does not. Drive the
          // display off the value being there rather than off the strategy.
          const stdValue =
            row.original[`${metricSplit}_metrics_std`]?.[metricName] ?? null;

          return (
            <Box
              sx={{
                display: "flex",
                flexDirection: "column",
                alignItems: "flex-start",
                gap: 0.25,
                fontFamily: "fontFamilyMono",
                fontSize: "subtitle2.fontSize",
              }}
            >
              <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                <Box component="span" sx={{ fontWeight: isBest ? 650 : 400 }}>
                  {formatted}
                </Box>
                {isBest && (
                  <Tooltip title={t("models:label.bestModel")} placement="top">
                    <Box
                      component="span"
                      aria-label={t("models:label.bestModel")}
                      sx={{
                        color: "warning.main",
                        lineHeight: 1,
                        fontSize: "body2.fontSize",
                      }}
                    >
                      ★
                    </Box>
                  </Tooltip>
                )}
              </Box>
              {stdValue !== null && (
                <Box
                  sx={{ fontSize: "body2.fontSize", color: "text.secondary" }}
                >
                  ±{Number(stdValue).toFixed(4)}
                </Box>
              )}
            </Box>
          );
        },
      };
    });
  };

  const data = useMemo(() => runs, [runs]);

  const columns = useMemo(() => {
    return [
      {
        accessorKey: "name",
        header: t("common:modelName"),
        size: 170,
        Cell: ({ cell }) => (
          <Tooltip title={cell.getValue()} placement="top" arrow>
            <Box
              sx={{
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
                maxWidth: 170,
                fontWeight: 600,
              }}
            >
              {cell.getValue()}
            </Box>
          </Tooltip>
        ),
      },
      {
        accessorKey: "model_name",
        header: t("common:model"),
        size: 120,
        accessorFn: (row) => {
          const model = models.find((m) => m.name === row.model_name);
          return model?.display_name || row.model_name;
        },
        Cell: ({ cell }) => (
          <Tooltip title={cell.getValue()} placement="top" arrow>
            <Box
              sx={{
                maxWidth: 160,
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
                color: "text.secondary",
              }}
            >
              {cell.getValue()}
            </Box>
          </Tooltip>
        ),
      },
      ...getMetricColumns(),
      {
        id: "actions",
        header: t("common:actions"),
        enableSorting: false,
        enableColumnFilter: false,
        size: 112,
        grow: false,
        Cell: ({ row }) => {
          const canTrain = canTrainRun(row.original.status);
          const isRunning = isRunActive(row.original.status);
          const modelReady = isModelReady(row.original.model_name);
          const modelLocked = isModelLocked(row.original.model_name);

          const trainTooltip = modelLocked
            ? t("credentials:requiredTooltip", {
                platform: getComponentCredentialState(
                  models.find((m) => m.name === row.original.model_name) || {},
                  credentialStatuses,
                  credentialsLoaded,
                ).requiredPlatforms,
              })
            : modelReady
              ? t("common:train")
              : t("common:componentDownload.mustDownload");

          return (
            <Box
              sx={{ display: "flex", gap: 0.5 }}
              onClick={(e) => e.stopPropagation()}
            >
              <RunAction
                label={t("common:train")}
                tooltip={trainTooltip}
                size={28}
                disabled={!canTrain || !modelReady || modelLocked}
                onClick={() =>
                  onTrain(runs.find((r) => r.id === row.original.id))
                }
              >
                <PlayArrowRoundedIcon />
              </RunAction>
              <RunAction
                label={t("common:viewDetails")}
                size={28}
                onClick={() =>
                  onViewDetails(runs.find((r) => r.id === row.original.id))
                }
              >
                <VisibilityOutlinedIcon />
              </RunAction>
              <RunAction
                label={t("common:delete")}
                size={28}
                danger
                disabled={isRunning}
                onClick={() =>
                  setRunToDelete(runs.find((r) => r.id === row.original.id))
                }
              >
                <DeleteRoundedIcon />
              </RunAction>
            </Box>
          );
        },
      },
    ];
  }, [
    models,
    metrics,
    runs,
    metricSplit,
    t,
    onTrain,
    onViewDetails,
    onDelete,
    credentialStatuses,
    credentialsLoaded,
    theme,
  ]);

  const columnOrder = useMemo(
    () => columns.map((col) => col.id ?? col.accessorKey).filter(Boolean),
    [columns],
  );

  const table = useMaterialReactTable({
    columns,
    data,
    mrtTheme: { baseBackgroundColor: theme.palette.background.paper },
    muiTablePaperProps: dataTablePaperProps(theme),
    localization,
    initialState: { density: "compact" },
    enableStickyHeader: false,
    enableRowSelection: false,
    enablePagination: false,
    enableTopToolbar: false,
    enableBottomToolbar: false,
    muiTableBodyCellProps: { sx: dataTableBodyCellSx(theme) },
    muiTableHeadCellProps: {
      align: "center",
      sx: { ...dataTableHeadSx(theme), verticalAlign: "middle" },
    },
    enableColumnPinning: true,
    enableColumnActions: true,
    state: {
      columnOrder,
      columnPinning: { left: [], right: ["actions"] },
    },
    muiTableBodyRowProps: ({ row }) => {
      const runType = getRunType(row.original);
      const { bg } = runTypeStyles[runType] ?? runTypeStyles.withoutHpo;
      const tint = alpha(theme.palette.primary.main, 0.05);
      return {
        onClick: () => {
          if (onRowClick) onRowClick(row.original.id);
        },
        sx: {
          cursor: onRowClick ? "pointer" : "default",
          backgroundColor: bg,
          "& td": { backgroundColor: "transparent" },
          "& td[data-pinned='true']": {
            background: `linear-gradient(${bg}, ${bg}), ${theme.palette.background.paper}`,
            boxShadow: `inset 1px 0 0 ${theme.palette.divider}`,
          },
          "&:last-of-type td": { borderBottom: "none" },
          "&:hover td": { backgroundColor: tint },
          "&:hover td[data-pinned='true']": {
            background: `linear-gradient(${tint}, ${tint}), linear-gradient(${bg}, ${bg}), ${theme.palette.background.paper}`,
          },
        },
      };
    },
  });

  return (
    <Box
      sx={{
        width: "100%",
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* Table */}
      <Box sx={{ flex: 1, minHeight: 0 }}>
        <MaterialReactTable table={table} />
      </Box>

      {/* Legend for run types (default, hpo, nestedCv) */}
      <Stack
        direction="row"
        spacing={4}
        sx={{ mt: 2, flexWrap: "wrap", alignItems: "center" }}
      >
        {runTypeLegend.map((item) => (
          <Box
            key={item.key}
            sx={{ display: "flex", alignItems: "center", gap: 0.75 }}
          >
            <Box
              sx={{
                width: 12,
                height: 12,
                borderRadius: "3px",
                backgroundColor: item.bg,
                border: `1px solid ${theme.palette.ui.borderMed}`,
              }}
            />
            <Typography variant="body2" sx={{ color: "text.secondary" }}>
              {t(`models:label.${item.key}`)}
            </Typography>
          </Box>
        ))}
      </Stack>

      <DeleteConfirmationModal
        open={Boolean(runToDelete)}
        onClose={() => setRunToDelete(null)}
        onConfirm={() => {
          onDelete(runToDelete);
          setRunToDelete(null);
        }}
        content={t("models:message.confirmDeleteRun")}
      />
    </Box>
  );
}

ModelComparisonTable.propTypes = {
  runs: PropTypes.array.isRequired,
  onTrain: PropTypes.func.isRequired,
  onViewDetails: PropTypes.func.isRequired,
  onDelete: PropTypes.func.isRequired,
  onRowClick: PropTypes.func,
  metricSplit: PropTypes.oneOf(["train", "validation", "test", "full"]),
};

export default ModelComparisonTable;
