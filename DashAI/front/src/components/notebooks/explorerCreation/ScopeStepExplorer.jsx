import { useState, useMemo } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import FormSchemaButtonGroup from "../../shared/FormSchemaButtonGroup";
import ColumnSelector from "../ColumnSelector";
import DocumentItemScope from "../documentNotebook/DocumentItemScope";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import { isDocumentNotebook } from "../notebookColumns";
import { notebookTable } from "../../../utils/tableSource";
import { useTranslation } from "react-i18next";

export default function ScopeStepExplorer({
  notebook,
  tool,
  scopeColumns,
  setScopeColumns,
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
  const { columnTypes, itemSelection, explorersAndConverters } =
    useExplorersAndConverters();
  const isDocument = isDocumentNotebook(notebook);
  const allowedTypes =
    (isDocument && tool?.metadata?.document_allowed_types) ||
    tool?.metadata?.allowed_types ||
    [];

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
            savedState={documentScope}
            onSelectionChange={(selected, scopeState) => {
              setScopeColumns(selected);
              setDocumentScope(scopeState);
            }}
            onValidationChange={(isValid) => setIsSelectionValid(isValid)}
          />
        ) : (
          <ColumnSelector
            tableSource={notebookTable(notebook)}
            inputCardinality={inputCardinality}
            allowedTypes={allowedTypes}
            allowedDtypes={allowedDtypes}
            nonAllowedDtypes={nonAllowedDtypes}
            allowedColumnNames={allowedColumnNames}
            initialSelection={scopeColumns.map((col) => col.id)}
            onSelectionChange={(selected) => setScopeColumns(selected)}
            onValidationChange={(isValid) => setIsSelectionValid(isValid)}
          />
        )}
      </Box>

      {/* Buttons */}
      {!hideButtons && (
        <FormSchemaButtonGroup
          onFormSubmit={handleSubmit}
          error={!isSelectionValid}
          saveButtonText={
            Object.values(tool.schema.properties).length > 0
              ? t("common:next")
              : t("common:save")
          }
          data-tour="explorer-scope-next-button"
        />
      )}
    </Box>
  );
}
