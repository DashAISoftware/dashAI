import { useEffect, useState } from "react";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { getTableTypes } from "../../api/datasets";
import { notebookTable } from "../../utils/tableSource";
import { getNotebookColumns } from "../../api/notebook";

export const isDocumentNotebook = (notebook) =>
  notebook?.data_kind === "document";

export function fetchNotebookColumnTypes(notebook) {
  return isDocumentNotebook(notebook)
    ? getNotebookColumns(notebook.id)
    : getTableTypes(notebookTable(notebook));
}

// One array for a document, so its columns keep their identity between renders.
const NO_COLUMNS = [];

/**
 * The columns of a notebook's dataset, as a `SchemaColumnsProvider` takes them.
 *
 * A document has no columns: an empty list. Columns that could not be fetched,
 * or a notebook with no table to fetch them from, are not known: null, and
 * the column fields take the column's name as text. A failed fetch is also
 * reported to the user.
 *
 * Nothing is fetched while `enabled` is false, such as for a form with no
 * column field: the columns are then null, and not on their way.
 *
 * @param {object} notebook the notebook whose dataset's columns are wanted
 * @param {boolean} enabled whether the columns are wanted at all
 * @returns {{columns: ?Array.<{columnName: string, valueType: string,
 *   dataType: string}>, loading: boolean}} the columns, and whether they are
 *   still on their way
 */
export function useNotebookColumns(notebook, enabled = true) {
  const isDocument = isDocumentNotebook(notebook);
  const table = isDocument || !enabled ? null : notebookTable(notebook);
  // The table's parts, not the object: a new object each render would refetch.
  const tableSource = table?.source ?? null;
  const tableId = table?.id ?? null;
  const [columns, setColumns] = useState(null);
  const [failed, setFailed] = useState(false);
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation("datasets");

  useEffect(() => {
    if (tableSource === null || tableId === null) return undefined;
    let cancelled = false;
    setColumns(null);
    setFailed(false);
    getTableTypes({ source: tableSource, id: tableId })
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
  }, [tableSource, tableId, enqueueSnackbar, t]);

  if (!enabled) return { columns: null, loading: false };
  if (isDocument) return { columns: NO_COLUMNS, loading: false };
  if (tableId === null || failed) return { columns: null, loading: false };
  return { columns, loading: columns === null };
}
