import React, { useEffect, useRef, useState } from "react";
import PropTypes from "prop-types";
import { FormControlLabel, Switch, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import FormSchemaField from "./FormSchemaField";
import FormSchemaFieldCard from "./FormSchemaFieldCard";
import {
  noneLabel,
  startingValue,
  valueBranches,
} from "../../utils/unionSchema";

/**
 * A field that holds a value of one type, or nothing (`none_type` in the
 * backend).
 *
 * A switch in the card header says whether there is a value. On, the body is
 * the input of the inner type. Off, the value is null and the body says what
 * that means for this field, as the backend declares it in `x-none-label`
 * ("No limit", "All the components"), or a generic "None" when it does not.
 *
 * Turning the switch on brings back what the user had typed, or the field's
 * default when it has one. A cleared input with the switch on submits null,
 * which the field admits, so it is not reported as a missing value.
 *
 * @param {object} schema the field's schema, with its `anyOf`
 * @param {string} objName the field's path in the form
 * @param {object} field value, error and onChange of the field
 * @param {string} description shown under the input
 * @param {boolean} disabled renders the control inert
 * @param {boolean} card false to draw only the body, for a nested sub-field
 *   whose header is drawn by its parent
 */
function OptionalField({
  schema,
  objName,
  field,
  description = undefined,
  disabled = false,
  card = true,
}) {
  const { t } = useTranslation(["configurableObject", "common"]);
  const [branch] = valueBranches(schema);
  const hasValue = field.value !== null && field.value !== undefined;

  // On while there is a value, and also while the user has turned it on and
  // not typed anything yet: deriving it from the value alone would switch it
  // straight back off.
  const [turnedOn, setTurnedOn] = useState(hasValue);
  const remembered = useRef(hasValue ? field.value : null);
  useEffect(() => {
    if (hasValue) {
      remembered.current = field.value;
      setTurnedOn(true);
    }
  }, [field.value, hasValue]);
  const isOn = hasValue || turnedOn;

  const handleToggle = (event) => {
    const on = event.target.checked;
    setTurnedOn(on);
    field.onChange(
      on ? startingValue(branch, remembered.current, schema.placeholder) : null,
    );
  };

  const toggle = (
    <FormControlLabel
      label={
        <Typography variant="caption" color="text.secondary">
          {t("configurableObject:setValue")}
        </Typography>
      }
      labelPlacement="start"
      control={
        <Switch
          size="small"
          checked={isOn}
          onChange={handleToggle}
          disabled={disabled}
          inputProps={{ "aria-label": t("configurableObject:setValue") }}
        />
      }
      sx={{ mr: 0, gap: 1 }}
    />
  );

  const body = isOn ? (
    <FormSchemaField
      objName={objName}
      paramJsonSchema={{
        title: schema.title,
        description: schema.description,
        placeholder: schema.placeholder,
        step: schema.step,
        ...branch,
      }}
      field={field}
      disabled={disabled}
    />
  ) : (
    <Typography
      variant="body2"
      color="text.secondary"
      sx={{ minHeight: 36, display: "flex", alignItems: "center" }}
    >
      {noneLabel(schema, t)}
    </Typography>
  );

  if (!card) {
    return (
      <>
        {toggle}
        {body}
      </>
    );
  }

  return (
    <FormSchemaFieldCard
      label={schema.title}
      paramKey={objName}
      description={description}
      // With the input hidden nothing else would show the error.
      errorMessage={!isOn && field.error ? field.error : undefined}
      headerRight={toggle}
    >
      {body}
    </FormSchemaFieldCard>
  );
}

OptionalField.propTypes = {
  schema: PropTypes.object.isRequired,
  objName: PropTypes.string.isRequired,
  field: PropTypes.shape({
    value: PropTypes.any,
    error: PropTypes.any,
    onChange: PropTypes.func.isRequired,
  }).isRequired,
  description: PropTypes.string,
  disabled: PropTypes.bool,
  card: PropTypes.bool,
};

export default OptionalField;
