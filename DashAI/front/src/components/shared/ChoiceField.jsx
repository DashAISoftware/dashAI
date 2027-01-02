import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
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
import { getChoiceError } from "../../utils/schema";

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
 * under the dropdown, and the value is held to that option: the field registers
 * its own validator with the form, because only it knows what was picked.
 *
 * What was picked and typed belongs to one component's field. Another
 * component may have a field with the same name, so the caller gives this one a
 * `key` that names the component.
 *
 * @param {object} schema the field's schema, with its `anyOf`
 * @param {string} objName the field's path in the form
 * @param {object} field value, error and onChange of the field
 * @param {object} formik the form, which takes the field's validator
 * @param {string} description shown under the input
 * @param {boolean} disabled renders the control inert
 * @param {boolean} card false to draw only the body, for a nested sub-field
 *   whose header is drawn by its parent
 */
function ChoiceField({
  schema,
  objName,
  field,
  formik,
  description = undefined,
  disabled = false,
  card = true,
}) {
  const { t } = useTranslation(["configurableObject", "common"]);
  const choices = useMemo(() => unionChoices(schema, t), [schema, t]);

  // The choice the user is on: the one they picked, or the one the value came
  // with once they type under it. A value of 1 fits both "a count" and "a
  // fraction", and a cleared input fits none, so the value alone cannot say
  // which input to keep showing, nor which option it has to satisfy.
  const [picked, setPicked] = useState(null);
  // The same, for the validator: it runs on the change that picking causes,
  // before the state above is updated.
  const pickedRef = useRef(null);
  // What was typed under each choice, so switching away and back restores it.
  const typed = useRef({});

  const selectedKey = choiceForValue(choices, field.value, picked);
  const selected = choices.find((choice) => choice.key === selectedKey);
  if (selected?.kind === "branch" && field.value !== null) {
    typed.current[selected.key] = field.value;
  }

  const { registerField, unregisterField } = formik;
  const validate = useCallback(
    (value) =>
      disabled ? undefined : getChoiceError(schema, value, pickedRef.current),
    [schema, disabled],
  );
  useEffect(() => {
    registerField(objName, { validate });
    return () => unregisterField(objName);
  }, [registerField, unregisterField, objName, validate]);

  // The form also checks the value against every option, and shows that message
  // first; the one for the option picked says more.
  const error = field.error
    ? (getChoiceError(schema, field.value, picked) ?? field.error)
    : undefined;

  const keepOn = (key) => {
    pickedRef.current = key;
    setPicked(key);
  };

  const handleInput = (value) => {
    keepOn(selectedKey);
    field.onChange(value);
  };

  const handlePick = (key) => {
    const choice = choices.find((c) => c.key === key);
    if (!choice) return;
    keepOn(choice.key);
    field.onChange(
      choice.kind === "branch"
        ? startingValue(
            choices,
            choice,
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
        error={showsInput ? undefined : error}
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
            field={{ ...field, error, onChange: handleInput }}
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
  formik: PropTypes.shape({
    registerField: PropTypes.func.isRequired,
    unregisterField: PropTypes.func.isRequired,
  }).isRequired,
  description: PropTypes.string,
  disabled: PropTypes.bool,
  card: PropTypes.bool,
};

export default ChoiceField;
