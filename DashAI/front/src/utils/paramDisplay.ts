import type { TFunction } from "i18next";
import { fieldTitle } from "./schema";
import { NONE_LABEL_KEY, optionName } from "./unionSchema";

/**
 * Showing a saved parameter read-only, the way the form names it.
 *
 * Reads the same declarations as the form: the field's `title`, the names of
 * its options (`enumNames`, also inside `anyOf` branches) and what null means
 * for it (`x-none-label`). Without them a card would show "mle", "true" or
 * "null" where the form said "Guessed from the data", "On" or "All the
 * components".
 */

/** One property of a component's schema, as much of it as is read here. */
export interface ParamSchema {
  title?: string;
  properties?: ParamSchemas;
  items?: ParamSchema;
  anyOf?: ParamSchema[];
  dependsOn?: string;
  conditionalSchemas?: Record<string, { properties?: ParamSchemas }>;
  [key: string]: unknown;
}

export type ParamSchemas = Record<string, ParamSchema>;

type Values = Record<string, unknown>;

export const paramLabel = (key: string, schema?: ParamSchema): string =>
  (fieldTitle as (title: string | undefined, key: string) => string)(
    schema?.title,
    key,
  );

/** What null means for a field, or a generic "Not specified". */
export const noneText = (
  schema: ParamSchema | null | undefined,
  t: TFunction,
): string =>
  (schema?.[NONE_LABEL_KEY] as string | undefined) ??
  t("configurableObject:notSpecified");

const isObject = (value: unknown): value is Values =>
  value !== null && typeof value === "object" && !Array.isArray(value);

/** Whether a value is the search envelope of an optimizable parameter. */
const isSearchEnvelope = (value: unknown): value is Values =>
  isObject(value) && "fixed_value" in value;

/** Whether a value is a plain nested object of parameters. */
export const isNestedObject = (value: unknown): value is Values =>
  isObject(value) && !isSearchEnvelope(value) && Object.keys(value).length > 0;

/** The declared name of an option, or undefined when the value is not one. */
export const optionLabel = (
  schema: ParamSchema | null | undefined,
  value: unknown,
): string | undefined =>
  (
    optionName as (
      schema: ParamSchema | null | undefined,
      value: unknown,
    ) => string | undefined
  )(schema, value);

export function formatParamValue(
  value: unknown,
  schema: ParamSchema | null | undefined,
  t: TFunction,
): string {
  if (value === null || value === undefined) return noneText(schema, t);
  if (isSearchEnvelope(value)) {
    if (!value.optimize) return formatParamValue(value.fixed_value, schema, t);
    if (Array.isArray(value.choices)) {
      return value.choices
        .map((choice) => formatParamValue(choice, schema, t))
        .join(t("common:listSeparator"));
    }
    return [value.lower_bound, value.upper_bound]
      .map((bound) => formatParamValue(bound, schema, t))
      .join(" – ");
  }
  const named = optionLabel(schema, value);
  if (named !== undefined) return named;
  if (typeof value === "boolean") return t(value ? "common:on" : "common:off");
  if (value === "") return t("configurableObject:emptyText");
  if (Array.isArray(value)) {
    const items =
      schema?.items ??
      schema?.anyOf?.find((branch) => branch.items !== undefined)?.items;
    return value
      .map((item) => formatParamValue(item, items, t))
      .join(t("common:listSeparator"));
  }
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

/**
 * Whether a parameter shows its value as saved (a number, a column name)
 * rather than words that name it. Only the first reads as code and can be cut
 * short; a name has to be read whole.
 */
export function showsLiteral(
  value: unknown,
  schema: ParamSchema | null | undefined,
): boolean {
  if (isSearchEnvelope(value)) {
    return value.optimize
      ? !Array.isArray(value.choices)
      : showsLiteral(value.fixed_value, schema);
  }
  if (value === null || value === undefined || value === "") return false;
  if (typeof value === "boolean") return false;
  return optionLabel(schema, value) === undefined;
}

/**
 * The schemas of a nested object's own fields.
 *
 * An object whose fields depend on another parameter (the parameters of the
 * clustering converter's algorithm) declares one set per choice, picked by the
 * saved value of that parameter.
 */
export const nestedProperties = (
  schema: ParamSchema | undefined,
  siblings: Values,
): ParamSchemas => {
  const choice =
    schema?.dependsOn !== undefined
      ? String(siblings[schema.dependsOn])
      : undefined;
  return (
    (choice !== undefined
      ? schema?.conditionalSchemas?.[choice]?.properties
      : undefined) ??
    schema?.properties ??
    {}
  );
};
