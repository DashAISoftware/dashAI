import React from "react";
import PropTypes from "prop-types";
import FormInputWrapper from "./FormInputWrapper";
import InputWithDebounce from "../../shared/InputWithDebounce";
/**
 * renders a form field that accepts input for integer numbers.
 * @param {string} name name of the input to use as an identifier
 * @param {number} value the value of the input
 * @param {function} onChange function to manage changes in the input
 * @param {string} error text to indicate the reason the validation failed, undefined if there are no errors in validation
 * @param {string} description text to put in a tooltip that helps the user to understand the parameter
 *
 */
function IntegerInput({
  name,
  label,
  value = null,
  onChange,
  description,
  error = undefined,
  disabled = false,
}) {
  // Number, not parseInt: parseInt("1.5") is 1, so a fractional entry was
  // silently stored as a different number. Kept as typed, the form's integer
  // check reports it instead.
  const handleChange = (inputValue) => {
    const newValue = inputValue === "" ? null : Number(inputValue);
    onChange(newValue);
  };

  return (
    <FormInputWrapper name={name} description={description}>
      <InputWithDebounce
        variant="outlined"
        size="small"
        label={label}
        name={name}
        value={value !== null ? value : ""}
        onChange={handleChange}
        error={error !== undefined}
        helperText={error}
        disabled={disabled}
        type="number"
      />
    </FormInputWrapper>
  );
}
IntegerInput.propTypes = {
  name: PropTypes.string.isRequired,
  value: PropTypes.PropTypes.number,
  label: PropTypes.string.isRequired,
  onChange: PropTypes.func.isRequired,
  description: PropTypes.string.isRequired,
  error: PropTypes.string,
  disabled: PropTypes.bool,
};

export default IntegerInput;
