import PropTypes from "prop-types";

/**
 * A stored table (a dataset, a notebook's working copy, a prediction's
 * results or a local explainer's input rows), named by the row it belongs
 * to. The backend looks its folder up in the database, so the app never
 * sends a path of the disk.
 *
 * @param {"dataset"|"notebook"|"prediction"|"explainer"} source - What the
 *   table belongs to.
 * @param {number|null|undefined} id - That row's id.
 * @returns {{source: string, id: number}|null} The table, or null when there
 *   is no id yet.
 */
export const tableOf = (source, id) =>
  id === null || id === undefined ? null : { source, id };

export const tableSourcePropType = PropTypes.shape({
  source: PropTypes.oneOf(["dataset", "notebook", "prediction", "explainer"])
    .isRequired,
  id: PropTypes.number.isRequired,
});

/**
 * The table a notebook works on. Model sessions reuse the notebook tool
 * screens on their dataset; they pass ``{ tableSource }`` in place of a
 * notebook so those screens read the dataset's table instead.
 *
 * @param {object|null|undefined} notebook - A notebook, or a session's
 *   ``{ tableSource }`` stand-in.
 * @returns {{source: string, id: number}|null} The table to read.
 */
export const notebookTable = (notebook) =>
  notebook?.tableSource ?? tableOf("notebook", notebook?.id);
