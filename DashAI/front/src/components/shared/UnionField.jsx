import React, { useMemo, useRef, useState } from "react";
import PropTypes from "prop-types";
import { Box, FormControlLabel, Radio, RadioGroup } from "@mui/material";
import { useTranslation } from "react-i18next";
import FormSchemaField from "./FormSchemaField";
import FormSchemaFieldCard from "./FormSchemaFieldCard";
import {
  choiceForValue,
  startingValue,
  unionChoices,
} from "../../utils/unionSchema";

/**
 * A field whose value can take more than one shape (`union_type` in the
 * backend), such as PCA's number of components: a count, a fraction of the
 * variance, "guessed from the data", or all of them.
 *
 * Every choice is one radio, named as the backend declares it: a typed branch
 * by its `title`, each option of an enum branch by its `enumNames`, and null by
 * `x-none-label`. Picking a typed branch shows that branch's input under the
 * radios; picking an option or "none" sets the value directly.
 *
 * @param {object} schema the field's schema, with its `anyOf`
 * @param {string} objName the field's path in the form
 * @param {object} field value, error and onChange of the field
 * @param {string} description shown under the input
 * @param {boolean} disabled renders the control inert
 * @param {boolean} card false to draw only the body, for a nested sub-field
 *   whose header is drawn by its parent
 */
function UnionField({
  schema,
  objName,
  field,
  description = undefined,
  disabled = false,
  card = true,
}) {
  const { t } = useTranslation(["configurableObject", "common"]);
  const choices = useMemo(() => unionChoices(schema, t), [schema, t]);

  // The branch the user picked last. A value of 1 fits both "a count" and "a
  // fraction", and a cleared input fits none, so the value alone cannot say
  // which input to keep showing.
  const [picked, setPicked] = useState(null);
  // What was typed in each branch, so switching away and back restores it.
  const typed = useRef({});

  const selectedKey = choiceForValue(choices, field.value, picked);
  const selected = choices.find((choice) => choice.key === selectedKey);
  if (selected?.kind === "branch" && field.value !== null) {
    typed.current[selected.key] = field.value;
  }

  const handlePick = (event) => {
    const choice = choices.find((c) => c.key === event.target.value);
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
      <RadioGroup
        name={objName}
        value={selectedKey ?? ""}
        onChange={handlePick}
        aria-label={schema.title}
      >
        {choices.map((choice) => (
          <FormControlLabel
            key={choice.key}
            value={choice.key}
            disabled={disabled}
            control={<Radio size="small" sx={{ py: 0.5 }} />}
            label={choice.label}
            slotProps={{ typography: { variant: "body2" } }}
          />
        ))}
      </RadioGroup>
      {showsInput && (
        <Box sx={{ mt: 1 }}>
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
      // With no input on screen nothing else would show the error.
      errorMessage={!showsInput && field.error ? field.error : undefined}
    >
      {body}
    </FormSchemaFieldCard>
  );
}

UnionField.propTypes = {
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

export default UnionField;
