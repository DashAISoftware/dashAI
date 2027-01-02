import React, { useMemo } from "react";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import SelectInput from "./SelectInput";
import TextInput from "./TextInput";
import { useSchemaColumns } from "../../../contexts/SchemaColumnsContext";
import { getColumnTypeLabel } from "../../../utils/typesLists";
import { columnFitsField } from "../../../utils/columnEligibility";

/**
 * A parameter whose value is a column of the dataset, declared in the schema
 * with `x-dashai-column`. A select over the columns of the dataset that the
 * field accepts: of an allowed type, not of a refused dtype, and outside the
 * scope unless the field's scope is `any`. An optional column may be cleared, which submits null.
 *
 * Without a `SchemaColumnsProvider` around the form, or when the provider does
 * not know the columns, there are no columns to offer, and the field is a text
 * box for the column's name. While the provider is loading the columns the
 * select waits, disabled.
 *
 * @param {object} column the field's declaration: `allowed_types`,
 *   `non_allowed_dtypes`, `required` and `scope`
 */
function ColumnInput({
  name,
  value = null,
  label,
  onChange,
  error = undefined,
  description,
  column,
  disabled = false,
  noneLabel = undefined,
}) {
  const { t } = useTranslation(["configurableObject", "datasets"]);
  const context = useSchemaColumns();
  const required = column.required !== false;

  const options = useMemo(() => {
    if (context?.columns == null) return [];
    const scope = new Set(context.scopeColumnNames);
    return context.columns.filter(
      (candidate) =>
        columnFitsField(candidate, column) &&
        (column.scope === "any" || !scope.has(candidate.columnName)),
    );
  }, [context, column]);

  if (context?.columns == null && !context?.loading) {
    return (
      <TextInput
        name={name}
        label={label}
        value={value ?? ""}
        onChange={onChange}
        error={error}
        description={description}
        disabled={disabled}
        nullable={!required}
      />
    );
  }

  const loading = context.loading === true;
  const isEmpty = value === null || value === undefined || value === "";
  const noneFits = !loading && options.length === 0;
  // A required field that no column fits can't be filled: the error says why,
  // not that a value is missing.
  const unfillable = noneFits && isEmpty && required && !disabled;
  let shownError;
  if (unfillable) shownError = t("configurableObject:noColumnAvailable");
  else if (!loading) {
    shownError =
      error ??
      (isEmpty && required && !disabled
        ? t("configurableObject:error.requiredField", { field: label || name })
        : undefined);
  }
  let helperText;
  if (loading) helperText = t("configurableObject:loadingColumns");
  else if (noneFits && !unfillable) {
    helperText = t("configurableObject:noColumnAvailable");
  }

  const names = options.map((option) => option.columnName);
  const types = options.map((option) =>
    getColumnTypeLabel(option.valueType, t),
  );
  // An optional column is cleared through an option of its own, "" for the
  // select, which this field submits as null.
  const clearable = !required;

  return (
    <SelectInput
      name={name}
      label={label}
      description={description}
      value={isEmpty ? null : value}
      onChange={(selected) => onChange(selected === "" ? null : selected)}
      error={shownError}
      helperText={helperText}
      disabled={disabled || loading}
      options={clearable ? ["", ...names] : names}
      optionNames={
        clearable
          ? [noneLabel ?? t("configurableObject:noValue"), ...names]
          : names
      }
      optionDescriptions={clearable ? [undefined, ...types] : types}
    />
  );
}

ColumnInput.propTypes = {
  name: PropTypes.string.isRequired,
  value: PropTypes.string,
  label: PropTypes.string.isRequired,
  onChange: PropTypes.func.isRequired,
  error: PropTypes.string,
  description: PropTypes.string,
  column: PropTypes.shape({
    allowed_types: PropTypes.arrayOf(PropTypes.string),
    non_allowed_dtypes: PropTypes.arrayOf(PropTypes.string),
    required: PropTypes.bool,
    scope: PropTypes.oneOf(["outside", "any"]),
  }).isRequired,
  disabled: PropTypes.bool,
  // What "no column" means for this field, when the backend declares it.
  noneLabel: PropTypes.string,
};

export default ColumnInput;
