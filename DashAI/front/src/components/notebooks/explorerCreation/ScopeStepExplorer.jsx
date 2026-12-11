import { useState, useMemo } from "react";
import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import HelpIcon from "@mui/icons-material/Help";
import FormSchemaButtonGroup from "../../shared/FormSchemaButtonGroup";
import TargetColumnModal from "../../shared/TargetColumnModal";
import ColumnSelector from "../ColumnSelector";
import DocumentItemScope from "../documentNotebook/DocumentItemScope";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import { isDocumentNotebook } from "../notebookColumns";
import { useTranslation } from "react-i18next";

export default function ScopeStepExplorer({
  notebook,
  tool,
  setScopeColumns,
  targetColumn = null,
  setTargetColumn = () => {},
  nextStep,
  hideButtons = false,
}) {
  const theme = useTheme();
  const [isSelectionValid, setIsSelectionValid] = useState(false);
  const allowedDtypes = tool?.metadata?.allowed_dtypes || [];
  const inputCardinality = tool?.metadata?.input_cardinality || {};
  const nonAllowedDtypes = tool?.metadata?.non_allowed_dtypes || [];
  const { t } = useTranslation(["datasets", "common"]);
  const { columnTypes, itemSelection, explorersAndConverters } =
    useExplorersAndConverters();
  const isDocument = isDocumentNotebook(notebook);
  const allowedTypes =
    (isDocument && tool?.metadata?.document_allowed_types) ||
    tool?.metadata?.allowed_types ||
    [];
  // A column the explorer takes apart from the scope, declared by the
  // backend with its own name and description. Documents take none.
  const targetDeclaration = isDocument
    ? null
    : tool?.metadata?.target_column || null;
  const missingTarget = Boolean(targetDeclaration?.required && !targetColumn);
  const excludedColumnIds = useMemo(
    () => (targetColumn ? [targetColumn.idx - 1] : []),
    [targetColumn],
  );

  const allowedColumnNames = useMemo(() => {
    if (!tool?.metadata?.restricts_to_converter_columns) return null;
    const requiresClass = tool?.metadata?.requires_converter_class;
    if (!requiresClass) return null;
    const latest = [...explorersAndConverters]
      .filter(
        (item) =>
          item.type === "converter" &&
          item.status === 3 &&
          item.converter === requiresClass,
      )
      .sort((a, b) => (b.id || 0) - (a.id || 0))[0];
    if (!latest) return null;
    return new Set(
      (latest?.parameters?.scope?.columns || []).map((c) => c.columnName),
    );
  }, [explorersAndConverters, tool?.metadata]);

  const handleSubmit = () => {
    nextStep();
  };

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
      data-tour="column-selector-explorer-container"
    >
      {/* Content */}
      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
        <Typography
          variant="body2"
          sx={{ color: theme.palette.text.primary, mb: 3 }}
        >
          {isDocument
            ? t("datasets:documentNotebook.scopeExplorerDescription")
            : t("datasets:label.selectColumnsForExplorerScope")}
        </Typography>

        {isDocument ? (
          <DocumentItemScope
            notebookId={notebook.id}
            columnTypes={columnTypes}
            metadata={tool?.metadata}
            single
            initialSelection={itemSelection}
            onSelectionChange={(selected) => setScopeColumns(selected)}
            onValidationChange={(isValid) => setIsSelectionValid(isValid)}
          />
        ) : (
          <ColumnSelector
            file_path={notebook.file_path}
            inputCardinality={inputCardinality}
            allowedTypes={allowedTypes}
            allowedDtypes={allowedDtypes}
            nonAllowedDtypes={nonAllowedDtypes}
            allowedColumnNames={allowedColumnNames}
            excludedColumnIds={excludedColumnIds}
            onSelectionChange={(selected) => setScopeColumns(selected)}
            onValidationChange={(isValid) => setIsSelectionValid(isValid)}
          />
        )}
      </Box>

      {/* Buttons */}
      {!hideButtons && (
        <Box
          sx={{
            flexShrink: 0,
            display: "flex",
            alignItems: "center",
            gap: 1,
          }}
        >
          {targetDeclaration && (
            <>
              <TargetColumnModal
                updateTargetColumn={(column) =>
                  setTargetColumn({
                    idx: column.id + 1,
                    columnName: column.columnName,
                    valueType: column.valueType,
                    dataType: column.dataType,
                  })
                }
                targetColumnInitialValue={targetColumn?.idx ?? null}
                notebook={notebook}
                title={targetDeclaration.label}
                description={targetDeclaration.description}
                allowedTypes={targetDeclaration.allowed_types || []}
              />
              <Tooltip title={targetDeclaration.description} placement="top">
                <IconButton>
                  <HelpIcon />
                </IconButton>
              </Tooltip>
            </>
          )}
          <Box sx={{ flexGrow: 1 }}>
            <FormSchemaButtonGroup
              onFormSubmit={handleSubmit}
              error={!isSelectionValid || missingTarget}
              saveButtonText={
                Object.values(tool.schema.properties).length > 0
                  ? t("common:next")
                  : t("common:save")
              }
              data-tour="explorer-scope-next-button"
            />
          </Box>
        </Box>
      )}
    </Box>
  );
}
