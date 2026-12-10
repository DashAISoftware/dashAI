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
