import React, { useState, useEffect } from "react";
import PropTypes from "prop-types";
import InputWithDebounce from "../../shared/InputWithDebounce";
import { FormControl } from "@mui/material";
import FormInputWrapper from "./FormInputWrapper";

const parseItems = (text, itemType) => {
  const isNumeric = itemType === "integer" || itemType === "number";
  return text
    .split(",")
    .filter((item) => (isNumeric ? item.trim() !== "" : item !== ""))
    .map((item) => (isNumeric ? Number(item) : item));
};

const sameItems = (left, right) =>
  left.length === right.length &&
  left.every((item, index) => Object.is(item, right[index]));

function ArrayInput({
  name,
  label,
  value = [],
  onChange,
  error = undefined,
  description,
  itemType,
  ...props
}) {
  const safeValue = Array.isArray(value) ? value : [];
  const [inputValue, setInputValue] = useState(safeValue.join(","));

  useEffect(() => {
    const newSafeValue = Array.isArray(value) ? value : [];
    setInputValue((text) =>
      sameItems(parseItems(text, itemType), newSafeValue)
        ? text
        : newSafeValue.join(","),
    );
  }, [value, itemType]);

  const handleChange = (newValue) => {
    setInputValue(newValue);
    onChange(parseItems(newValue, itemType));
  };

  return (
    <FormInputWrapper name={name} description={description}>
      <FormControl error={!!error}>
        <InputWithDebounce
          {...props}
          name={name}
          label={label}
          value={inputValue}
          onChange={handleChange}
          autoComplete="off"
          error={!!error}
          helperText={error}
        />
      </FormControl>
    </FormInputWrapper>
  );
}

ArrayInput.propTypes = {
  name: PropTypes.string.isRequired,
  value: PropTypes.arrayOf(PropTypes.any),
  label: PropTypes.string.isRequired,
  onChange: PropTypes.func.isRequired,
  description: PropTypes.string.isRequired,
  error: PropTypes.string,
  itemType: PropTypes.string,
};

export default ArrayInput;
