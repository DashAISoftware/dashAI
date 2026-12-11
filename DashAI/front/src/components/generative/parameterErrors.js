const optionLabels = (property, options) => {
  const labels = property?.enumNames;
  return options
    .filter((option) => option !== null && option !== undefined)
    .map((option) => {
      const index = property?.enum?.indexOf(option) ?? -1;
      return Array.isArray(labels) && index >= 0 && labels[index] != null
        ? labels[index]
        : option;
    })
    .join(", ");
};

const parameterErrorMessage = (t, error, properties) => {
  if (error.reason === "rule" && error.rule?.message) return error.rule.message;
  const property = properties?.[error.field];
  const field = property?.title || error.field;
  if (!field) return null;
  const limit = error.limit;
  switch (error.reason) {
    case "required":
      return t("generative:parameterError.requiredField", { field });
    case "type":
      if (limit === "integer") {
        return t("generative:parameterError.mustBeInteger", { field });
      }
      if (limit === "number") {
        return t("generative:parameterError.mustBeNumber", { field });
      }
      return t("generative:parameterError.invalidValue", { field });
    case "multiple_of":
      return t("generative:parameterError.multipleOf", {
        field,
        factor: limit,
      });
    case "ge":
      return t("generative:parameterError.minValue", { field, limit });
    case "le":
      return t("generative:parameterError.maxValue", { field, limit });
    case "gt":
      return t("generative:parameterError.mustBeGreaterThan", { field, limit });
    case "lt":
      return t("generative:parameterError.mustBeLessThan", { field, limit });
    case "min_length":
      return t("generative:parameterError.minLength", { field, limit });
    case "max_length":
      return t("generative:parameterError.maxLength", { field, limit });
    case "min_items":
      return t("generative:parameterError.tooFewValues", { field, limit });
    case "max_items":
      return t("generative:parameterError.tooManyValues", { field, limit });
    case "enum":
      return t("generative:parameterError.oneOf", {
        field,
        values: optionLabels(property, Array.isArray(limit) ? limit : []),
      });
    default:
      return t("generative:parameterError.invalidValue", { field });
  }
};

export const getParameterErrors = (requestError) => {
  const errors = requestError?.response?.data?.detail?.errors;
  if (!Array.isArray(errors)) return [];
  return errors.filter((error) => error && typeof error === "object");
};

export const getParameterErrorMessages = (t, errors, properties) => [
  ...new Set(
    (errors ?? [])
      .map((error) => parameterErrorMessage(t, error, properties))
      .filter(Boolean),
  ),
];
