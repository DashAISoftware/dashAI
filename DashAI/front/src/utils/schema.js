import * as Yup from "yup";
import { getComponents } from "../api/component";
import i18n from "./i18n";
import { withRules } from "./ruleEngine";
import {
  admitsNull,
  branchHoldsType,
  choiceForValue,
  unionChoices,
  valueBranches,
} from "./unionSchema";

/**
 * Where a schema's cross-field rules travel once `formattedModel` has flattened
 * the JSON Schema down to its properties.
 *
 * A symbol key on purpose: every consumer of a formatted schema walks it with
 * `Object.keys` or `for...in` to render one field per entry, and both ignore
 * symbols, so the rules ride along without ever being mistaken for a field. It
 * is left enumerable so that a consumer which spreads the object (`{...schema}`)
 * keeps them.
 */
export const SCHEMA_RULES = Symbol.for("dashai.schemaRules");

export const fieldTitle = (title, key) => {
  if (title) return title;
  return String(key ?? "")
    .split(".")
    .pop()
    .replace(/_/g, " ")
    .replace(/\w/g, (letter) => letter.toUpperCase());
};

/**
 * Read the cross-field rules off a formatted schema.
 *
 * @param {object} formattedSchema output of `formattedModel`
 * @returns {Array<object>} the rule set, empty when the schema declares none
 */
export const getSchemaRules = (formattedSchema) => {
  const rules = formattedSchema?.[SCHEMA_RULES];
  return Array.isArray(rules) ? rules : [];
};

export async function resolveDefaults(
  modelName,
  { throwOnError = false } = {},
) {
  try {
    const result = await getComponents({ model: modelName });
    const info = Array.isArray(result) ? result[0] : result;
    if (!info?.schema) return {};
    const formatted = await formattedModel(info.schema);
    const { initialValues } = generateYupSchema(formatted);
    return initialValues;
  } catch (e) {
    console.warn(`[resolveDefaults] Failed for ${modelName}:`, e);
    if (throwOnError) throw e;
    return {};
  }
}

/**
 * What an emptied input means for a given field.
 *
 * The problem this answers is old: a cleared text box hands back `""`, and for
 * a field like `group_column` an empty string is not "no value", it is a column
 * named "". sklearn then fails on it, or the backend stores it and a Huey worker
 * raises a KeyError much later. The historical patch went the other way, trying
 * to translate `""` to None during validation, and there was no good place for
 * it: the schema layer cannot tell, from a bare string, whether the author meant
 * "unset" or "the empty string".
 *
 * It can be derived instead, from what the schema already says on the wire:
 *
 *  - The field does not admit null: `""` is a value like any other, so it stays.
 *    A required field then reports itself empty, which is correct.
 *  - It admits null and its placeholder is `""`: the author chose the empty
 *    string as the default, so that is what empty means. This is the case of the
 *    14 `negative_prompt` fields across the diffusion models, and it is exactly
 *    why a single global rule would have been wrong.
 *  - It admits null and its placeholder is anything else: empty means unset.
 *
 * So there is no new keyword, no authoring burden and no backend change. The
 * answer was already in the schema; nobody was reading it.
 *
 * @param {object} subSchema one property of a formatted schema
 * @returns {null|string} the value an emptied input should submit
 */
/**
 * Whether a component's JSON schema declares a column field anywhere: in a
 * parameter, a union, a list's items or a nested schema. The backend looks
 * for the same key when it registers the component.
 *
 * @param {object} schema a JSON schema, or a piece of one
 * @returns {boolean} whether `x-dashai-column` appears in it
 */
export const schemaHasColumnField = (schema) => {
  if (Array.isArray(schema)) return schema.some(schemaHasColumnField);
  if (schema === null || typeof schema !== "object") return false;
  if (schema["x-dashai-column"] !== undefined) return true;
  return Object.values(schema).some(schemaHasColumnField);
};

export const emptyValueFor = (subSchema) => {
  const branches = Array.isArray(subSchema?.anyOf)
    ? subSchema.anyOf
    : [subSchema ?? {}];
  // If "" is one of the offered options it is a value, not emptiness. Plotly's
  // histnorm is the case: its empty string means raw counts.
  const emptyIsAnOption = branches.some(
    (branch) => Array.isArray(branch?.enum) && branch.enum.includes(""),
  );
  if (emptyIsAnOption) return "";
  const admitsNull =
    branches.some((branch) => branch?.type === "null") ||
    subSchema?.type === "null";
  if (!admitsNull) return "";
  return subSchema?.placeholder === "" ? "" : null;
};

/**
 * Replace an emptied input's value with what empty means for that field.
 *
 * Applied at the single point where a form reports a change, so every input
 * type is covered and no leaf component has to know about it.
 *
 * @param {*} value the value the input handed back
 * @param {object} subSchema the schema of the field that changed
 * @returns {*} the value to store
 */
export const normalizeEmptyValue = (value, subSchema) => {
  if (value !== "" && value !== undefined) return value;
  return emptyValueFor(subSchema);
};

// Generate a Yup schema from a JSON schema object based on the JSON schema specification from the api, it also generates the initial values of the form
export const generateYupSchema = (schemaObj) => {
  const schema = {};
  const initialValues = {};

  // Iterate over the properties of the schema object
  Object.keys(schemaObj).forEach((key) => {
    const subSchema = schemaObj[key];
    const field = generateField(subSchema);
    schema[key] = field;
    initialValues[key] = generateInitialValues(subSchema);
  });

  // withRules falls back to a plain object schema when there are no rules, so
  // every existing form keeps exactly the validation it had.
  return {
    schema: withRules(schema, getSchemaRules(schemaObj)),
    initialValues,
  };
};

export const generateInitialValues = (subSchema) => {
  let initialValues = {};

  // Special case for optimizable fields
  if (subSchema.placeholder?.optimize !== undefined) {
    initialValues = subSchema.placeholder;
  } else if (subSchema.type !== "object") {
    initialValues = subSchema.placeholder;
  } else if (subSchema.parent) {
    // If the object has a parent, we need to create the initial values accordingly
    initialValues = {
      properties: {
        component: subSchema.properties.component,
        params: {
          comp: {
            component: subSchema.properties.params.comp.component,
            params: Object.keys(subSchema.properties.params.comp.params).reduce(
              (acc, current) => {
                acc[current] = generateInitialValues(
                  subSchema.properties.params.comp.params[current],
                );
                return acc;
              },
              {},
            ),
          },
        },
      },
    };
  } else {
    initialValues = Object.keys(subSchema.properties).reduce((acc, current) => {
      acc[current] = generateInitialValues(subSchema.properties[current]);
      return acc;
    }, {});
  }
  return initialValues;
};

const generateField = (subSchema) => {
  let field;

  // SPECIAL CASE: If it has placeholder.optimize, it is an optimizable field
  // It must be validated as an object regardless of the declared type
  if (subSchema.placeholder?.optimize !== undefined) {
    // A parameter picked out of a set is searched over a subset of its
    // options, not an interval, so the envelope carries `choices` and the
    // numeric validators below would reject every one of its values.
    if (
      subSchema["x-dashai-search-dtype"] === "categorical" ||
      subSchema.placeholder?.choices !== undefined
    ) {
      // Same order of preference as the renderer, so what the control offers
      // and what passes validation are one list. The declared search space
      // comes first because it is the only place that names every option: a
      // field that also admits null keeps its `enum` inside an `anyOf` branch
      // that does not mention null, and a boolean has no `enum` at all.
      const options =
        subSchema.placeholder?.choices ??
        subSchema.enum ??
        subSchema.anyOf?.find((branch) => branch.enum !== undefined)?.enum;
      const option =
        options === undefined
          ? Yup.mixed().nullable()
          : Yup.mixed()
              .label(subSchema.title)
              .nullable()
              .oneOf([...options, null], oneOfMessage);

      let categorical = Yup.object().shape({
        fixed_value: option,
        choices: Yup.array()
          .of(
            options === undefined
              ? Yup.mixed()
              : Yup.mixed().label(subSchema.title).oneOf(options, oneOfMessage),
          )
          .nullable(),
        optimize: Yup.boolean(),
      });

      categorical = categorical.test(
        "choices-validation",
        () => i18n.t("configurableObject:atLeastTwoOptions"),
        function (value) {
          if (!value?.optimize) return true;
          const choices = value.choices ?? [];
          return (
            choices.length >= 2 && new Set(choices).size === choices.length
          );
        },
      );

      return subSchema.required
        ? categorical.label(subSchema.title).required(requiredMessage)
        : categorical;
    }

    // A field that also admits null keeps its bounds one level down, in the
    // `anyOf` branch that is not the null one. Reading them only off the
    // property left the thirteen revived nullable parameters — `max_depth`,
    // `max_leaf_nodes`, `max_samples` — with no bounds enforced in the form at
    // all, so a depth of -3 reached the backend before anything objected.
    const bounded =
      subSchema.minimum !== undefined || subSchema.maximum !== undefined
        ? subSchema
        : (subSchema.anyOf?.find(
            (branch) =>
              branch.minimum !== undefined ||
              branch.maximum !== undefined ||
              branch.exclusiveMinimum !== undefined ||
              branch.exclusiveMaximum !== undefined,
          ) ?? subSchema);

    const withBounds = (validator) =>
      applyMinMax(
        validator.label(subSchema.title),
        bounded.minimum,
        bounded.maximum,
        bounded.exclusiveMinimum,
        bounded.exclusiveMaximum,
      );

    // Create base validators for optimizer fields with min/max constraints.
    // A whole-number parameter checks for whole numbers: its inputs keep what
    // was typed rather than truncating it, so 1.5 has to be reported here.
    const numericType =
      subSchema["x-dashai-search-dtype"] === "integer" ||
      subSchema.type === "integer"
        ? "integer"
        : "number";
    const fixedValueValidator = withBounds(
      getTypeValidator(numericType).nullable(),
    );
    const lowerBoundValidator = withBounds(
      getTypeValidator(numericType).nullable(),
    );
    const upperBoundValidator = withBounds(
      getTypeValidator(numericType).nullable(),
    );

    field = Yup.object()
      .shape({
        fixed_value: fixedValueValidator,
        lower_bound: lowerBoundValidator,
        upper_bound: upperBoundValidator,
        optimize: Yup.boolean(),
      })
      .test(
        "bounds-validation",
        () => i18n.t("configurableObject:error.lowerAboveUpper"),
        function (value) {
          if (!value) return true;
          const { lower_bound, upper_bound } = value;

          // Only validate if both bounds are defined
          if (lower_bound != null && upper_bound != null) {
            return lower_bound <= upper_bound;
          }
          return true;
        },
      );

    // Apply required validation if necessary
    if (subSchema.required) {
      field = field.label(subSchema.title).required(requiredMessage);
    }

    return field;
  }

  // A column of the dataset: its name, or null when an optional one is unset.
  // Which columns it may name is the selector's business and the backend's.
  // Required unless the declaration says otherwise, as in ColumnInput.
  if (subSchema["x-dashai-column"] !== undefined) {
    const column = Yup.string().nullable();
    return subSchema["x-dashai-column"].required !== false
      ? column.label(subSchema.title).required(requiredMessage)
      : column;
  }

  // For normal fields (non-optimizable)
  if (subSchema.anyOf) {
    field = getAnyOfValidator(subSchema);
  } else if (subSchema.type === "object") {
    field = Yup.object();

    if (subSchema.conditionalSchemas) {
      field = Yup.object();
    } else if (!subSchema.parent) {
      const properties = {};
      Object.keys(subSchema.properties).forEach((key) => {
        properties[key] = generateField(subSchema.properties[key]);
      });
      field = field.shape(properties);
    } else {
      field = getValidator(subSchema);
    }
  } else {
    field = getValidator(subSchema);
  }

  return field;
};

const getTypeValidator = (type) => {
  switch (type) {
    case "integer":
      return Yup.number().typeError(typeMessage).integer(integerMessage);
    case "number":
      return Yup.number().typeError(typeMessage);
    case "array":
      return Yup.array().typeError(typeMessage);
    case "string":
      return Yup.string().typeError(typeMessage);
    case "boolean":
      return Yup.boolean().typeError(typeMessage);
    case "null":
      return Yup.mixed().nullable();
    case "object":
      return Yup.object().typeError(typeMessage);
    default:
      throw new Error(`Unsupported type: ${type}`);
  }
};

export const requiredMessage = ({ path }) =>
  i18n.t("configurableObject:error.requiredField", { field: path });

export const typeMessage = (params) => {
  if (params.originalValue === null || params.originalValue === "") {
    return requiredMessage(params);
  }
  if (params.type === "number") {
    return i18n.t("configurableObject:error.mustBeNumber", {
      field: params.path,
    });
  }
  return i18n.t("configurableObject:error.invalidValue", {
    field: params.path,
  });
};

export const integerMessage = ({ path }) =>
  i18n.t("configurableObject:error.mustBeInteger", { field: path });

export const minValueMessage = ({ path, min }) =>
  i18n.t("configurableObject:error.minValue", { field: path, limit: min });

export const maxValueMessage = ({ path, max }) =>
  i18n.t("configurableObject:error.maxValue", { field: path, limit: max });

export const greaterThanMessage = ({ path, more }) =>
  i18n.t("configurableObject:mustBeGreaterThan", { field: path, limit: more });

export const lessThanMessage = ({ path, less }) =>
  i18n.t("configurableObject:mustBeLessThan", { field: path, limit: less });

const oneOfMessage = ({ path, resolved }) =>
  i18n.t("configurableObject:error.oneOf", {
    field: path,
    values: resolved
      .filter((value) => value !== null && value !== undefined)
      .join(", "),
  });

export const tooFewValuesMessage = ({ path, min }) =>
  i18n.t("configurableObject:error.tooFewValues", { field: path, limit: min });

export const tooManyValuesMessage = ({ path, max }) =>
  i18n.t("configurableObject:error.tooManyValues", { field: path, limit: max });

const applyRequired = (validator, required, enumValues) => {
  if (!required) return validator;
  // "" is a value when the options offer it, as `emptyValueFor` says: a
  // required field holding it is filled. Formik hands every "" to yup as
  // undefined, so here undefined is that option, and only null is missing.
  if (Array.isArray(enumValues) && enumValues.includes("")) {
    return validator.test(
      "required",
      requiredMessage,
      (value) => value !== null,
    );
  }
  return validator.required(requiredMessage);
};

const applyEnum = (validator, enumValues) => {
  if (enumValues) {
    return validator.oneOf(enumValues, oneOfMessage);
  }
  return validator;
};

const applyMinMax = (
  validator,
  minimum,
  maximum,
  exclusiveMinimum,
  exclusiveMaximum,
) => {
  if (minimum !== undefined) {
    validator = validator.min(minimum, minValueMessage);
  }
  if (maximum !== undefined) {
    validator = validator.max(maximum, maxValueMessage);
  }
  if (exclusiveMinimum !== undefined) {
    validator = validator.moreThan(exclusiveMinimum, greaterThanMessage);
  }
  if (exclusiveMaximum !== undefined) {
    validator = validator.lessThan(exclusiveMaximum, lessThanMessage);
  }
  return validator;
};

/**
 * Enforce the standard JSON Schema `multipleOf` keyword.
 *
 * Yup has no built-in for it, so it rides a test. Used by the diffusion models'
 * image sizes, which have to be multiples of 8 because the VAE downsamples by
 * that factor: the constraint used to live in the description in five languages
 * and nothing checked it, so a width of 513 reached the pipeline.
 *
 * @param {object} validator a Yup number validator
 * @param {number|undefined} multipleOf the required factor
 * @returns {object} the validator, with the constraint applied when there is one
 */
export const applyMultipleOf = (validator, multipleOf) => {
  if (multipleOf === undefined || multipleOf === null) return validator;
  return validator.test(
    "multiple-of",
    ({ path }) =>
      i18n.t("configurableObject:error.multipleOf", {
        field: path,
        factor: multipleOf,
      }),
    // An absent value is the required check's business, not this one's, and a
    // non-number is the type check's.
    (value) =>
      value === undefined ||
      value === null ||
      !Number.isFinite(Number(value)) ||
      Number(value) % multipleOf === 0,
  );
};

const applyArrayConstraints = (validator, itemSchema, minItems, maxItems) => {
  if (itemSchema) {
    validator = validator.of(itemSchema);
  }
  if (minItems !== undefined) {
    validator = validator.min(minItems, tooFewValuesMessage);
  }
  if (maxItems !== undefined) {
    validator = validator.max(maxItems, tooManyValuesMessage);
  }
  return validator;
};

/**
 * Validate a field whose schema is an `anyOf`: a value of one of several
 * shapes, or null when the field admits it.
 *
 * It used to be `Yup.mixed().nullable()`, which accepted anything: a depth of
 * -3, a whole-number count of 1.5, and an empty union that does not admit
 * null, which then failed on the server instead of in the form.
 *
 * Empty is valid only when the field admits null, and otherwise reported as a
 * missing value. A value is valid when some branch of its type accepts it, so
 * 0.5 passes `int | float(0, 1)` through the fraction branch; when none does,
 * the first such branch's own message is shown ("must be a whole number",
 * "must be at least 1").
 *
 * A value alone does not say which option it was typed under, so this is the
 * check for a value nobody is editing. While the form shows the field,
 * `getChoiceError` also holds the value to the option picked.
 *
 * @param {object} subSchema one property of a formatted schema
 * @returns {import("yup").AnySchema} a Yup validator
 */
export const getAnyOfValidator = (subSchema) => {
  const nullable = admitsNull(subSchema);
  const branches = valueBranches(subSchema);
  const label = subSchema.title;

  return Yup.mixed()
    .nullable()
    .label(label)
    .test("any-of", function (value) {
      if (value === null || value === undefined || value === "") {
        return (
          nullable ||
          this.createError({ message: requiredMessage({ path: label }) })
        );
      }
      let firstMessage;
      for (const branch of branches) {
        if (!branchHoldsType(branch, value)) continue;
        try {
          getValidator({
            ...branch,
            title: label,
            required: false,
          }).validateSync(value);
          return true;
        } catch (error) {
          firstMessage ??= error.message;
        }
      }
      return this.createError({
        message:
          firstMessage ??
          i18n.t("configurableObject:error.invalidValue", { field: label }),
      });
    });
};

/**
 * What is wrong with an `anyOf` field, given the option picked for it.
 *
 * The value has to satisfy the option the user picked, not just any of them:
 * 0.5 under "Number of components" is a mistake even though PCA also takes a
 * fraction. An option that asks for a value and has none is a missing value:
 * "nothing" is an option of its own, and submitting null for "Set a value"
 * would be choosing it for the user.
 *
 * @param {object} subSchema one property of a formatted schema
 * @param {*} value the field's value
 * @param {string|null} picked key of the option picked, see `unionChoices`
 * @returns {string|undefined} the message, or undefined when it is fine
 */
export const getChoiceError = (subSchema, value, picked = null) => {
  const choices = unionChoices(subSchema, i18n.t);
  const key = choiceForValue(choices, value, picked);
  const choice = choices.find((candidate) => candidate.key === key);
  const empty = value === null || value === undefined || value === "";
  if (empty && choice?.kind !== "none" && choice?.kind !== "option") {
    return requiredMessage({ path: subSchema.title });
  }
  if (choice?.kind !== "branch") return undefined;
  try {
    getValidator({
      ...choice.branch,
      title: subSchema.title,
      required: false,
    }).validateSync(value);
    return undefined;
  } catch (error) {
    return error.message;
  }
};

// Generate a Yup validator from a JSON schema object
export const getValidator = (option) => {
  let validator;

  validator = getTypeValidator(option.type).label(option.title);
  if (option.type === "array" && option.items) {
    const itemValidator = getValidator({
      title: option.title,
      ...option.items,
    });
    validator = applyArrayConstraints(
      validator,
      itemValidator,
      option.minItems,
      option.maxItems,
    );
  }
  validator = applyEnum(validator, option.enum);
  validator = applyMinMax(
    validator,
    option.minimum,
    option.maximum,
    option.exclusiveMinimum,
    option.exclusiveMaximum,
  );
  validator = applyMultipleOf(validator, option.multipleOf);
  validator = applyRequired(validator, option.required, option.enum);

  return validator;
};

// Format the model schema to include the subforms
export const formattedModel = async (schema) => {
  const subforms = {};
  const required = schema.required || [];

  await Promise.all(
    Object.keys(schema.properties)
      .filter((key) => {
        return (
          schema.properties[key].type === "object" &&
          schema.properties[key].parent
        );
      })
      .map(async (key) => {
        const obj = schema.properties[key];

        const subform = await getComponents({
          model: obj.placeholder.component,
        });
        const childParams = await formattedModel(subform.schema);
        Object.entries(obj.placeholder.params ?? {}).forEach(
          ([paramKey, value]) => {
            const field = childParams[paramKey];
            if (!field) return;
            childParams[paramKey] =
              field.placeholder?.optimize !== undefined
                ? {
                    ...field,
                    placeholder: { ...field.placeholder, fixed_value: value },
                  }
                : { ...field, placeholder: value };
          },
        );

        subforms[key] = {
          properties: {
            component: obj.parent,
            params: {
              comp: {
                component: obj.placeholder.component,
                params: childParams,
              },
            },
          },
          type: "object",
          description: obj.description,
          title: obj.title,
          parent: obj.parent,
        };
      }),
  );

  const formattedSchema = { ...schema.properties, ...subforms };

  // Add required property to each key-value pair in the formattedSchema object
  Object.keys(formattedSchema).forEach((key) => {
    formattedSchema[key] = {
      ...formattedSchema[key],
      required: required.includes(key),
    };
  });

  // This function flattens the schema down to its properties, which is where
  // the root-level rule set would otherwise be dropped. Carry it on a symbol
  // so it survives without becoming a fourteenth field to render.
  formattedSchema[SCHEMA_RULES] = Array.isArray(schema["x-dashai-rules"])
    ? schema["x-dashai-rules"]
    : [];

  return formattedSchema;
};

// Format the subform schema to include the parent model
export const formattedSubform = ({ parent, model, params }) => ({
  properties: {
    component: parent,
    params: {
      comp: {
        component: model,
        params,
      },
    },
  },
});

export const checkIfHaveOptimazers = (values) => {
  if (!values) return false;

  for (const key of Object.keys(values)) {
    const param = values[key];
    if (!param || typeof param !== "object") continue;

    if (param.optimize) {
      return true;
    }

    // Only return true if a recursive check finds something
    if (checkIfHaveOptimazers(param)) {
      return true;
    }
  }

  return false;
};

export const checkHowManyOptimazers = (values) => {
  let count = 0;

  if (!values) return count;

  for (const key of Object.keys(values)) {
    const param = values[key];
    if (!param || typeof param !== "object") continue;

    if (param.optimize) {
      count += 1;
    }

    // Recursively count optimizers in nested objects
    count += checkHowManyOptimazers(param);
  }

  return count;
};

export const getParamsFromSubform = (subform) => {
  if (!subform) {
    return null;
  }
  if (subform.properties?.params?.comp?.params) {
    return subform.properties.params.comp.params;
  }
  if (subform.params !== undefined) {
    return subform.params;
  }
  return subform.properties?.params ?? null;
};

export const getModelFromSubform = (subform) => {
  if (!subform) {
    return null;
  }
  if (subform.component !== undefined) {
    return subform.component;
  }
  if (subform.properties?.params?.comp?.component) {
    return subform.properties.params.comp.component;
  }
  return subform.properties?.component ?? null;
};
