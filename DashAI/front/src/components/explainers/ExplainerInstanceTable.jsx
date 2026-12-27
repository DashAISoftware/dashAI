import React from "react";
import PropTypes from "prop-types";

import { getTableRows } from "../../api/datasets";
import { tableSourcePropType } from "../../utils/tableSource";
import ArtifactGroupSelector from "../shared/ArtifactGroupSelector";
import LeanDatasetTable from "../shared/leanDatasetTable/LeanDatasetTable";

/**
 * Instance picker for a local explainer's explained rows. When the explainer
 * stored its input rows as a dataset (tableSource), it renders the shared
 * dataset table (feature values, image thumbnails, pagination). Otherwise, for
 * explainers computed before input rows were persisted, it falls back to the
 * shared title list. Selecting a row calls onSelect with the instance index.
 */
export default function ExplainerInstanceTable({
  tableSource = null,
  titles,
  selectedIndex,
  onSelect,
}) {
  if (!tableSource) {
    return (
      <ArtifactGroupSelector
        titles={titles}
        selectedIndex={selectedIndex}
        onSelect={onSelect}
      />
    );
  }

  return (
    <LeanDatasetTable
      fetchPage={(fetchPageIndex, pageSize) =>
        getTableRows(tableSource, fetchPageIndex, pageSize)
      }
      tableSource={tableSource}
      initialPageSize={10}
      enableFilters={false}
      enableSearch={false}
      enableColumnVisibility={false}
      enableRowsPerPage={false}
      showExportButton={false}
      selectedRowIndex={selectedIndex}
      onRowClick={(row, globalIndex) => onSelect(globalIndex)}
    />
  );
}

ExplainerInstanceTable.propTypes = {
  tableSource: tableSourcePropType,
  titles: PropTypes.arrayOf(PropTypes.string).isRequired,
  selectedIndex: PropTypes.number,
  onSelect: PropTypes.func.isRequired,
};
