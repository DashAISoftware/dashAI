import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import PropTypes from "prop-types";
import {
  Box,
  Typography,
  Chip,
  CircularProgress,
  Alert,
  Tooltip,
} from "@mui/material";
import {
  MaterialReactTable,
  useMaterialReactTable,
} from "material-react-table";
import DeleteRoundedIcon from "@mui/icons-material/DeleteRounded";
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";
import { useTranslation } from "react-i18next";
import { useTheme } from "@mui/material/styles";
import EmptyStateMark from "../shared/logo/EmptyStateMark";
import { logoPatternSx } from "../shared/logo/logoPatternSx";
import {
  getSavedStatisticalTests,
  deleteSavedStatisticalTest,
} from "../../api/statisticalTests";
import { getComponents } from "../../api/component";
import SavedStatisticalTestResults from "./SavedStatisticalTestResults";
import useMetricLabel from "./useMetricLabel";
import RunAction from "./session/RunAction";
import DeleteConfirmationModal from "../threeSectionLayout/DeleteConfirmationModal";
import { getDateLocale } from "../../utils/localize";
import { useTableLocalization } from "../../utils/useTableLocalization";
import {
  dataTableBodyCellSx,
  dataTableHeadSx,
  dataTablePaperProps,
  dataTableRowSx,
} from "../../styles/dataTable";
import { useModels } from "./ModelsContext";

// Group rows that share a group_id (per-run batches, e.g. Shapiro) so each
// saved test is a single row. Single results become a group of one.
// Most recent first.
function groupSavedTests(tests) {
  const groups = new Map();
  tests.forEach((test) => {
    const key = test.group_id || `single:${test.id}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(test);
  });
  return Array.from(groups.values()).sort(
    (a, b) =>
      new Date(b[0].created ?? b[0].created_at).getTime() -
      new Date(a[0].created ?? a[0].created_at).getTime(),
  );
}

const groupKey = (items) => items[0].group_id || `single:${items[0].id}`;

const createdTime = (row) =>
  new Date(row.created ?? row.created_at).getTime() || 0;

const formatDate = (row, locale) => {
  const created = new Date(row.created);
  if (Number.isNaN(created.getTime())) return { date: row.created, time: "" };
  return {
    date: created.toLocaleDateString(locale),
    time: created.toLocaleTimeString(locale),
  };
};

function EllipsisCell({ value, maxWidth, sx = {} }) {
  return (
    <Tooltip title={value} placement="top" arrow>
      <Box
        sx={{
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
          maxWidth,
          ...sx,
        }}
      >
        {value}
      </Box>
    </Tooltip>
  );
}

EllipsisCell.propTypes = {
  value: PropTypes.string,
  maxWidth: PropTypes.number.isRequired,
  sx: PropTypes.object,
};

function ResultChip({ items }) {
  const { t } = useTranslation(["models"]);
  if (items.length > 1) {
    const significants = items.filter((i) => i.significant).length;
    return (
      <Chip
        label={t("models:label.significantsCount", {
          count: significants,
          total: items.length,
        })}
        size="small"
        variant="outlined"
        color={significants > 0 ? "success" : "default"}
      />
    );
  }
  return (
    <Chip
      label={
        items[0].significant
          ? t("models:label.significant")
          : t("models:label.notSignificant")
      }
      size="small"
      variant="outlined"
      color={items[0].significant ? "success" : "default"}
    />
  );
}

ResultChip.propTypes = {
  items: PropTypes.arrayOf(PropTypes.object).isRequired,
};

const SavedTestsTableContext = createContext({
  dateLocale: undefined,
  deletingId: null,
  onView: () => {},
  onDelete: () => {},
});

function CreatedDate({ item }) {
  const { dateLocale } = useContext(SavedTestsTableContext);
  const created = formatDate(item, dateLocale);
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 0.25,
        fontFamily: "fontFamilyMono",
        fontSize: "subtitle2.fontSize",
      }}
    >
      <Box component="span">{created.date}</Box>
      <Box sx={{ fontSize: "body2.fontSize", color: "text.secondary" }}>
        {created.time}
      </Box>
    </Box>
  );
}

CreatedDate.propTypes = {
  item: PropTypes.object.isRequired,
};

function TestActions({ items }) {
  const { t } = useTranslation(["common"]);
  const { deletingId, onView, onDelete } = useContext(SavedTestsTableContext);
  const deleting = items.some((i) => deletingId === i.id);
  return (
    <Box
      sx={{ display: "flex", gap: 0.5 }}
      onClick={(e) => e.stopPropagation()}
    >
      <RunAction
        label={t("common:viewDetails")}
        size={28}
        onClick={() => onView(items)}
      >
        <VisibilityOutlinedIcon />
      </RunAction>
      <RunAction
        label={t("common:delete")}
        size={28}
        danger
        busy={deleting}
        onClick={(e) =>
          onDelete(
            e,
            items.map((i) => i.id),
          )
        }
      >
        <DeleteRoundedIcon />
      </RunAction>
    </Box>
  );
}

TestActions.propTypes = {
  items: PropTypes.arrayOf(PropTypes.object).isRequired,
};

function TwoLineCell({ primary, secondary, maxWidth, strong = false }) {
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 0.25,
        minWidth: 0,
      }}
    >
      <EllipsisCell
        value={primary}
        maxWidth={maxWidth}
        sx={strong ? { fontWeight: 600 } : {}}
      />
      <EllipsisCell
        value={secondary}
        maxWidth={maxWidth}
        sx={{ fontSize: "body2.fontSize", color: "text.secondary" }}
      />
    </Box>
  );
}

TwoLineCell.propTypes = {
  primary: PropTypes.string,
  secondary: PropTypes.string,
  maxWidth: PropTypes.number.isRequired,
  strong: PropTypes.bool,
};

const NameCell = ({ row }) => (
  <TwoLineCell
    primary={row.original.name}
    secondary={row.original.test}
    maxWidth={180}
    strong
  />
);

const MetricCell = ({ row }) => (
  <TwoLineCell
    primary={row.original.metric}
    secondary={row.original.split}
    maxWidth={110}
  />
);

const ResultCell = ({ row }) => <ResultChip items={row.original.items} />;

const DateCell = ({ row }) => <CreatedDate item={row.original.items[0]} />;

const ActionsCell = ({ row }) => <TestActions items={row.original.items} />;

/**
 * Inline view listing the statistical tests saved for a session.
 * Each saved test is one summary row; clicking it opens a detail modal.
 */
export default function StatisticalTestTable({ session }) {
  const { t, i18n } = useTranslation(["models", "common"]);
  const theme = useTheme();
  const localization = useTableLocalization();
  const dateLocale = getDateLocale(i18n.language);
  const metricLabel = useMetricLabel();
  const refreshTrigger = useModels()?.statisticalTestRefreshTrigger ?? 0;
  const lastRefreshTrigger = useRef(refreshTrigger);

  const [tests, setTests] = useState([]);
  const [testComponents, setTestComponents] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [selectedGroup, setSelectedGroup] = useState(null);
  const [pendingDelete, setPendingDelete] = useState(null);

  const modelSessionId = session?.id;

  const fetchTests = useCallback(
    async (quiet = false) => {
      if (!quiet) setLoading(true);
      setError(null);
      try {
        const data = await getSavedStatisticalTests(modelSessionId);
        setTests(data);
      } catch (err) {
        setError(
          err.response?.data?.detail || t("models:error.failedToLoadTests"),
        );
      } finally {
        setLoading(false);
      }
    },
    [modelSessionId, t],
  );

  useEffect(() => {
    const quiet = lastRefreshTrigger.current !== refreshTrigger;
    lastRefreshTrigger.current = refreshTrigger;
    fetchTests(quiet);
  }, [fetchTests, refreshTrigger]);

  useEffect(() => {
    let cancelled = false;
    getComponents({ selectTypes: ["StatisticalTest"] })
      .then((components) => {
        if (cancelled) return;
        setTestComponents(
          Object.fromEntries(components.map((item) => [item.name, item])),
        );
      })
      .catch((err) => console.error("Error fetching test names:", err));
    return () => {
      cancelled = true;
    };
  }, [i18n.language]);

  const testLabel = useCallback(
    (testName) => testComponents[testName]?.display_name || testName,
    [testComponents],
  );

  const requestDelete = useCallback((e, ids) => {
    e.stopPropagation();
    setPendingDelete(Array.isArray(ids) ? ids : [ids]);
  }, []);

  const deleteTests = useCallback(
    async (list) => {
      setDeletingId(list[0]);
      setError(null);
      try {
        await Promise.all(list.map((id) => deleteSavedStatisticalTest(id)));
        setTests((prev) => prev.filter((x) => !list.includes(x.id)));
      } catch (err) {
        setError(
          err.response?.data?.detail || t("models:error.failedToDeleteTest"),
        );
      } finally {
        setDeletingId(null);
      }
    },
    [t],
  );

  const groups = useMemo(() => groupSavedTests(tests), [tests]);

  const rows = useMemo(
    () =>
      groups.map((items) => {
        const head = items[0];
        const test = testLabel(head.test_name);
        return {
          key: groupKey(items),
          items,
          name: head.name || test,
          test,
          metric: metricLabel(head.metric_name),
          split: t(`models:label.${head.metric_split}`),
          significance:
            items.filter((i) => i.significant).length / items.length,
          created: createdTime(head),
        };
      }),
    [groups, testLabel, metricLabel, t],
  );

  const columns = useMemo(
    () => [
      {
        accessorKey: "name",
        header: t("models:label.name"),
        size: 180,
        Cell: NameCell,
      },
      {
        accessorKey: "metric",
        header: t("models:label.metric"),
        size: 110,
        Cell: MetricCell,
      },
      {
        accessorKey: "significance",
        header: t("models:label.result"),
        size: 150,
        Cell: ResultCell,
      },
      {
        accessorKey: "created",
        header: t("common:date"),
        size: 96,
        sortDescFirst: true,
        Cell: DateCell,
      },
      {
        id: "actions",
        header: t("common:actions"),
        enableSorting: false,
        size: 84,
        grow: false,
        Cell: ActionsCell,
      },
    ],
    [t],
  );

  const tableContext = useMemo(
    () => ({
      dateLocale,
      deletingId,
      onView: setSelectedGroup,
      onDelete: requestDelete,
    }),
    [dateLocale, deletingId, requestDelete],
  );

  const table = useMaterialReactTable({
    columns,
    data: rows,
    getRowId: (row) => row.key,
    localization,
    mrtTheme: { baseBackgroundColor: theme.palette.background.paper },
    muiTablePaperProps: dataTablePaperProps(theme),
    initialState: { density: "compact" },
    enableStickyHeader: false,
    enableRowSelection: false,
    enablePagination: false,
    enableTopToolbar: false,
    enableBottomToolbar: false,
    enableColumnActions: false,
    muiTableBodyCellProps: ({ column }) => ({
      align: column.id === "actions" ? undefined : "center",
      sx: dataTableBodyCellSx(theme, column),
    }),
    muiTableHeadCellProps: ({ column }) => ({
      align: "center",
      sx: dataTableHeadSx(theme, column),
    }),
    enableColumnPinning: true,
    state: { columnPinning: { left: [], right: ["actions"] } },
    muiTableBodyRowProps: ({ row }) => ({
      onClick: () => setSelectedGroup(row.original.items),
      sx: dataTableRowSx(theme),
    }),
  });

  return (
    <Box sx={{ display: "flex", flexDirection: "column" }}>
      {error && (
        <Alert severity="error" sx={{ mb: 1 }}>
          {error}
        </Alert>
      )}

      {loading ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 6 }}>
          <CircularProgress />
        </Box>
      ) : groups.length === 0 ? (
        <Box
          sx={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 1.5,
            minHeight: 220,
            px: 6,
            textAlign: "center",
            border: `1px dashed ${theme.palette.ui.borderMed}`,
            borderRadius: `${theme.layout.radius.surface}px`,
            ...logoPatternSx(theme),
          }}
        >
          <EmptyStateMark sx={{ mb: 0.5 }} />
          <Typography variant="h5" component="p">
            {t("models:label.noSavedTests")}
          </Typography>
          <Typography
            variant="subtitle2"
            sx={{ color: "text.secondary", maxWidth: 360 }}
          >
            {t("models:session.testsEmptyHint")}
          </Typography>
        </Box>
      ) : (
        <SavedTestsTableContext.Provider value={tableContext}>
          <MaterialReactTable table={table} />
        </SavedTestsTableContext.Provider>
      )}

      <SavedStatisticalTestResults
        open={!!selectedGroup}
        group={selectedGroup}
        testLabel={selectedGroup ? testLabel(selectedGroup[0].test_name) : ""}
        interpretations={
          selectedGroup
            ? testComponents[selectedGroup[0].test_name]?.metadata
                ?.interpretation
            : null
        }
        onClose={() => setSelectedGroup(null)}
      />

      <DeleteConfirmationModal
        open={Boolean(pendingDelete)}
        onClose={() => setPendingDelete(null)}
        onConfirm={() => {
          const list = pendingDelete;
          setPendingDelete(null);
          deleteTests(list);
        }}
        content={t("models:message.confirmDeleteTest")}
      />
    </Box>
  );
}

StatisticalTestTable.propTypes = {
  session: PropTypes.shape({
    id: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
  }),
};
