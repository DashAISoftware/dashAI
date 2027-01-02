import { useCallback, useMemo } from "react";
import FormSchemaField from "./FormSchemaField";
import FormSchemaFieldCard from "./FormSchemaFieldCard";
import ChoiceField from "./ChoiceField";
import FormSchemaFieldWithCollapse from "./FormSchemaFieldWithCollapse";
import FormSchemaFieldWithOptimizers from "./FormSchemaFieldWithOptimizers";
import FormSchemaFieldWithParent from "./FormSchemaFieldWithParent";
import {
  fieldTitle,
  getSchemaRules,
  normalizeEmptyValue,
} from "../../utils/schema";
import { evaluateRules } from "../../utils/ruleEngine";
import { NONE_LABEL_KEY } from "../../utils/unionSchema";
import { FormCardProvider } from "../../contexts/FormCardContext";
import { Box, Stack, Typography } from "@mui/material";
import PropTypes from "prop-types";

const getInitialValueFromSchema = (schema) => {
  if (schema.type !== "object") {
    return schema.placeholder;
  }

  return Object.keys(schema.properties ?? {}).reduce((acc, key) => {
    acc[key] = getInitialValueFromSchema(schema.properties[key]);
    return acc;
  }, {});
};

const resolveConditionalSchema = (schema, values) => {
  if (!schema?.dependsOn || !schema?.conditionalSchemas) {
    return schema;
  }

  const selectedValue = values?.[schema.dependsOn];
  const conditionalSchema = schema.conditionalSchemas[selectedValue];

  if (!conditionalSchema) {
    return schema;
  }

  return {
    ...schema,
    ...conditionalSchema,
    properties: conditionalSchema.properties ?? schema.properties,
  };
};

// Extracted to its own component so useMemo is called at the top level (Rules of Hooks)
function SubFieldItem({
  objName,
  subField,
  value,
  error,
  handleChange,
  setError,
  fieldSubschema,
  formik,
}) {
  const subFieldObj = useMemo(
    () => ({
      value: value?.[subField],
      error: error?.[subField],
      onChange: handleChange(objName, subField),
    }),
    [value, error, objName, subField, handleChange],
  );

  return (
    <Box
      sx={{
        mb: 4,
        "& .MuiInputLabel-root": { display: "none" },
        "& .MuiOutlinedInput-notchedOutline legend > span": {
          display: "none",
        },
      }}
    >
      <Typography
        variant="body2"
        fontWeight={600}
        color="text.primary"
        sx={{ mb: 1 }}
      >
        {fieldTitle(fieldSubschema.title, subField)}
      </Typography>
      <FormCardProvider>
        {/* A nested field may admit null or take several shapes just like a
            top-level one, and FormSchemaField has no single `type` to switch
            on for it, so it would render nothing. */}
        {Array.isArray(fieldSubschema.anyOf) &&
        fieldSubschema["x-dashai-column"] === undefined ? (
          <ChoiceField
            schema={fieldSubschema}
            objName={`${objName}.${subField}`}
            field={subFieldObj}
            formik={formik}
            card={false}
          />
        ) : (
          <FormSchemaField
            objName={`${objName}.${subField}`}
            setError={setError}
            paramJsonSchema={fieldSubschema}
            field={subFieldObj}
          />
        )}
      </FormCardProvider>
      {fieldSubschema.description && (
        <Typography
          variant="caption"
          color="text.secondary"
          sx={{ display: "block", mt: 2, lineHeight: 1.5 }}
        >
          {fieldSubschema.description}
        </Typography>
      )}
    </Box>
  );
}

SubFieldItem.propTypes = {
  objName: PropTypes.string.isRequired,
  subField: PropTypes.string.isRequired,
  value: PropTypes.any,
  error: PropTypes.any,
  handleChange: PropTypes.func.isRequired,
  setError: PropTypes.func,
  fieldSubschema: PropTypes.object.isRequired,
  formik: PropTypes.object.isRequired,
};

/**
 * The component branch of a field that is a component or null, if it is one.
 *
 * Such a field is an `anyOf` of exactly two branches: an object that names the
 * `parent` its components descend from, and null.
 *
 * @param {object} fieldSchema one property of a formatted schema
 * @returns {object|null} the component branch, or null for any other field
 */
const nullableParentBranch = (fieldSchema) => {
  const branches = fieldSchema?.anyOf;
  if (!Array.isArray(branches) || branches.length !== 2) return null;
  const component = branches.find((branch) => Boolean(branch?.parent));
  const admitsNull = branches.some((branch) => branch?.type === "null");
  return component && admitsNull ? component : null;
};

function FormSchemaRenderFields({
  modelSchema,
  formik,
  autoSave,
  handleUpdateSchema,
  onFormSubmit,
  setError,
  errorsMessage,
  spacing = 1,
  excludeFields = [],
  columns = 1,
  component = "",
}) {
  const handleChange = useCallback(
    (name, subName) => (rawValue) => {
      const fieldPath = subName ? `${name}.${subName}` : name;
      const dependentValues = {};

      // One place decides what an emptied input means, so no leaf input has to
      // know: a cleared box on a nullable field submits null instead of the
      // empty string that used to reach sklearn as a column named "".
      const fieldSchema = subName
        ? resolveConditionalSchema(modelSchema?.[name], formik.values)
            ?.properties?.[subName]
        : modelSchema?.[name];
      const value = normalizeEmptyValue(rawValue, fieldSchema);
      formik.setFieldValue(fieldPath, value, true);
      // Always pass complete formik.values so handleUpdateSchema receives
      // ALL fields regardless of whether the context store has been
      // initialised yet (prevents race-condition with useEffect init).
      let updatedValues = { ...formik.values, [fieldPath]: value };

      if (subName) {
        // A sub-field also has to land nested, not only under its dotted path.
        updatedValues = {
          ...updatedValues,
          [name]: {
            ...(formik.values?.[name] ?? {}),
            [subName]: value,
          },
        };
      } else {
        Object.entries(modelSchema ?? {}).forEach(
          ([schemaKey, schemaValue]) => {
            if (
              schemaValue?.dependsOn === name &&
              schemaValue?.conditionalSchemas?.[value]
            ) {
              const dependentSchema = {
                ...schemaValue,
                ...schemaValue.conditionalSchemas[value],
                properties:
                  schemaValue.conditionalSchemas[value].properties ??
                  schemaValue.properties,
              };
              const initialValue = getInitialValueFromSchema(dependentSchema);
              dependentValues[schemaKey] = initialValue;
              formik.setFieldValue(schemaKey, initialValue, true);
            }
          },
        );
      }

      handleUpdateSchema(
        { ...updatedValues, ...dependentValues },
        autoSave ? onFormSubmit : null,
      );
    },
    [formik, handleUpdateSchema, autoSave, onFormSubmit, modelSchema],
  );

  // Which fields the schema's own rules say are meaningful right now. The
  // errors those same rules produce arrive through formik, because the yup
  // schema built in generateYupSchema already enforces them; here we only need
  // the render side: what to disable and what to leave out.
  //
  // A field whose relevance cannot be judged yet stays relevant, so nothing is
  // ever disabled just because something else has not been filled in.
  const relevance = useMemo(
    () =>
      modelSchema
        ? evaluateRules(getSchemaRules(modelSchema), formik?.values ?? {})
            .relevance
        : {},
    [modelSchema, formik?.values],
  );

  const renderFields = useCallback(() => {
    const entries = [];
    const addField = (layout, node) => entries.push({ ...layout, node });

    for (const key in modelSchema) {
      // Fields the caller renders by hand: a schema field whose input needs
      // context the schema cannot carry, such as a dataset's column names.
      if (excludeFields.includes(key)) continue;

      const fieldState = relevance[key];
      const isIrrelevant = fieldState !== undefined && !fieldState.relevant;
      // "hide" takes the control away; "omit" additionally drops the key from
      // the payload, which some backends distinguish by presence. Both are the
      // same decision here: do not render it.
      if (isIrrelevant && fieldState.effect !== "disable") continue;
      // Honoured by the scalar and anyOf branches below. An optimizer field
      // or a nested component field cannot be disabled yet, and no shipped
      // schema asks for it; passing the prop to a component that ignores it
      // would just make it look handled. "hide" and "omit" work everywhere,
      // because they are decided above before any branch is chosen.
      const disabled = isIrrelevant && fieldState.effect === "disable";

      const fieldSchema = resolveConditionalSchema(
        modelSchema[key],
        formik?.values,
      );
      // The cards render their description as markdown, so the reason a
      // control is inert sits right under it in italics rather than leaving
      // the user to wonder why they cannot type into it.
      const description =
        disabled && fieldState.reason
          ? `${fieldSchema.description ?? ""}\n\n_${fieldState.reason}_`
          : fieldSchema.description;
      const objName = key;
      const value = formik?.values?.[objName];
      const error = formik?.errors?.[objName];
      const isOptimizable = fieldSchema.placeholder?.optimize !== undefined;
      const isColumn = fieldSchema["x-dashai-column"] !== undefined;

      const baseField = {
        value,
        error,
        onChange: handleChange(objName),
      };

      if (isOptimizable) {
        // FormSchemaFieldWithOptimizers renders its own card.
        //
        // Checked before `anyOf` on purpose. A field that admits null emits
        // `anyOf`, so the union picker used to win and an optimizable nullable
        // field could never show its toggle. Nothing regressed by flipping the
        // order: until now every such field carried `placeholder=None`, which
        // means no optimize signal at all, so none of them reached this branch
        // anyway.
        addField(
          { wide: Boolean(value?.optimize) },
          <FormSchemaFieldWithOptimizers
            key={objName}
            objName={objName}
            paramJsonSchema={fieldSchema}
            field={baseField}
          />,
        );
      } else if (nullableParentBranch(fieldSchema)) {
        addField(
          { wide: true },
          <FormSchemaFieldWithParent
            key={objName}
            name={objName}
            field={baseField}
            parent={nullableParentBranch(fieldSchema).parent}
            label={fieldSchema.title}
            description={description}
            nullable
            noneLabel={fieldSchema[NONE_LABEL_KEY]}
          />,
        );
      } else if ("anyOf" in fieldSchema && !isColumn) {
        // A value or nothing, or a choice between shapes: a dropdown named
        // only by what the backend declares, in its own card.
        addField(
          { wide: false },
          <ChoiceField
            key={`${component}.${objName}`}
            schema={fieldSchema}
            objName={objName}
            field={baseField}
            formik={formik}
            description={description}
            disabled={disabled}
          />,
        );
      } else if (fieldSchema.type === "object") {
        if (Boolean(fieldSchema?.parent)) {
          // FormSchemaFieldWithParent renders its own card
          addField(
            { wide: true },
            <FormSchemaFieldWithParent
              key={objName}
              name={objName}
              field={baseField}
              parent={fieldSchema.parent}
              label={fieldSchema.title}
              description={fieldSchema.description}
            />,
          );
        } else {
          // FormSchemaFieldWithCollapse renders its own card
          addField(
            { wide: true },
            <FormSchemaFieldWithCollapse
              key={objName}
              name={objName}
              label={fieldSchema.title}
              description={fieldSchema.description}
              errorMessage={errorsMessage?.[objName]?.message}
              defaultExpanded={Boolean(fieldSchema?.dependsOn)}
            >
              {fieldSchema?.properties &&
                Object.keys(fieldSchema.properties).map((subField) => (
                  <SubFieldItem
                    // Named by the component and, when the fields depend on
                    // another choice (the clustering algorithm), by that
                    // choice: the next one may have a field called the same.
                    key={`${component}.${objName}.${
                      formik?.values?.[fieldSchema.dependsOn] ?? ""
                    }.${subField}`}
                    objName={objName}
                    subField={subField}
                    value={value}
                    error={error}
                    handleChange={handleChange}
                    setError={setError}
                    fieldSubschema={fieldSchema.properties[subField]}
                    formik={formik}
                  />
                ))}
            </FormSchemaFieldWithCollapse>,
          );
        }
      } else {
        // Simple scalar fields — wrap in a card here
        addField(
          { wide: false },
          <FormSchemaFieldCard
            key={objName}
            label={fieldSchema.title}
            paramKey={objName}
            description={description}
          >
            <FormSchemaField
              objName={objName}
              paramJsonSchema={fieldSchema}
              field={baseField}
              disabled={disabled}
            />
          </FormSchemaFieldCard>,
        );
      }
    }

    return entries;
  }, [
    modelSchema,
    formik.values,
    formik.errors,
    handleChange,
    setError,
    errorsMessage,
    excludeFields,
    relevance,
    component,
  ]);

  if (!modelSchema) return null;

  const entries = renderFields();

  if (columns > 1) {
    return (
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "minmax(0, 1fr)",
            sm: `repeat(${columns}, minmax(0, 1fr))`,
          },
          gap: 3,
        }}
      >
        {entries.map(({ node, wide }) => (
          <Box
            key={node.key}
            sx={{
              gridColumn: wide ? "1 / -1" : "auto",
              display: "flex",
              flexDirection: "column",
              minWidth: 0,
              "& > *": { flex: 1 },
            }}
          >
            {node}
          </Box>
        ))}
      </Box>
    );
  }

  return <Stack spacing={spacing}>{entries.map(({ node }) => node)}</Stack>;
}

FormSchemaRenderFields.propTypes = {
  modelSchema: PropTypes.object,
  formik: PropTypes.object.isRequired,
  autoSave: PropTypes.bool,
  handleUpdateSchema: PropTypes.func.isRequired,
  onFormSubmit: PropTypes.func,
  setError: PropTypes.func,
  errorsMessage: PropTypes.object,
  spacing: PropTypes.number,
  excludeFields: PropTypes.arrayOf(PropTypes.string),
  columns: PropTypes.number,
  // The component whose fields these are. What a field remembers of its own
  // (the option picked) is kept per component, not per field name.
  component: PropTypes.string,
};

export default FormSchemaRenderFields;
