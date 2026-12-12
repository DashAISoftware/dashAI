import React, { useState, useEffect, useMemo } from "react";
import {
  MaterialReactTable,
  useMaterialReactTable,
} from "material-react-table";
import PropTypes from "prop-types";
import {
  Box,
  IconButton,
  Typography,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  DialogActions,
} from "@mui/material";
import { Close as CloseIcon, ViewColumn } from "@mui/icons-material";
import { getDatasetTypesByFilePath } from "../../api/datasets";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { useTableLocalization } from "../../utils/useTableLocalization";

/**
 * SET COLUMN: picks one column of the notebook apart from the scope, such as
 * the target of a supervised converter or the labels an explorer groups by.
 * The caller names the column's role: this modal knows nothing about it.
 * @param {Object} props
 * @param {Function} props.updateTargetColumn - Receives the chosen column
 * @param {number} props.targetColumnInitialValue - 1-based index of the column already set
 * @param {Object} props.notebook - notebook whose columns are listed
 * @param {string} props.title - Name of the column's role
 * @param {string} props.description - What the column is used for
 * @param {string[]} props.allowedTypes - Value types offered; empty offers every column
 */
const TargetColumnModal = ({
  updateTargetColumn,
  targetColumnInitialValue = null,
  notebook,
  title,
  description,
  allowedTypes = [],
}) => {
  const [open, setOpen] = useState(false);
  // rowSelection is an MRT selection map: { [rowId]: boolean }
  const [rowSelection, setRowSelection] = useState({});
  const [datasetColumns, setDatasetColumns] = useState([]);
  const [loading, setLoading] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["common", "datasets"]);
  const localization = useTableLocalization();

  const columns = useMemo(
    () => [
      {
        accessorKey: "columnName",
        header: t("datasets:label.columnName"),
        grow: 1,
      },
      {
        accessorKey: "valueType",
        header: t("datasets:label.valueType"),
        grow: 0.5,
      },
      {
        accessorKey: "dataType",
        header: t("datasets:label.dataType"),
        grow: 0.5,
      },
    ],
    [t],
  );

  useEffect(() => {
    if (open) {
      // initialValue is 1-based column index; convert to 0-based row id
      if (targetColumnInitialValue !== null) {
        const rowId = String(targetColumnInitialValue - 1);
        setRowSelection({ [rowId]: true });
      } else {
        setRowSelection({});
      }
      fetchDatasetColumns();
    }
  }, [open, targetColumnInitialValue]);

  const fetchDatasetColumns = async () => {
    setLoading(true);
    try {
      const types = await getDatasetTypesByFilePath(notebook.file_path);
      const rowsArray = Object.keys(types).map((name, idx) => ({
        id: idx,
        columnName: name,
        valueType: types[name].type,
        dataType: types[name].dtype,
      }));
      setDatasetColumns(rowsArray);
    } catch (error) {
      enqueueSnackbar(t("datasets:error.fetchingDatasetColumns"), {
        variant: "error",
      });
      if (error.response) {
        console.error("Response error:", error.message);
      } else if (error.request) {
        console.error("Request error", error.request);
      } else {
        console.error("Unknown Error", error.message);
      }
    } finally {
      setLoading(false);
    }
  };

  // Keep only the most recently selected row (single selection)
  const handleRowSelectionChange = (updaterOrValue) => {
    const newSelection =
      typeof updaterOrValue === "function"
        ? updaterOrValue(rowSelection)
        : updaterOrValue;

    // Enforce single selection: if more than one row is selected,
    // keep only the newly added one
    const prevKeys = Object.keys(rowSelection).filter((k) => rowSelection[k]);
    const newKeys = Object.keys(newSelection).filter((k) => newSelection[k]);
    const added = newKeys.find((k) => !prevKeys.includes(k));

    if (added !== undefined) {
      setRowSelection({ [added]: true });
    } else {
      setRowSelection(newSelection);
    }
  };

  const selectedRowId = Object.keys(rowSelection).find((k) => rowSelection[k]);

  const handleOnSave = () => {
    if (selectedRowId === undefined) {
      return;
    }
    const idx = parseInt(selectedRowId, 10);
    updateTargetColumn(datasetColumns[idx]);
    setOpen(false);
  };

  // Row ids stay the position in the whole dataset, so the 1-based index
  // the caller stores still points at the same column. Memoised: a new
  // data array on every render makes the table reset its page, which
  // renders again, and the app hangs.
  const allowedTypesKey = allowedTypes.join("|");
  const offeredColumns = useMemo(
    () =>
      allowedTypes.length > 0
        ? datasetColumns.filter((column) =>
            allowedTypes.includes(column.valueType),
          )
        : datasetColumns,
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [datasetColumns, allowedTypesKey],
  );

  const table = useMaterialReactTable({
    columns,
    data: offeredColumns,
    muiTableBodyCellProps: { sx: { whiteSpace: "pre" } },
    localization,
    initialState: {
      density: "compact",
      pagination: { pageSize: 25, pageIndex: 0 },
    },
    state: { rowSelection, isLoading: loading },
    onRowSelectionChange: handleRowSelectionChange,
    enableRowSelection: true,
    enableMultiRowSelection: false,
    enableGlobalFilter: true,
    autoResetPageIndex: false,
    getRowId: (row) => String(row.id),
  });

  return (
    <React.Fragment>
      <Button
        startIcon={<ViewColumn />}
        onClick={() => setOpen(true)}
        variant="outlined"
        size="small"
        sx={{
          color: targetColumnInitialValue === null ? "error.main" : "inherit",
          borderColor:
            targetColumnInitialValue === null ? "error.main" : "inherit",
          "&:hover": {
            borderColor:
              targetColumnInitialValue === null ? "error.main" : "inherit",
            backgroundColor:
              targetColumnInitialValue === null ? "error.light" : "inherit",
          },
        }}
      >
        {t("datasets:button.setColumn")}
      </Button>
      {open && (
        <Dialog
          open={open}
          onClose={() => setOpen(false)}
          slotProps={{
            paper: {
              sx: {
                width: { md: 820, lg: 1000 },
                maxHeight: { lg: 700, xl: "auto" },
                maxWidth: 2000,
                transition: "width 0.3s ease, height 0.3s ease",
              },
            },
          }}
        >
          <DialogTitle sx={{ bgcolor: "background.paper" }}>
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
              }}
            >
              {t("datasets:button.setColumn")}
              <IconButton
                onClick={() => setOpen(false)}
                size="small"
                sx={{ color: "text.secondary" }}
              >
                <CloseIcon />
              </IconButton>
            </Box>
          </DialogTitle>

          <DialogContent dividers sx={{ bgcolor: "background.paper" }}>
            <Box>
              <Typography variant="h6" sx={{ mb: 2 }}>
                {title}
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 4 }}>
                {description}
              </Typography>
              <MaterialReactTable table={table} />
            </Box>
          </DialogContent>

          <DialogActions sx={{ p: 4, bgcolor: "background.paper" }}>
            <Button variant="outlined" onClick={() => setOpen(false)}>
              {t("common:back")}
            </Button>
            <Button
              variant="contained"
              onClick={handleOnSave}
              disabled={selectedRowId === undefined}
            >
              {t("common:save")}
            </Button>
          </DialogActions>
        </Dialog>
      )}
    </React.Fragment>
  );
};

TargetColumnModal.propTypes = {
  updateTargetColumn: PropTypes.func.isRequired,
  targetColumnInitialValue: PropTypes.number,
  notebook: PropTypes.shape({
    file_path: PropTypes.string,
  }).isRequired,
  title: PropTypes.string.isRequired,
  description: PropTypes.string.isRequired,
  allowedTypes: PropTypes.arrayOf(PropTypes.string),
};

export default TargetColumnModal;
