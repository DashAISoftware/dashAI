import { useState, useMemo, useCallback } from "react";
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
  scopeColumns,
  setScopeColumns,
  targetColumn = null,
  setTargetColumn = () => {},
  documentScope,
  setDocumentScope,
  nextStep,
  hideButtons = false,
}) {
  const theme = useTheme();
  const [isSelectionValid, setIsSelectionValid] = useState(false);
  const allowedDtypes = tool?.metadata?.allowed_dtypes || [];
  const inputCardinality = tool?.metadata?.input_cardinality || {};
  const nonAllowedDtypes = tool?.metadata?.non_allowed_dtypes || [];
  const { t } = useTranslation(["datasets", "common"]);
  const { columnTypes, itemSelection } = useExplorersAndConverters();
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

  const handleTargetColumn = useCallback(
    (column) =>
      setTargetColumn({
        idx: column.id + 1,
        columnName: column.columnName,
        valueType: column.valueType,
        dataType: column.dataType,
      }),
    [setTargetColumn],
  );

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
            savedState={documentScope}
            onSelectionChange={(selected, scopeState) => {
              setScopeColumns(selected);
              setDocumentScope(scopeState);
            }}
            onValidationChange={(isValid) => setIsSelectionValid(isValid)}
          />
        ) : (
          <ColumnSelector
            file_path={notebook.file_path}
            inputCardinality={inputCardinality}
            allowedTypes={allowedTypes}
            allowedDtypes={allowedDtypes}
            nonAllowedDtypes={nonAllowedDtypes}
            excludedColumnIds={excludedColumnIds}
            // Read once, when the selector mounts: the scope chosen before
            // going back.
            initialSelection={scopeColumns.map((col) => col.id)}
            // Stable callbacks: ColumnSelector reports the selection from an
            // effect that depends on them, so a new function on every render
            // would report it again and render in a loop.
            onSelectionChange={setScopeColumns}
            onValidationChange={setIsSelectionValid}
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
                updateTargetColumn={handleTargetColumn}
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
