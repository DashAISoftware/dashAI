import { NONE_LABEL_KEY, optionName } from "./unionSchema";

/**
 * Showing a saved parameter value read-only, the way the form names it.
 *
 * The configuration views used to print `String(value)`: an option's raw
 * value ("mle", "k-means++"), "true"/"false" in English in every language, an
 * empty string as a blank cell, and null as a dash whatever it meant. This
 * reads the same declarations the form does: the field's `title`, the
 * `enumNames` of its options (also inside `anyOf` branches), and its
 * `x-none-label`.
 */

/**
 * The name to show for a parameter.
 *
 * @param {string} key the parameter's key
 * @param {object} propertySchema the parameter's schema, if known
 * @returns {string} the declared title, or the key when there is none
 */
export const paramLabel = (key, propertySchema) => propertySchema?.title ?? key;

/** Whether a value is the search envelope of an optimizable parameter. */
export const isSearchEnvelope = (value) =>
  value !== null &&
  typeof value === "object" &&
  !Array.isArray(value) &&
  "optimize" in value &&
  ("fixed_value" in value || "choices" in value || "lower_bound" in value);

/**
 * A parameter value as text.
 *
 * @param {*} value the saved value
 * @param {object} propertySchema the parameter's schema, if known
 * @param {function} t i18next translation function
 * @returns {string} the value as the user should read it
 */
export const formatParamValue = (value, propertySchema, t) => {
  if (value === null || value === undefined) {
    return (
      propertySchema?.[NONE_LABEL_KEY] ?? t("configurableObject:notSpecified")
    );
  }
  if (isSearchEnvelope(value)) {
    if (!value.optimize) {
      return formatParamValue(value.fixed_value, propertySchema, t);
    }
    if (Array.isArray(value.choices)) {
      return value.choices
        .map((choice) => formatParamValue(choice, propertySchema, t))
        .join(t("common:listSeparator"));
    }
    return `${formatParamValue(
      value.lower_bound,
      propertySchema,
      t,
    )} – ${formatParamValue(value.upper_bound, propertySchema, t)}`;
  }
  const named = optionName(propertySchema, value);
  if (named !== undefined) return named;
  if (typeof value === "boolean") {
    return t(value ? "common:yes" : "common:no");
  }
  if (value === "") return t("configurableObject:emptyText");
  if (Array.isArray(value)) {
    const items =
      propertySchema?.items ??
      propertySchema?.anyOf?.find((branch) => branch.type === "array")?.items;
    return value
      .map((item) => formatParamValue(item, items, t))
      .join(t("common:listSeparator"));
  }
  if (typeof value === "object") {
    const str = JSON.stringify(value);
    return str.length > 60 ? `${str.slice(0, 60)}…` : str;
  }
  return String(value);
};

/**
 * The schemas of a nested object's own fields, when the schema declares them.
 *
 * An object whose fields depend on another parameter (the clustering
 * converter's algorithm parameters) declares one set per choice, so the one
 * that applies is picked by the saved value of the parameter it depends on.
 *
 * @param {object} propertySchema the nested object's schema
 * @param {object} siblings the values of the object's siblings
 * @returns {object} field name to schema, empty when nothing is declared
 */
export const nestedProperties = (propertySchema, siblings) => {
  const dependsOn = propertySchema?.dependsOn;
  const conditional =
    dependsOn !== undefined
      ? propertySchema?.conditionalSchemas?.[siblings?.[dependsOn]]
      : undefined;
  return conditional?.properties ?? propertySchema?.properties ?? {};
};

/** Whether a value is a plain nested object of parameters. */
export const isNestedObject = (value) =>
  value !== null &&
  typeof value === "object" &&
  !Array.isArray(value) &&
  !isSearchEnvelope(value);
