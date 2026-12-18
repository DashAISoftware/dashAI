import { useEffect, useState } from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { getDatasetTypesByFilePath } from "../../api/datasets";
import { getNotebookColumns } from "../../api/notebook";

export const isDocumentNotebook = (notebook) =>
  notebook?.data_kind === "document";

export function fetchNotebookColumnTypes(notebook) {
  return isDocumentNotebook(notebook)
    ? getNotebookColumns(notebook.id)
    : getDatasetTypesByFilePath(notebook.file_path);
}

// One array for a document, so its columns keep their identity between renders.
const NO_COLUMNS = [];

/**
 * The columns of a notebook's dataset, as a `SchemaColumnsProvider` takes them.
 *
 * A document has no columns: an empty list. Columns that could not be fetched,
 * or a notebook with no data file to fetch them from, are not known: null, and
 * the column fields take the column's name as text. A failed fetch is also
 * reported to the user.
 *
 * @param {object} notebook the notebook whose dataset's columns are wanted
 * @returns {{columns: ?Array.<{columnName: string, valueType: string,
 *   dataType: string}>, loading: boolean}} the columns, and whether they are
 *   still on their way
 */
export function useNotebookColumns(notebook) {
  const isDocument = isDocumentNotebook(notebook);
  const filePath = isDocument ? null : (notebook?.file_path ?? null);
  const [columns, setColumns] = useState(null);
  const [failed, setFailed] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation("datasets");

  useEffect(() => {
    if (!filePath) return undefined;
    let cancelled = false;
    setColumns(null);
    setFailed(false);
    getDatasetTypesByFilePath(filePath)
      .then((types) => {
        if (cancelled) return;
        setColumns(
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
          setFailed(true);
          enqueueSnackbar(t("datasets:error.fetchingDatasetColumns"), {
            variant: "error",
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [filePath, enqueueSnackbar, t]);

  if (isDocument) return { columns: NO_COLUMNS, loading: false };
  if (!filePath || failed) return { columns: null, loading: false };
  return { columns, loading: columns === null };
}
