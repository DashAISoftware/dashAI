import React, { useEffect, useState, useMemo } from "react";
import FormSchemaField from "./FormSchemaField";
import SingleSelectChipGroup from "./SingleSelectChipGroup";
import { getValidator } from "../../utils/schema";
import PropTypes from "prop-types";
import FormSchemaFieldCard from "./FormSchemaFieldCard";
import { useTranslation } from "react-i18next";

/**
 * Renders an anyOf field as a card.
 * The type-selector chip group (String / Int / Float / Null) lives in the card header.
 * The body renders the appropriate input for the selected type.
 */
const getType = (value, options) => {
  if (value === null || value === undefined) {
    return "null";
  }
  // A list is its own option; read as "string" it matched no option and the
  // card drew no input for a list that was already set.
  if (Array.isArray(value)) {
    return "array";
  }
  if (typeof value === "number") {
    if (
      Number.isInteger(value) &&
      options.some((opt) => opt.type === "integer")
    ) {
      return "integer";
    }
    return "number";
  }
  return "string";
};

function FormSchemaFieldWithOptions({
  title,
  description,
  required,
  options,
  field,
  objName,
  placeholder,
  step = undefined,
  setError,
  disabled = false,
  ...rest
}) {
  const { t } = useTranslation(["common"]);
  const [selectedType, setSelectedType] = useState(null);
  const [errorField, setErrorField] = useState(null);

  const paramJsonSchema = useMemo(
    () => ({
      title,
      description,
      required,
      placeholder,
      step,
      ...options.find((option) => option.type === selectedType),
    }),
    [title, description, required, placeholder, step, options, selectedType],
  );

  const fieldProps = { paramJsonSchema, field, objName, disabled, ...rest };

  const handleSetError = (error) => {
    setErrorField(error);
    setError && setError(Boolean(error));
  };

  const typesLabels = {
    string: t("common:fieldType.string"),
    integer: t("common:fieldType.integer"),
    number: t("common:fieldType.number"),
    array: t("common:fieldType.array"),
    null: t("common:null"),
  };

  const handleTypeChange = (type) => {
    if (type === "null") {
      handleSetError(null);
    }
    if (type === "null") {
      field.onChange(null);
    } else if (type === "array") {
      // A list starts from its default when that is a list, else empty.
      field.onChange(Array.isArray(placeholder) ? placeholder : []);
    } else {
      field.onChange(placeholder);
    }
    setSelectedType(type);
  };

  useEffect(() => {
    if (field.value !== undefined && selectedType === null) {
      setSelectedType(getType(field.value, options));
    }

    if (selectedType && selectedType !== "null" && fieldProps.paramJsonSchema) {
      const validator = getValidator(fieldProps.paramJsonSchema);
      validator
        .strict()
        .validate(field.value)
        .then(() => handleSetError(null))
        .catch((err) => handleSetError(err.message));
    }
  }, [selectedType, field.value, fieldProps.paramJsonSchema]);

  const chipGroup = selectedType ? (
    <SingleSelectChipGroup
      options={options.map(({ type }) => ({
        key: type,
        label: typesLabels[type],
      }))}
      onChange={handleTypeChange}
      selected={selectedType}
      disabled={disabled}
    />
  ) : null;

  return (
    <FormSchemaFieldCard
      label={title}
      paramKey={objName}
      description={description}
      headerRight={chipGroup}
    >
      <FormSchemaField {...fieldProps} error={errorField} />
    </FormSchemaFieldCard>
  );
}

FormSchemaFieldWithOptions.propTypes = {
  title: PropTypes.string.isRequired,
  description: PropTypes.string,
  required: PropTypes.bool,
  options: PropTypes.array.isRequired,
  field: PropTypes.object.isRequired,
  objName: PropTypes.string,
  placeholder: PropTypes.any,
  step: PropTypes.number,
  setError: PropTypes.func,
  disabled: PropTypes.bool,
};

export default FormSchemaFieldWithOptions;
