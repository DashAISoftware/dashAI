import React, { useEffect, useMemo, useState } from "react";
import { Box } from "@mui/material";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import { useSnackbar } from "notistack";
import ParameterStepExplorer from "./ParameterStepExplorer";
import ScopeStepExplorer from "./ScopeStepExplorer";
import { createNotebookExplorer, getExplorerById } from "../../../api/explorer";
import { enqueueExplorerJob } from "../../../api/job";
import { getDatasetTypesByFilePath } from "../../../api/datasets";
import { SchemaColumnsProvider } from "../../shared/SchemaColumnsContext";
import { isDocumentNotebook } from "../notebookColumns";
import { startJobPolling } from "../../../utils/jobPoller";
import { stripFolders } from "../../../utils/pathText";
import { useTranslation } from "react-i18next";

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
  // The dataset's columns, for the parameters whose value is a column. Null
  // until they arrive, and on a document, which has none.
  const [datasetColumns, setDatasetColumns] = useState(null);
  // Whether the columns could not be fetched: the column fields then take the
  // column's name as text instead of offering columns that never arrive.
  const [columnsFailed, setColumnsFailed] = useState(false);
  const isDocument = isDocumentNotebook(notebook);
  const fetchesColumns = !isDocument && Boolean(notebook?.file_path);

  const { setExplorersAndConverters, setLastAddedItemId } =
    useExplorersAndConverters();
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["datasets", "common"]);

  useEffect(() => {
    if (!fetchesColumns) return undefined;
    let cancelled = false;
    setDatasetColumns(null);
    setColumnsFailed(false);
    getDatasetTypesByFilePath(notebook.file_path)
      .then((types) => {
        if (cancelled) return;
        setDatasetColumns(
          Object.keys(types).map((name) => ({
            columnName: name,
            valueType: types[name].type,
            dataType: types[name].dtype,
          })),
        );
      })
      .catch((error) => {
        console.error("Error fetching the dataset columns:", error);
        if (!cancelled) {
          setColumnsFailed(true);
          enqueueSnackbar(t("datasets:error.fetchingDatasetColumns"), {
            variant: "error",
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [fetchesColumns, notebook?.file_path, enqueueSnackbar, t]);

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
                name: tool.name,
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
                    stripFolders(result?.error_msg) || t("common:unknownError"),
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
      enqueueSnackbar(t("datasets:error.failedToCreateExplorer"), {
        variant: "error",
      });
    }
  };

  // A document has no columns to offer. Columns that could not be fetched,
  // or a notebook with no data file to fetch them from, are not known: the
  // column fields then take the column's name as text.
  let columnsForForm = datasetColumns;
  if (isDocument) columnsForForm = [];
  else if (!fetchesColumns || columnsFailed) columnsForForm = null;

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
          columns={columnsForForm}
          scopeColumnNames={scopeColumnNames}
          loading={fetchesColumns && !columnsFailed && datasetColumns === null}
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
