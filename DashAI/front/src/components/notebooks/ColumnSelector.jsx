import { useState, useEffect, useCallback, useMemo, useRef } from "react";
import PropTypes from "prop-types";
import { Alert, Box, Chip, Typography } from "@mui/material";
import {
  MaterialReactTable,
  useMaterialReactTable,
} from "material-react-table";
import { useTheme } from "@mui/material/styles";
import { getTableTypes } from "../../api/datasets";
import { tableOf, tableSourcePropType } from "../../utils/tableSource";
import { Trans, useTranslation } from "react-i18next";
import { getColorByColumnType } from "../../utils";
import {
  getColumnTypeLabel,
  getColumnTypeListLabel,
} from "../../utils/typesLists";
import { useTableLocalization } from "../../utils/useTableLocalization";

/**
 * Generic column selection component that can be reused across the application
 *
 * Features:
 * - Configurable cardinality constraints (min, max, exact)
 * - Data type filtering (allowed/restricted)
 * - Automatic selection based on cardinality rules
 * - Visual feedback for invalid/disabled columns
 * - Customizable grid columns and styling
 * - Validation callbacks for real-time feedback
 *
 * Usage:
 * - Any component requiring column selection with constraints
 *
 * @param {Object} props
 * @param {object} props.tableSource - The table whose columns are listed
 * @param {Object} props.inputCardinality - Cardinality requirements {min, max, exact} (optional)
 * @param {Array} props.allowedDtypes - Array of allowed dtype strings (optional)
 * @param {Array} props.allowedTypes - Array of allowed semantic type names (optional)
 * @param {Array} props.nonAllowedDtypes - Array of forbidden dtype strings (optional)
 * @param {Array} props.excludedColumnIds - Array of row ids that cannot be selected regardless of type (optional)
 * @param {Function} props.onSelectionChange - Callback when selection changes (selectedColumns) (optional)
 * @param {Function} props.onValidationChange - Callback when validation status changes (isValid) (optional)

 */
function ColumnSelector({
  tableSource,
  tool,
  inputCardinality = {},
  allowedDtypes = [],
  allowedTypes = [],
  nonAllowedDtypes = [],
  allowedColumnNames = null,
  excludedColumnIds = [],
  onSelectionChange = () => {},
  onValidationChange = () => {},
  columnTypes = null,
  optionLabels = {},
  initialSelection = [],
}) {
  const [rows, setRows] = useState([]);
  const [rowSelectionModel, setRowSelectionModel] = useState(initialSelection);
  const initialSelectionRef = useRef(initialSelection);
  // Primitives, so a new tableSource object with the same row does not
  // refetch the columns.
  const tableKind = tableSource?.source;
  const tableId = tableSource?.id;
  const { t } = useTranslation(["datasets", "common"]);
  const theme = useTheme();
  const localization = useTableLocalization();

  const toMRT = (ids) =>
    Object.fromEntries(ids.map((id) => [String(id), true]));
  const fromMRT = (sel) =>
    Object.keys(sel)
      .filter((k) => sel[k])
      .map(Number);

  const columns = useMemo(
    () => [
      {
        accessorKey: "id",
        header: t("common:index"),
        size: 60,
      },
      {
        accessorKey: "columnName",
        header: t("datasets:label.columnName"),
        flex: 1,
        // The underlying value stays the real column name/synthetic group
        // key (selection tracking and the caller's onSelectionChange both
        // depend on it). Only a converter's output group — the only rows
        // `optionLabels` ever has an entry for, never a raw column — gets
        // the RefChip-style label + type badge, so it looks identical to
        // that same group's chip in AppliedConvertersView; a plain raw
        // column keeps rendering as plain text, unchanged.
        Cell: ({ cell, row }) => {
          const key = cell.getValue();
          const rawLabel = optionLabels[key];
          if (!rawLabel) return key;
          // Drop a trailing "(slot)" — e.g. "SimpleImputer: output
          // (Integer)" — since the type badge right next to it already
          // shows that same value; text-only consumers of this same label
          // (e.g. the column Autocomplete elsewhere) keep the full string,
          // this strip only affects this chip's own rendering.
          const label = rawLabel.replace(/ \([^)]*\)$/, "");
          const type = row.original.valueType;
          return (
            <Chip
              size="small"
              label={
                <Box sx={{ display: "flex", alignItems: "center" }}>
                  <span>{label}</span>
                  {type && type !== t("common:unknown") && (
                    <Chip
                      label={getColumnTypeLabel(type, t)}
                      size="small"
                      sx={{
                        backgroundColor: (cellTheme) =>
                          getColorByColumnType(type, cellTheme),
                        color: "#fff",
                        fontWeight: 600,
                        fontSize: "body2.fontSize",
                        height: "18px",
                        ml: 1,
                      }}
                    />
                  )}
                </Box>
              }
            />
          );
        },
      },
      {
        accessorKey: "valueType",
        header: t("datasets:label.valueType"),
        flex: 0.5,
        Cell: ({ cell }) => getColumnTypeLabel(cell.getValue(), t),
      },
      {
        accessorKey: "dataType",
        header: t("datasets:label.dataType"),
        flex: 0.5,
      },
      {
        accessorKey: "order",
        header: t("datasets:label.selectedOrder"),
        flex: 0.5,
      },
    ],
    [t, optionLabels],
  );

  useEffect(() => {
    const toColumns = (types) =>
      Object.entries(types).map(([columnName, typeInfo], idx) => ({
        id: idx,
        columnName: columnName,
        valueType: typeInfo.type || t("common:unknown"),
        dataType: typeInfo.dtype || t("common:unknown"),
        order:
          initialSelectionRef.current.length > 0
            ? initialSelectionRef.current.indexOf(idx) + 1
            : idx,
      }));

    if (columnTypes !== null) {
      const cols = toColumns(columnTypes);
      setRows(cols);
      return;
    }

    const source = tableOf(tableKind, tableId);
    if (!source) return undefined;

    let isMounted = true;
    const fetchAllData = async () => {
      try {
        const types = await getTableTypes(source);
        if (!isMounted) return;
        const cols = toColumns(types);
        setRows(cols);
      } catch (error) {
        console.error("Error fetching dataset info/types:", error);
      }
    };

    fetchAllData();

    return () => {
      isMounted = false;
    };
  }, [tableKind, tableId, columnTypes]);

  // Validate current selection
  const isValidSelection = useCallback(
    (selection) => {
      if (selection.length === 0) {
        return inputCardinality.exact === 0;
      }

      if (
        inputCardinality.exact != null &&
        selection.length !== inputCardinality.exact
      ) {
        return false;
      }

      if (inputCardinality.min && selection.length < inputCardinality.min) {
        return false;
      }

      if (inputCardinality.max && selection.length > inputCardinality.max) {
        return false;
      }

      return true;
    },
    [inputCardinality],
  );
  const getValidColumnIds = useCallback(() => {
    if (inputCardinality.exact === 0) return [];
    return rows
      .filter((row) => {
        if (
          allowedColumnNames !== null &&
          !allowedColumnNames.has(row.columnName)
        ) {
          return false;
        }
        if (excludedColumnIds.includes(row.id)) {
          return false;
        }
        if (allowedTypes.length > 0 && !allowedTypes.includes(row.valueType)) {
          return false;
        }
        if (allowedDtypes.length > 0 && !allowedDtypes.includes(row.dataType)) {
          return false;
        }
        if (nonAllowedDtypes.length > 0) {
          const dtypeKey =
            row.dataType === t("common:unknown") ? "" : row.dataType;
          if (nonAllowedDtypes.includes(dtypeKey)) return false;
        }
        return true;
      })
      .map((row) => row.id);
  }, [
    rows,
    allowedDtypes,
    allowedTypes,
    nonAllowedDtypes,
    allowedColumnNames,
    excludedColumnIds,
  ]);

  // Deselect any already-selected column that becomes excluded (e.g. it was
  // picked as scope and then also set as the target column)
  useEffect(() => {
    if (excludedColumnIds.length === 0) return;
    const filtered = rowSelectionModel.filter(
      (id) => !excludedColumnIds.includes(id),
    );
    if (filtered.length === rowSelectionModel.length) return;
    setRowSelectionModel(filtered);
    setRows((prevRows) =>
      prevRows.map((row) => ({
        ...row,
        order: filtered.indexOf(row.id) + 1,
      })),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [excludedColumnIds, rowSelectionModel]);

  // Check if row is selectable - using useCallback for stability
  const isRowSelectable = useCallback(
    (params) => {
      const validIds = getValidColumnIds();
      const isColumnValid = validIds.includes(params.id);

      if (!isColumnValid) {
        return false;
      }

      const selectedCount = rowSelectionModel.length;
      const isAlreadySelected = rowSelectionModel.includes(params.id);

      // If already selected, always allow deselection
      if (isAlreadySelected) {
        return true;
      }

      // Check exact cardinality constraint
      if (inputCardinality.exact && selectedCount >= inputCardinality.exact) {
        return false;
      }

      // Check max cardinality constraint
      if (inputCardinality.max && selectedCount >= inputCardinality.max) {
        return false;
      }

      return true;
    },
    [getValidColumnIds, rowSelectionModel, inputCardinality],
  );

  const handleSelectAllRows = useCallback(() => {
    const limit = inputCardinality.exact || inputCardinality.max;
    const validIds = getValidColumnIds();
    const selectableIds = limit ? validIds.slice(0, limit) : validIds;
    const allSelectableSelected =
      selectableIds.length > 0 &&
      selectableIds.every((id) => rowSelectionModel.includes(id));

    handleSelection(allSelectableSelected ? {} : toMRT(selectableIds));
  }, [getValidColumnIds, rowSelectionModel, inputCardinality]);

  // Effect to update selection data and validation whenever rowSelectionModel changes
  useEffect(() => {
    if (rows.length > 0) {
      const selectedColumnsData = rowSelectionModel
        .map((selectedId, index) => {
          const row = rows.find((r) => r.id === selectedId);
          return row
            ? {
                ...row,
                order: index + 1,
              }
            : null;
        })
        .filter(Boolean);

      onSelectionChange(selectedColumnsData);

      const isValid = isValidSelection(rowSelectionModel);
      onValidationChange(isValid);
    }
  }, [
    rowSelectionModel,
    rows,
    isValidSelection,
    onSelectionChange,
    onValidationChange,
  ]);

  const handleSelection = (updaterOrValue) => {
    const newMRTSelection =
      typeof updaterOrValue === "function"
        ? updaterOrValue(toMRT(rowSelectionModel))
        : updaterOrValue;
    let selection = fromMRT(newMRTSelection);
    if (inputCardinality.max && selection.length > inputCardinality.max) {
      selection = selection.slice(0, inputCardinality.max);
    }
    const newRows = rows.map((row) => {
      const order = selection.indexOf(row.id) + 1;
      return { ...row, order };
    });

    setRows(newRows);
    setRowSelectionModel(selection);
  };

  const isTypeInvalid = useCallback(
    (rowId) => !getValidColumnIds().includes(rowId),
    [getValidColumnIds],
  );

  const columnSelectorTable = useMaterialReactTable({
    columns,
    data: rows,
    muiTableHeadCellProps: { align: "center" },
    muiTableBodyCellProps: ({ row }) => ({
      sx: {
        whiteSpace: "pre",
        ...(isTypeInvalid(row.original.id) && {
          color: theme.palette.text.disabled,
          textDecoration: "line-through",
          textDecorationColor: theme.palette.text.disabled,
        }),
      },
    }),
    enableRowSelection: (row) => isRowSelectable({ id: row.original.id }),
    onRowSelectionChange: handleSelection,
    state: { rowSelection: toMRT(rowSelectionModel) },
    getRowId: (row) => String(row.id),
    enableGlobalFilter: true,
    enableColumnFilters: false,
    enableColumnActions: false,
    enableSorting: false,
    enableDensityToggle: false,
    enableFullScreenToggle: false,
    enableHiding: false,
    enablePagination: true,
    autoResetPageIndex: false,
    muiPaginationProps: { rowsPerPageOptions: [10, 15, 20] },
    paginationDisplayMode: "pages",
    initialState: {
      pagination: { pageSize: 10, pageIndex: 0 },
      density: "compact",
    },
    mrtTheme: {
      baseBackgroundColor: theme.palette.background.paper,
    },
    muiTablePaperProps: {
      elevation: 0,
      sx: {
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        backgroundImage: "none",
      },
    },
    muiTableBodyRowProps: ({ row }) => ({
      sx: isTypeInvalid(row.original.id)
        ? {
            backgroundColor: theme.palette.ui.rowDisabled,
            opacity: 0.55,
            cursor: "not-allowed",
            pointerEvents: "none",
          }
        : {},
    }),
    muiSelectAllCheckboxProps: () => {
      const limit = inputCardinality.exact || inputCardinality.max;
      const validIds = getValidColumnIds();
      const selectableIds = limit ? validIds.slice(0, limit) : validIds;
      return {
        checked:
          selectableIds.length > 0 &&
          selectableIds.every((id) => rowSelectionModel.includes(id)),
        indeterminate:
          rowSelectionModel.length > 0 &&
          rowSelectionModel.length < selectableIds.length,
        onChange: handleSelectAllRows,
      };
    },
    localization,
  });

  const valid = isValidSelection(rowSelectionModel);

  return (
    <Box>
      {/* Column requirements */}
      <Box
        sx={{
          mb: 3,
          px: 4,
          py: 3,
          borderRadius: `${theme.layout.radius.surface}px`,
          backgroundColor: theme.palette.background.box,
          border: `1px solid ${theme.palette.ui.borderMed}`,
          textAlign: "left",
        }}
      >
        {Object.keys(inputCardinality).length > 0 && (
          <Typography variant="body2" sx={{ color: "text.secondary", mb: 1 }}>
            {t("datasets:label.requiredColumns", {
              exact: inputCardinality.exact,
              min: inputCardinality.min || 0,
              max: inputCardinality.max,
              context:
                inputCardinality.exact === 0
                  ? "none"
                  : inputCardinality.exact
                    ? "exact"
                    : inputCardinality.max
                      ? "range"
                      : "min",
            })}
          </Typography>
        )}

        <Typography
          variant="body2"
          sx={{
            fontWeight: 700,
            color: valid ? "success.main" : "error.main",
            letterSpacing: 0.3,
            mb: allowedTypes.length > 0 || allowedDtypes.length > 0 ? 1 : 0,
          }}
        >
          {t("datasets:label.selectedColumns", {
            count: rowSelectionModel.length,
          })}{" "}
          {valid ? "✓" : ""}
        </Typography>

        {/* Allowed value types (semantic) */}
        {allowedTypes.length > 0 && (
          <Typography
            variant="body2"
            sx={{
              color: "text.secondary",
              fontStyle: "italic",
              mt: 2,
            }}
          >
            <Trans i18nKey="datasets:label.allowedValueTypes">
              Allowed types:
              <Box
                component="span"
                sx={{ color: "secondary.main", fontWeight: 500 }}
              >
                {getColumnTypeListLabel(allowedTypes, t)}
              </Box>
            </Trans>
          </Typography>
        )}
        {/* Allowed data types */}
        {allowedDtypes.length > 0 && (
          <Typography
            variant="caption"
            sx={{ color: "text.secondary", mt: 1, display: "block" }}
          >
            {t("common:allowedTypes")}:{" "}
            <Box
              component="span"
              sx={{ color: "secondary.main", fontWeight: 500 }}
            >
              {getColumnTypeListLabel(allowedDtypes, t)}
            </Box>
          </Typography>
        )}

        {/* Excluded data types */}
        {nonAllowedDtypes.length > 0 && (
          <Typography
            variant="caption"
            sx={{ color: "warning.main", mt: 1, display: "block" }}
          >
            {t("datasets:label.excludedDataTypes", {
              dtypes: nonAllowedDtypes
                .map((d) =>
                  d === "" ? t("common:unknown") : getColumnTypeLabel(d, t),
                )
                .join(t("common:listSeparator")),
            })}
          </Typography>
        )}
      </Box>

      {tool?.metadata?.changes_row_count && (
        <Alert
          severity="warning"
          sx={{
            "& .MuiAlert-icon": { fontSize: 24 },
            bgcolor: (theme) => `${theme.palette.warning.main}40`,
            border: (theme) => `1px solid ${theme.palette.warning.main}`,
            "& \t.MuiAlert-message": {
              display: "flex",
              alignItems: "center",
            },
            mb: 1.5,
          }}
        >
          {t("datasets:message.changesRowCountWarning")}
        </Alert>
      )}

      {/* Data Grid */}
      <Box data-tour="column-selector">
        <MaterialReactTable table={columnSelectorTable} />
      </Box>
    </Box>
  );
}

ColumnSelector.propTypes = {
  tableSource: tableSourcePropType,
  tool: PropTypes.shape({
    metadata: PropTypes.shape({
      changes_row_count: PropTypes.bool,
    }),
  }),
  inputCardinality: PropTypes.shape({
    min: PropTypes.number,
    max: PropTypes.number,
    exact: PropTypes.number,
  }),
  allowedDtypes: PropTypes.array,
  allowedTypes: PropTypes.array,
  nonAllowedDtypes: PropTypes.array,
  excludedColumnIds: PropTypes.array,
  onSelectionChange: PropTypes.func,
  onValidationChange: PropTypes.func,
  optionLabels: PropTypes.object,
  initialSelection: PropTypes.arrayOf(PropTypes.number),
};

export default ColumnSelector;
