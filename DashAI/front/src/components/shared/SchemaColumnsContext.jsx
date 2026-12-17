import React, { createContext, useContext, useMemo } from "react";
import PropTypes from "prop-types";

/**
 * The dataset columns a schema form may name.
 *
 * A column field (`x-dashai-column` in the schema) is drawn as a selector
 * over these columns. The schema cannot carry them, so the screen that knows
 * the dataset provides them around its form. Without a provider, or with null
 * columns because the screen could not get them, the field falls back to a
 * text box. While they arrive the provider says it is loading, so the field
 * does not report that no column fits.
 */
const SchemaColumnsContext = createContext(null);

export const useSchemaColumns = () => useContext(SchemaColumnsContext);

/**
 * @param {?Array.<{columnName: string, valueType: string, dataType: string}>} columns
 *   the dataset's columns, in order, with their DashAI type, or null when
 *   they are not known
 * @param {Array.<string>} scopeColumnNames the columns selected in the scope
 * @param {boolean} loading whether the columns are still on their way
 */
export function SchemaColumnsProvider({
  columns,
  scopeColumnNames = [],
  loading = false,
  children,
}) {
  const value = useMemo(
    () => ({ columns, scopeColumnNames, loading }),
    [columns, scopeColumnNames, loading],
  );
  return (
    <SchemaColumnsContext.Provider value={value}>
      {children}
    </SchemaColumnsContext.Provider>
  );
}

SchemaColumnsProvider.propTypes = {
  columns: PropTypes.arrayOf(
    PropTypes.shape({
      columnName: PropTypes.string.isRequired,
      valueType: PropTypes.string,
      dataType: PropTypes.string,
    }),
  ),
  scopeColumnNames: PropTypes.arrayOf(PropTypes.string),
  loading: PropTypes.bool,
  children: PropTypes.node,
};
