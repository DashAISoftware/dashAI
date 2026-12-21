/**
 * Which dataset columns a component will accept, decided in one place.
 *
 * A component's metadata declares three restrictions and the backend applies
 * them in `validate_columns` (DashAI/back/exploration/base_explorer.py):
 *
 *   - `allowed_types`: semantic types. An empty list means no restriction.
 *   - `allowed_dtypes`: storage dtypes. An empty list means no restriction, and
 *     the backend normalizes `["*"]` to `[]` before serving, so `"*"` never
 *     reaches the browser.
 *   - `non_allowed_dtypes`: a blacklist, always present in the payload.
 *
 * That contract was reimplemented four times in the frontend and one copy went
 * stale: it read `restricted_dtypes`, a key renamed to `non_allowed_dtypes` and
 * explicitly popped by the backend, and it tested `allowed_dtypes.includes("*")`
 * to mean "no restriction". Since the backend had normalized `["*"]` away, that
 * test was always false, so an explorer with no dtype restriction filtered its
 * columns against an empty allow-list, ended up with none, and was disabled.
 * The undefined blacklist threw before any of that could be seen, so the
 * exploration picker showed an error and no options at all.
 *
 * One implementation, mirroring the backend's, so the copies cannot drift again.
 */

/**
 * @typedef {object} ColumnEligibility
 * @property {Array<object>} validColumns columns the component accepts
 * @property {null|{kind: "exact"|"min", required: number, available: number}} shortfall
 *   set when there are fewer acceptable columns than the component needs
 * @property {string[]} restrictions the type and dtype names it does accept,
 *   for a message naming them
 * @property {boolean} restricted whether any restriction was applied at all,
 *   which is what separates "this dataset has no suitable column" from "this
 *   dataset has no columns"
 * @property {Array<{name: string, title: string}>} unfillableFields the
 *   required column fields of `options.schema` that no column fits, empty
 *   without a schema
 */

/**
 * A column's dtype as the backend spells it: the empty string for a dtype the
 * dataset does not name, which the column table shows as `unknownLabel`.
 */
function rawDtype(column, unknownLabel) {
  const dtype = column.dataType ?? "";
  return unknownLabel && dtype === unknownLabel ? "" : dtype;
}

/**
 * Whether a column fits what a column field declares (`x-dashai-column` in
 * the schema): one of its `allowed_types`, and none of its
 * `non_allowed_dtypes`. The backend applies the same rule in
 * `find_column_problems` (DashAI/back/core/schema_fields/column_field.py).
 * Where the column may be with respect to the scope is not checked here.
 *
 * @param {object} column a dataset column, with `valueType` and `dataType`
 * @param {object} field the field's `x-dashai-column` declaration
 * @param {object} [options]
 * @param {string} [options.unknownLabel] as in `evaluateColumnEligibility`
 * @returns {boolean}
 */
export function columnFitsField(column, field, options = {}) {
  const allowedTypes = field?.allowed_types || [];
  const refused = field?.non_allowed_dtypes || [];
  if (allowedTypes.length > 0 && !allowedTypes.includes(column.valueType)) {
    return false;
  }
  return !refused.includes(rawDtype(column, options.unknownLabel));
}

/**
 * The required column fields of a schema that no column fits.
 *
 * Only the type and dtype count: a field that takes a column outside the
 * scope may still end up with none once the scope is chosen, which its form
 * says then.
 */
function unfillableColumnFields(schema, columns, unknownLabel) {
  return Object.entries(schema?.properties || {})
    .filter(([, property]) => {
      const field = property?.["x-dashai-column"];
      return (
        field !== undefined &&
        field.required !== false &&
        !columns.some((column) =>
          columnFitsField(column, field, { unknownLabel }),
        )
      );
    })
    .map(([name, property]) => ({ name, title: property.title || name }));
}

/**
 * Whether a component is configured with a scope step, where the user
 * selects its columns. A component that declares an exact cardinality of 0
 * takes no scope: the columns it needs are column fields of its parameters.
 *
 * @param {object} metadata the component's metadata
 * @returns {boolean}
 */
export function hasScopeStep(metadata) {
  return metadata?.input_cardinality?.exact !== 0;
}

/**
 * Apply a component's declared column restrictions to a dataset's columns.
 *
 * @param {object} metadata the component's `metadata` from the components API
 * @param {Array<object>} columns dataset columns, each with `dataType` and
 *   `valueType`
 * @param {object} [options]
 * @param {string} [options.unknownLabel] the localized label the column table
 *   shows for a column whose dtype the backend could not name. The backend
 *   spells that case as the empty string in its blacklist, so the two have to
 *   be matched up before comparing.
 * @param {object} [options.schema] the component's schema: its required
 *   column fields are checked against the columns too, into
 *   `unfillableFields`
 * @returns {ColumnEligibility}
 */
export function evaluateColumnEligibility(metadata, columns, options = {}) {
  const { unknownLabel, schema } = options;
  const allowedTypes = metadata?.allowed_types || [];
  const allowedDtypes = metadata?.allowed_dtypes || [];
  const nonAllowedDtypes = metadata?.non_allowed_dtypes || [];
  const cardinality = metadata?.input_cardinality || {};

  const allColumns = Array.isArray(columns) ? columns : [];
  let validColumns = allColumns;

  // An empty list is "no restriction", not "nothing allowed". This is the
  // polarity the stale copy had backwards.
  if (allowedTypes.length > 0) {
    validColumns = validColumns.filter((column) =>
      allowedTypes.includes(column.valueType),
    );
  }
  if (allowedDtypes.length > 0) {
    validColumns = validColumns.filter((column) =>
      allowedDtypes.includes(column.dataType),
    );
  }
  if (nonAllowedDtypes.length > 0) {
    validColumns = validColumns.filter(
      (column) => !nonAllowedDtypes.includes(rawDtype(column, unknownLabel)),
    );
  }

  let shortfall = null;
  if (cardinality.exact !== undefined && cardinality.exact !== null) {
    if (validColumns.length < cardinality.exact) {
      shortfall = {
        kind: "exact",
        required: cardinality.exact,
        available: validColumns.length,
      };
    }
  } else if (cardinality.min !== undefined && cardinality.min !== null) {
    if (validColumns.length < cardinality.min) {
      shortfall = {
        kind: "min",
        required: cardinality.min,
        available: validColumns.length,
      };
    }
  }

  return {
    validColumns,
    shortfall,
    restrictions: [...allowedTypes, ...allowedDtypes],
    restricted:
      allowedTypes.length > 0 ||
      allowedDtypes.length > 0 ||
      nonAllowedDtypes.length > 0,
    unfillableFields: unfillableColumnFields(schema, allColumns, unknownLabel),
  };
}

/**
 * The dtypes a component refuses, for a message that names them.
 *
 * A separate accessor because it is the key that went stale: reading it in one
 * place means a future rename breaks one line rather than silently rendering
 * nothing, which is what happened to the "does not accept" chips in the column
 * dialog for as long as the key had the old name.
 *
 * @param {object} metadata the component's metadata
 * @returns {string[]} the blacklisted dtypes, empty when there are none
 */
export function refusedDtypes(metadata) {
  return metadata?.non_allowed_dtypes || [];
}
