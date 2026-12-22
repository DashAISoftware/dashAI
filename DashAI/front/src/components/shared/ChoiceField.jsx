import React, { useMemo, useRef, useState } from "react";
import PropTypes from "prop-types";
import { Box } from "@mui/material";
import { useTranslation } from "react-i18next";
import FormSchemaField from "./FormSchemaField";
import FormSchemaFieldCard from "./FormSchemaFieldCard";
import SelectInput from "../configurableObject/Inputs/SelectInput";
import {
  choiceForValue,
  startingValue,
  unionChoices,
} from "../../utils/unionSchema";

/**
 * A field whose schema is an `anyOf`: a value or nothing (`none_type` in the
 * backend), or a value of one of several shapes (`union_type`), such as PCA's
 * number of components: a count, a fraction of the variance, "guessed from the
 * data", or all of them.
 *
 * Every choice is one option of a dropdown, like any other choice in the
 * forms, named as the backend declares it: a typed branch by its `title` ("Set
 * a value" when the field is a value or nothing), each option of an enum
 * branch by its `enumNames`, and nothing by `x-none-label`, or a generic
 * "Don't specify". When the chosen option needs a value, its input appears
 * under the dropdown.
 *
 * @param {object} schema the field's schema, with its `anyOf`
 * @param {string} objName the field's path in the form
 * @param {object} field value, error and onChange of the field
 * @param {string} description shown under the input
 * @param {boolean} disabled renders the control inert
 * @param {boolean} card false to draw only the body, for a nested sub-field
 *   whose header is drawn by its parent
 */
function ChoiceField({
  schema,
  objName,
  field,
  description = undefined,
  disabled = false,
  card = true,
}) {
  const { t } = useTranslation(["configurableObject", "common"]);
  const choices = useMemo(() => unionChoices(schema, t), [schema, t]);

  // The choice the user picked last. A value of 1 fits both "a count" and "a
  // fraction", and a cleared input fits none, so the value alone cannot say
  // which input to keep showing.
  const [picked, setPicked] = useState(null);
  // What was typed under each choice, so switching away and back restores it.
  const typed = useRef({});

  const selectedKey = choiceForValue(choices, field.value, picked);
  const selected = choices.find((choice) => choice.key === selectedKey);
  if (selected?.kind === "branch" && field.value !== null) {
    typed.current[selected.key] = field.value;
  }

  const handlePick = (key) => {
    const choice = choices.find((c) => c.key === key);
    if (!choice) return;
    setPicked(choice.key);
    field.onChange(
      choice.kind === "branch"
        ? startingValue(
            choice.branch,
            typed.current[choice.key],
            schema.placeholder,
          )
        : choice.value,
    );
  };

  const showsInput = selected?.kind === "branch";

  const body = (
    <>
      <SelectInput
        name={`${objName}.choice`}
        label={schema.title ?? objName}
        description=""
        value={selectedKey}
        onChange={handlePick}
        options={choices.map((choice) => choice.key)}
        optionNames={choices.map((choice) => choice.label)}
        disabled={disabled}
        // With no input under it, the dropdown is where the error shows.
        error={!showsInput && field.error ? field.error : undefined}
      />
      {showsInput && (
        <Box sx={{ mt: 2 }}>
          <FormSchemaField
            objName={objName}
            paramJsonSchema={{
              description: schema.description,
              placeholder: schema.placeholder,
              step: schema.step,
              ...selected.branch,
              title: selected.branch.title ?? schema.title,
            }}
            field={field}
            disabled={disabled}
          />
        </Box>
      )}
    </>
  );

  if (!card) return body;

  return (
    <FormSchemaFieldCard
      label={schema.title}
      paramKey={objName}
      description={description}
    >
      {body}
    </FormSchemaFieldCard>
  );
}

ChoiceField.propTypes = {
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

export default ChoiceField;
