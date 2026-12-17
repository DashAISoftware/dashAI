import React, { createContext, useContext, useMemo } from "react";
import PropTypes from "prop-types";

/**
 * The dataset columns a schema form may name.
 *
 * A column field (`x-dashai-column` in the schema) is drawn as a selector
 * over these columns. The schema cannot carry them, so the screen that knows
 * the dataset provides them around its form. Without a provider the field
 * falls back to a text box.
 */
const SchemaColumnsContext = createContext(null);

export const useSchemaColumns = () => useContext(SchemaColumnsContext);

/**
 * @param {Array.<{columnName: string, valueType: string, dataType: string}>} columns
 *   the dataset's columns, in order, with their DashAI type
 * @param {Array.<string>} scopeColumnNames the columns selected in the scope
 */
export function SchemaColumnsProvider({
  columns,
  scopeColumnNames = [],
  children,
}) {
  const value = useMemo(
    () => ({ columns, scopeColumnNames }),
    [columns, scopeColumnNames],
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
  ).isRequired,
  scopeColumnNames: PropTypes.arrayOf(PropTypes.string),
  children: PropTypes.node,
};
