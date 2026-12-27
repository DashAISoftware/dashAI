import { useState, useEffect, useMemo } from "react";
import { Box, Typography, Tooltip, IconButton } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ConverterClassColumnModal from "./ConverterTargetColumnModal";
import HelpOutlineRoundedIcon from "@mui/icons-material/HelpOutlineRounded";
import FormSchemaButtonGroup from "../../shared/FormSchemaButtonGroup";
import ColumnSelector from "../ColumnSelector";
import { RowSelector } from "../RowSelector";
import { getTableInfo } from "../../../api/datasets";
import { notebookTable, tableOf } from "../../../utils/tableSource";
import { useTourContext } from "../../tour/TourProvider";
import { useTranslation } from "react-i18next";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import DocumentItemScope from "../documentNotebook/DocumentItemScope";
import { isDocumentNotebook } from "../notebookColumns";

export default function ScopeStepConverter({
  supervised,
  targetColumn,
  setTargetColumn,
  tool,
  rows,
  setRows,
  columns,
  setColumns,
  documentScope,
  setDocumentScope,
  notebook,
  nextStep,
  hideButtons = false,
}) {
  const theme = useTheme();
  const [datasetInfo, setDatasetInfo] = useState(0);
  const tourContext = useTourContext();
  const allowedDtypes = tool?.metadata?.allowed_dtypes || [];
  const nonAllowedDtypes = tool?.metadata?.non_allowed_dtypes || [];
  const inputCardinality = tool?.metadata?.input_cardinality || {};
  const { t } = useTranslation(["common", "datasets"]);
  const { columnTypes, itemSelection } = useExplorersAndConverters();
  const isDocument = isDocumentNotebook(notebook);
  const table = notebookTable(notebook);
  const tableKind = table?.source;
  const tableId = table?.id;
  const allowedTypes =
    (isDocument && tool?.metadata?.document_allowed_types) ||
    tool?.metadata?.allowed_types ||
    [];
  const excludedColumnIds = useMemo(
    () => (targetColumn ? [targetColumn.idx - 1] : []),
    [targetColumn],
  );

  const handleSubmit = () => {
    nextStep();
    if (tourContext && tourContext.run) {
      setTimeout(() => {
        tourContext.nextStep();
      }, 500);
    }
  };
  const [isColumnSelectionValid, setIsColumnSelectionValid] = useState(false);
  const [isRowSelectionValid, setIsRowSelectionValid] = useState(true);

  useEffect(() => {
    const source = tableOf(tableKind, tableId);
    if (isDocument || !source) return undefined;
    let isMounted = true;

    const fetchAllData = async () => {
      try {
        const data = await getTableInfo(source);
        if (!isMounted) return;
        setDatasetInfo(data);
      } catch (error) {
        console.error("Error fetching dataset info:", error);
      }
    };

    fetchAllData();

    return () => {
      isMounted = false;
    };
  }, [tableKind, tableId, isDocument]);

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        flex: 1,
        height: "100%",
        gap: 2,
        minHeight: 0,
      }}
      data-tour="column-selector-converter-container"
    >
      {/* Content */}
      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: 2,
        }}
      >
        {isDocument ? (
          <>
            <Typography
              variant="body2"
              sx={{ color: theme.palette.text.primary, mb: 1 }}
            >
              {t("datasets:documentNotebook.scopeConverterDescription")}
            </Typography>
            <DocumentItemScope
              notebookId={notebook.id}
              columnTypes={columnTypes}
              metadata={tool?.metadata}
              initialSelection={itemSelection}
              savedState={documentScope}
              onSelectionChange={(columnsInfo, scopeState) => {
                setColumns(
                  columnsInfo.map((col) => ({
                    idx: col.id + 1,
                    columnName: col.columnName,
                    valueType: col.valueType,
                    dataType: col.dataType,
                    ...(col.kinds ? { kinds: col.kinds } : {}),
                    ...(col.positions ? { positions: col.positions } : {}),
                  })),
                );
                setDocumentScope(scopeState);
              }}
              onValidationChange={(isValid) =>
                setIsColumnSelectionValid(isValid)
              }
            />
          </>
        ) : (
          <>
            <Typography
              variant="body2"
              sx={{ color: theme.palette.text.primary, mb: 1 }}
            >
              {t("datasets:label.selectScopeDescriptionColumns")}
            </Typography>
            {/* Scope selection UI */}
            <ColumnSelector
              tableSource={table}
              tool={tool}
              allowedTypes={allowedTypes}
              allowedDtypes={allowedDtypes}
              nonAllowedDtypes={nonAllowedDtypes}
              excludedColumnIds={excludedColumnIds}
              inputCardinality={inputCardinality}
              columnTypes={columnTypes}
              initialSelection={columns.map((col) => col.idx - 1)}
              onSelectionChange={(columnsInfo) => {
                const processedColumns = columnsInfo.map((col) => ({
                  idx: col.id + 1,
                  columnName: col.columnName,
                  valueType: col.valueType,
                  dataType: col.dataType,
                }));
                setColumns(processedColumns);
              }}
              onValidationChange={(isValid) =>
                setIsColumnSelectionValid(isValid)
              }
            />
            <Typography
              variant="body2"
              sx={{ color: theme.palette.text.secondary }}
            >
              {t("datasets:label.selectScopeDescriptionRows")}
            </Typography>
            <RowSelector
              totalRows={datasetInfo?.total_rows || 0}
              initialRows={rows.map((row) => row - 1)}
              onSelectionChange={(selectedRows) => {
                setRows(selectedRows.map((row) => row + 1));
              }}
              onValidationChange={setIsRowSelectionValid}
            />
          </>
        )}
      </Box>

      {/* Buttons */}
      <Box
        sx={{
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          gap: 1,
          mt: "auto",
          pt: 3,
          borderTop: 1,
          borderColor: "divider",
        }}
      >
        {supervised && !isDocument && (
          <ConverterClassColumnModal
            updateClassColumn={(column) => {
              const processedColumn = {
                idx: column.id + 1,
                columnName: column.columnName,
                valueType: column.valueType,
                dataType: column.dataType,
              };
              setTargetColumn(processedColumn);
            }}
            classColumnInitialValue={targetColumn?.idx}
            notebook={notebook}
          />
        )}
        {supervised && !isDocument && (
          <Tooltip
            title={t("datasets:label.helpSelectClassColumn")}
            placement="top"
          >
            <IconButton
              size="small"
              aria-label={t("datasets:label.helpSelectClassColumn")}
              sx={{
                borderRadius: `${theme.layout.radius.control}px`,
                color: "text.secondary",
                "&:hover": { color: "primary.main" },
              }}
            >
              <HelpOutlineRoundedIcon sx={{ fontSize: 18 }} />
            </IconButton>
          </Tooltip>
        )}

        <Box sx={{ flexGrow: 1 }}>
          <FormSchemaButtonGroup
            onFormSubmit={handleSubmit}
            error={
              !isColumnSelectionValid ||
              (!isDocument && !isRowSelectionValid) ||
              (supervised && !isDocument ? !targetColumn : false)
            }
            saveButtonText={
              Object.values(tool.schema.properties).length > 0
                ? t("common:next")
                : t("common:save")
            }
            data-tour="converter-scope-next-button"
            sx={{ borderTop: 0, pt: 0, mt: 0 }}
          />
        </Box>
      </Box>
    </Box>
  );
}
