import React, { useMemo } from "react";
import PropTypes from "prop-types";
import { ListItemText, MenuItem } from "@mui/material";
import { useTranslation } from "react-i18next";
import FormInputWrapper from "./FormInputWrapper";
import { Input } from "./InputStyles";
import TextInput from "./TextInput";
import { useSchemaColumns } from "../../shared/SchemaColumnsContext";

/**
 * A parameter whose value is a column of the dataset, declared in the schema
 * with `x-dashai-column`. Offers the columns of the dataset that the field
 * accepts: of an allowed type, and outside the scope unless the field lets the
 * column also be one of the selected ones. An optional column may be cleared,
 * which submits null.
 *
 * Without a `SchemaColumnsProvider` around the form, or when the provider does
 * not know the columns, there are no columns to offer, and the field is a text
 * box for the column's name. While the
 * provider is loading the columns the selector waits, disabled.
 *
 * @param {object} column the field's declaration: `allowed_types`,
 *   `required` and `may_be_in_scope`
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
}) {
  const { t } = useTranslation("configurableObject");
  const context = useSchemaColumns();
  const required = column?.required !== false;

  const options = useMemo(() => {
    if (context?.columns == null) return [];
    const allowed = column?.allowed_types ?? [];
    const scope = new Set(context.scopeColumnNames);
    return context.columns.filter(
      (candidate) =>
        (allowed.length === 0 || allowed.includes(candidate.valueType)) &&
        (column?.may_be_in_scope || !scope.has(candidate.columnName)),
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
  const shownError = loading
    ? undefined
    : (error ??
      (isEmpty && required && !disabled
        ? t("error.requiredField", { field: label || name })
        : undefined));
  let helperText = shownError;
  if (loading) {
    helperText = t("loadingColumns");
  } else if (shownError === undefined && options.length === 0) {
    helperText = t("noColumnAvailable");
  }
  // A value the options leave out, such as a column that is now in the scope,
  // is still shown, so the user sees what is set and the error that follows.
  const kept =
    !isEmpty && !options.some((option) => option.columnName === value)
      ? [{ columnName: value }]
      : [];

  return (
    <FormInputWrapper name={name} description={description}>
      <Input
        select
        size="small"
        disabled={disabled || loading}
        name={name}
        label={label}
        value={isEmpty ? "" : value}
        onChange={(event) =>
          onChange(event.target.value === "" ? null : event.target.value)
        }
        error={shownError !== undefined}
        helperText={helperText}
      >
        {!required && (
          <MenuItem value="">
            <ListItemText primary={t("noColumn")} />
          </MenuItem>
        )}
        {[...options, ...kept].map((option) => (
          <MenuItem key={option.columnName} value={option.columnName}>
            <ListItemText
              primary={option.columnName}
              secondary={option.valueType}
            />
          </MenuItem>
        ))}
      </Input>
    </FormInputWrapper>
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
    required: PropTypes.bool,
    may_be_in_scope: PropTypes.bool,
  }).isRequired,
  disabled: PropTypes.bool,
};

export default ColumnInput;
