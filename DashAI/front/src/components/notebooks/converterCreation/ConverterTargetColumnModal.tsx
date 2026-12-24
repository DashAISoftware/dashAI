import {
  useCallback,
  useEffect,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import {
  MaterialReactTable,
  useMaterialReactTable,
  type MRT_ColumnDef,
  type MRT_RowSelectionState,
  type MRT_Updater,
} from "material-react-table";
import { Box, Dialog } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import ViewColumnRoundedIcon from "@mui/icons-material/ViewColumnRounded";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { getTableTypes, type ITableSource } from "../../../api/datasets";
import { notebookTable } from "../../../utils/tableSource";
import { useTableLocalization } from "../../../utils/useTableLocalization";
import DialogHeaderView from "../../shared/DialogHeader";
import DashButton from "../../shared/DashButton";
import StepperNavigationFooter from "../../shared/StepperNavigationFooter";
import { InfoHeading } from "../../models/session/InfoSheet";
import { dialogSurfaceSx, iconTileSx } from "../../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;

export interface TargetColumn {
  id: number;
  columnName: string;
  valueType?: string;
  dataType?: string;
}

interface ConverterTargetColumnModalProps {
  updateClassColumn: (column: TargetColumn) => void;
  classColumnInitialValue?: number | null;
  notebook: { id?: number; file_path?: string; tableSource?: ITableSource };
}

type ColumnTypes = Record<string, { type?: string; dtype?: string }>;

export default function ConverterTargetColumnModal({
  updateClassColumn,
  classColumnInitialValue = null,
  notebook,
}: ConverterTargetColumnModalProps) {
  const theme = useTheme();
  const [open, setOpen] = useState(false);
  const [rowSelection, setRowSelection] = useState<MRT_RowSelectionState>({});
  const [datasetColumns, setDatasetColumns] = useState<TargetColumn[]>([]);
  const [loading, setLoading] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["common", "datasets"]);
  const localization = useTableLocalization();
  const missing = classColumnInitialValue === null;

  const columns: MRT_ColumnDef<TargetColumn>[] = [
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
  ];

  const notebookSource = notebookTable(notebook) as ITableSource | null;
  const tableKind = notebookSource?.source;
  const tableId = notebookSource?.id;

  const fetchDatasetColumns = useCallback(async () => {
    setLoading(true);
    try {
      if (!tableKind || tableId == null) return;
      const types = (await getTableTypes({
        source: tableKind,
        id: tableId,
      })) as unknown as ColumnTypes;
      setDatasetColumns(
        Object.keys(types).map((name, idx) => ({
          id: idx,
          columnName: name,
          valueType: types[name].type,
          dataType: types[name].dtype,
        })),
      );
    } catch (error) {
      enqueueSnackbar(t("datasets:error.fetchingDatasetColumns"), {
        variant: "error",
      });
      console.error("Failed to fetch dataset columns:", error);
    } finally {
      setLoading(false);
    }
  }, [tableKind, tableId, enqueueSnackbar, t]);

  useEffect(() => {
    if (!open) return;
    if (classColumnInitialValue !== null) {
      setRowSelection({ [String(classColumnInitialValue - 1)]: true });
    } else {
      setRowSelection({});
    }
    fetchDatasetColumns();
  }, [open, classColumnInitialValue, fetchDatasetColumns]);

  const handleRowSelectionChange = (
    updaterOrValue: MRT_Updater<MRT_RowSelectionState>,
  ) => {
    const newSelection =
      typeof updaterOrValue === "function"
        ? updaterOrValue(rowSelection)
        : updaterOrValue;
    const prevKeys = Object.keys(rowSelection).filter((k) => rowSelection[k]);
    const newKeys = Object.keys(newSelection).filter((k) => newSelection[k]);
    const added = newKeys.find((k) => !prevKeys.includes(k));
    setRowSelection(added !== undefined ? { [added]: true } : newSelection);
  };

  const selectedRowId = Object.keys(rowSelection).find((k) => rowSelection[k]);

  const handleOnSave = () => {
    if (selectedRowId === undefined) return;
    updateClassColumn(datasetColumns[parseInt(selectedRowId, 10)]);
    setOpen(false);
  };

  const table = useMaterialReactTable({
    columns,
    paginationDisplayMode: "pages",
    data: datasetColumns,
    muiTableHeadCellProps: { align: "center" },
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
    getRowId: (row) => String(row.id),
  });

  return (
    <>
      <DashButton
        startIcon={<ViewColumnRoundedIcon sx={{ fontSize: 17 }} />}
        onClick={() => setOpen(true)}
        aria-invalid={missing || undefined}
        sx={
          missing
            ? {
                color: "error.main",
                borderColor: alpha(theme.palette.error.main, 0.6),
                "&:hover:not(:disabled)": {
                  borderColor: theme.palette.error.main,
                  bgcolor: alpha(theme.palette.error.main, 0.06),
                },
              }
            : undefined
        }
      >
        {t("datasets:button.setColumn")}
      </DashButton>
      {open && (
        <Dialog
          open={open}
          onClose={() => setOpen(false)}
          fullWidth
          maxWidth={false}
          slotProps={{
            paper: {
              sx: [
                dialogSurfaceSx,
                {
                  width: { xs: "calc(100% - 32px)", md: 820, lg: 960 },
                  maxHeight: "calc(100% - 64px)",
                },
              ],
            },
          }}
        >
          <DialogHeader
            title={t("datasets:button.setColumn")}
            subtitle={t("datasets:label.selectTargetColumnDescription")}
            icon={
              <Box sx={iconTileSx(theme, theme.palette.primary.main, 32)}>
                <ViewColumnRoundedIcon sx={{ fontSize: 18 }} />
              </Box>
            }
            onClose={() => setOpen(false)}
          />
          <Box sx={{ px: 6, pt: 2, pb: 4, overflowY: "auto", minHeight: 0 }}>
            <InfoHeading>{t("datasets:label.classTargetColumn")}</InfoHeading>
            <MaterialReactTable table={table} />
          </Box>
          <Box sx={{ px: 6, pb: 5 }}>
            <StepperNavigationFooter
              onBack={() => setOpen(false)}
              onNext={handleOnSave}
              nextDisabled={selectedRowId === undefined}
              backLabel={t("common:back")}
              variant="save"
            />
          </Box>
        </Dialog>
      )}
    </>
  );
}
