import React, { useMemo, useState } from "react";
import { Box } from "@mui/material";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import { useSnackbar } from "notistack";
import ParameterStepExplorer from "./ParameterStepExplorer";
import ScopeStepExplorer from "./ScopeStepExplorer";
import { createNotebookExplorer, getExplorerById } from "../../../api/explorer";
import { enqueueExplorerJob } from "../../../api/job";
import { SchemaColumnsProvider } from "../../../contexts/SchemaColumnsContext";
import { useNotebookColumns } from "../notebookColumns";
import { startJobPolling } from "../../../utils/jobPoller";
import { schemaHasColumnField } from "../../../utils/schema";
import { useTranslation } from "react-i18next";
import redactPaths from "../../../utils/redactPaths";

export default function FormExplorerSection({
  step,
  setStep,
  handleClose,
  tool,
  notebook,
  hideButtons = false,
}) {
  const [scopeColumns, setScopeColumns] = useState([]);
  const [documentScope, setDocumentScope] = useState(null);
  // Only a form with a column field needs the dataset's columns.
  const needsColumns = useMemo(
    () => schemaHasColumnField(tool?.schema),
    [tool?.schema],
  );
  const { columns: datasetColumns, loading: loadingColumns } =
    useNotebookColumns(notebook, needsColumns);

  const { setExplorersAndConverters, setLastAddedItemId } =
    useExplorersAndConverters();
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["datasets", "common"]);

  const scopeColumnNames = useMemo(
    () => scopeColumns.map((column) => column.columnName),
    [scopeColumns],
  );

  const handleSaveExplorer = async (params) => {
    try {
      const selectedColumns = scopeColumns.map((c) => ({
        columnName: c.columnName,
        ...(c.valueType ? { valueType: c.valueType } : {}),
        ...(c.dataType ? { dataType: c.dataType } : {}),
        ...(c.id !== undefined ? { id: c.id } : {}),
        ...(c.order !== undefined ? { order: c.order } : {}),
        ...(c.kinds ? { kinds: c.kinds } : {}),
        ...(c.positions ? { positions: c.positions } : {}),
      }));
      const created = await createNotebookExplorer(
        notebook.id,
        selectedColumns,
        tool.name,
        params,
      );
      const data = { ...created, type: "explorer" };
      setExplorersAndConverters((prev) => [...prev, data]);
      setLastAddedItemId({ id: data.id, type: "explorer" });

      const response = await enqueueExplorerJob(created.id);

      if (response && response.id) {
        const jobId = response.id;

        const syncExplorerStatus = async () => {
          try {
            const updated = await getExplorerById(created.id);
            setExplorersAndConverters((prev) =>
              prev.map((item) =>
                item.id === created.id && item.type === "explorer"
                  ? { ...item, status: updated.status }
                  : item,
              ),
            );
          } catch (error) {
            console.error("Failed to refresh explorer status:", error);
          }
        };

        startJobPolling(
          jobId,
          () => {
            enqueueSnackbar(
              t("datasets:message.explorerProcessedSuccessfully", {
                name: tool.display_name || tool.name,
              }),
              {
                variant: "success",
              },
            );
            syncExplorerStatus();
          },
          (result) => {
            if (result?.status === "cancelled") {
              enqueueSnackbar(t("common:jobQueue.jobCancelled"), {
                variant: "info",
              });
            } else {
              enqueueSnackbar(
                t("datasets:error.errorProcessingExplorer", {
                  error:
                    redactPaths(result?.error_msg || "") ||
                    t("common:unknownError"),
                }),
                { variant: "error" },
              );
            }
            syncExplorerStatus();
          },
        );
      }
      handleClose();
    } catch (error) {
      console.error("Error creating explorer:", error);
      // The backend says what to change, such as a parameter rule that does
      // not hold: show it instead of a bare failure.
      const detail = error?.response?.data?.detail;
      enqueueSnackbar(
        typeof detail === "string" && detail !== ""
          ? t("datasets:error.failedToCreateExplorerWithDetail", {
              error: redactPaths(detail),
            })
          : t("datasets:error.failedToCreateExplorer"),
        { variant: "error" },
      );
    }
  };

  return (
    <Box
      sx={{
        overflow: "visible",
        display: "flex",
        flexDirection: "column",
        flex: 1,
        maxHeight: "100%",
        minHeight: 0,
      }}
    >
      {step === 0 && (
        <ScopeStepExplorer
          notebook={notebook}
          tool={tool}
          scopeColumns={scopeColumns}
          setScopeColumns={setScopeColumns}
          documentScope={documentScope}
          setDocumentScope={setDocumentScope}
          nextStep={
            Object.values(tool.schema.properties).length > 0
              ? () => setStep((s) => s + 1)
              : () => handleSaveExplorer({})
          }
          hideButtons={hideButtons}
        />
      )}

      {step === 1 && (
        <SchemaColumnsProvider
          columns={datasetColumns}
          scopeColumnNames={scopeColumnNames}
          loading={loadingColumns}
        >
          <ParameterStepExplorer
            explorer={tool.name}
            initialParams={{}}
            handleSaveExplorer={handleSaveExplorer}
            setStep={setStep}
            hideButtons={hideButtons}
          />
        </SchemaColumnsProvider>
      )}
    </Box>
  );
}
