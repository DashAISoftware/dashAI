import React, { useState } from "react";
import { Box } from "@mui/material";
import { getConverterById, saveConverter } from "../../../api/converter";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import { useSnackbar } from "notistack";
import ParameterStepConverter from "./ParameterStepConverter";
import ScopeStepConverter from "./ScopeStepConverter";
import { startJobPolling } from "../../../utils/jobPoller";
import { enqueueConverterJob } from "../../../api/job";
import {
  fetchNotebookColumnTypes,
  isDocumentNotebook,
} from "../notebookColumns";
import { useTranslation } from "react-i18next";
import redactPaths from "../../../utils/redactPaths";

export default function FormConverterSection({
  step,
  setStep,
  handleClose,
  tool,
  notebook,
  hideButtons = false,
}) {
  const [targetColumn, setTargetColumn] = useState(null);
  const [rows, setRows] = useState([]);
  const [columns, setColumns] = useState([]);
  const [documentScope, setDocumentScope] = useState(null);
  const { setExplorersAndConverters, setColumnTypes, setLastAddedItemId } =
    useExplorersAndConverters();
  const { enqueueSnackbar, closeSnackbar } = useSnackbar();
  const { t } = useTranslation(["common", "datasets"]);

  // A document is rewritten in place: there are no columns to drop, so the
  // option is hidden there (the backend ignores it on documents anyway).
  const excludeFields = isDocumentNotebook(notebook)
    ? ["drop_source_columns"]
    : [];
  const hasVisibleParams = Object.keys(tool.schema.properties).some(
    (name) => !excludeFields.includes(name),
  );

  const handleSaveConverter = async (params) => {
    const data = {
      notebook_id: notebook.id,
      converter: tool.name,
      parameters: {
        params: params,
        scope: {
          columns: columns,
          rows: rows,
        },
        order: 1,
        target: targetColumn,
      },
    };

    saveConverter(data)
      .then((response) => {
        const data = { ...response, type: "converter" };
        setExplorersAndConverters((prev) => [...prev, data]);
        setLastAddedItemId({ id: data.id, type: "converter" });

        const syncConverterStatus = async () => {
          try {
            const updated = await getConverterById(data.id);
            setExplorersAndConverters((prev) =>
              prev.map((item) =>
                item.id === data.id && item.type === "converter"
                  ? { ...item, status: updated.status }
                  : item,
              ),
            );

            if (updated.status === 3 && notebook?.file_path) {
              fetchNotebookColumnTypes(notebook)
                .then((types) => setColumnTypes(types ?? {}))
                .catch(console.error);
            }
          } catch (error) {
            console.error("Failed to refresh converter status:", error);
          }
        };

        enqueueConverterJob(data.id)
          .then((jobResponse) => {
            const createdKey = enqueueSnackbar(
              t("datasets:message.converterCreated", {
                name: tool.display_name || tool.name,
              }),
              {
                variant: "success",
              },
            );
            if (jobResponse && jobResponse.id) {
              startJobPolling(
                jobResponse.id,

                () => {
                  closeSnackbar(createdKey);
                  enqueueSnackbar(
                    t("datasets:message.converterProcessed", {
                      name: tool.display_name || tool.name,
                    }),
                    {
                      variant: "success",
                    },
                  );

                  syncConverterStatus();
                },

                (result) => {
                  closeSnackbar(createdKey);
                  if (result?.status === "cancelled") {
                    enqueueSnackbar(t("common:jobQueue.jobCancelled"), {
                      variant: "info",
                    });
                  } else {
                    console.error("Converter job failed:", result);
                    enqueueSnackbar(
                      t("datasets:error.converterFailedWithInfo", {
                        error:
                          redactPaths(result?.error_msg || "") ||
                          t("common:unknownError"),
                      }),
                      { variant: "error" },
                    );
                  }

                  syncConverterStatus();
                },
              );
            }
          })
          .catch((error) => {
            console.error("Error enqueuing converter job:", error);
            enqueueSnackbar(t("datasets:error.processConverterError"), {
              variant: "error",
            });
          });
      })
      .catch((error) => {
        console.error("Error creating converter:", error);
        enqueueSnackbar(t("datasets:error.createConverterError"), {
          variant: "error",
        });
      })
      .finally(() => {
        handleClose();
      });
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
        <ScopeStepConverter
          supervised={tool.metadata.supervised}
          targetColumn={targetColumn}
          setTargetColumn={setTargetColumn}
          tool={tool}
          rows={rows}
          setRows={setRows}
          columns={columns}
          setColumns={setColumns}
          documentScope={documentScope}
          setDocumentScope={setDocumentScope}
          notebook={notebook}
          nextStep={
            hasVisibleParams
              ? () => setStep((s) => s + 1)
              : () => handleSaveConverter({})
          }
          hideButtons={hideButtons}
        />
      )}

      {step === 1 && (
        <ParameterStepConverter
          converter={tool.name}
          tool={tool}
          selectedColumns={columns}
          initialParams={{}}
          handleSaveConverter={handleSaveConverter}
          setStep={setStep}
          hideButtons={hideButtons}
          excludeFields={excludeFields}
        />
      )}
    </Box>
  );
}
