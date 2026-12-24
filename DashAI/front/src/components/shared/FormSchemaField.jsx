import React from "react";
import BooleanInput from "../configurableObject/Inputs/BooleanInput";
import IntegerInput from "../configurableObject/Inputs/IntegerInput";
import NumberInput from "../configurableObject/Inputs/NumberInput";
import SelectInput from "../configurableObject/Inputs/SelectInput";
import TextInput from "../configurableObject/Inputs/TextInput";
import ArrayInput from "../configurableObject/Inputs/ArrayInput";
import ColumnInput from "../configurableObject/Inputs/ColumnInput";
import PropTypes from "prop-types";
import { numberInputAttributes } from "../../utils/numberStep";

/**
 * This function takes JSON object that describes a configurable object
 * and dynamically generates a form by mapping the type of each parameter
 * to the corresponding Input component defined in the Inputs folder.
 * @param {string} objName name of the configurable object
 * @param {object} paramJsonSchema the json object to map into an input
 * @param {object} field object that contains the value of the parameter and a function to set the value
 * @param {string|Array} error error message to display; a list field gets one per item
 * @param {boolean} disabled renders the control inert, which is what a
 *   Relevance rule asks for when a field stops being meaningful (a random seed
 *   with shuffling turned off, say). The value is left untouched, so turning
 *   the condition back on restores what the user had typed.
 *
 */
function FormSchemaField({
  objName,
  paramJsonSchema,
  field,
  error,
  disabled = false,
}) {
  const { type } = paramJsonSchema;

  // Props that are common to almost all form inputs

  const commonProps = {
    name: objName,
    value: field?.value,
    label: paramJsonSchema.title,
    onChange: field?.onChange,
    error: field?.error || error || undefined,
    description: paramJsonSchema?.description,
    disabled,
  };

  if (!objName) {
    return null;
  }

  // A column of the dataset. Checked before the type: the field admits null,
  // so its schema has no single `type` to switch on.
  if (paramJsonSchema["x-dashai-column"] !== undefined) {
    return (
      <ColumnInput
        {...commonProps}
        column={paramJsonSchema["x-dashai-column"]}
        noneLabel={paramJsonSchema["x-none-label"]}
      />
    );
  }

  switch (type) {
    case "integer":
      return <IntegerInput {...commonProps} />;
    case "number":
      return (
        <NumberInput
          {...commonProps}
          inputAttributes={numberInputAttributes(paramJsonSchema)}
        />
      );
    case "string":
      if (paramJsonSchema.enum) {
        return (
          <SelectInput
            {...commonProps}
            options={paramJsonSchema.enum}
            optionNames={paramJsonSchema.enumNames}
            optionDescriptions={paramJsonSchema.optionDescriptions}
          />
        );
      } else {
        return (
          <TextInput
            {...commonProps}
            nullable={paramJsonSchema.nullable === true}
          />
        );
      }
    case "text":
      return (
        <TextInput
          {...commonProps}
          nullable={paramJsonSchema.nullable === true}
        />
      );
    case "boolean":
      return <BooleanInput {...commonProps} />;
    case "array":
      return (
        <ArrayInput
          {...commonProps}
          itemSchema={paramJsonSchema.items ?? { type: "string" }}
          minItems={paramJsonSchema.minItems}
          maxItems={paramJsonSchema.maxItems}
        />
      );
    case "null" || "undefined":
      return <TextInput {...commonProps} disabled />;

    default:
      return null;
  }
}

FormSchemaField.propTypes = {
  objName: PropTypes.string,
  paramJsonSchema: PropTypes.object,
  field: PropTypes.object,
  error: PropTypes.oneOfType([PropTypes.string, PropTypes.array]),
  disabled: PropTypes.bool,
};

export default FormSchemaField;
