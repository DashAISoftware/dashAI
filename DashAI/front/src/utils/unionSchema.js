/**
 * Reading a field whose schema is an `anyOf`: a value that may take more than
 * one shape, or none.
 *
 * The backend declares everything the form shows about such a field: the name
 * of each branch (`title`), the name of each option of an enum branch
 * (`enumNames`) and what null means for it (`x-none-label`). These helpers only
 * read those declarations, so the controls never have to invent a word such as
 * "Int" or "Float" for a branch, nor decide what an empty value means.
 */

/** What null means for a field, as `none_type(..., none_label=)` declares it. */
export const NONE_LABEL_KEY = "x-none-label";

export const isNullBranch = (branch) => branch?.type === "null";

/** The branches that hold a value, in declared order. */
export const valueBranches = (schema) =>
  Array.isArray(schema?.anyOf)
    ? schema.anyOf.filter((branch) => !isNullBranch(branch))
    : [];

/** Whether the field admits null. */
export const admitsNull = (schema) =>
  Array.isArray(schema?.anyOf) && schema.anyOf.some(isNullBranch);

/**
 * What to call the "nothing" option of a field.
 *
 * @param {object} schema the field's schema
 * @param {function} t i18next translation function
 * @returns {string} the declared label, or the generic "Don't specify"
 */
export const noneLabel = (schema, t) =>
  schema?.[NONE_LABEL_KEY] ?? t("configurableObject:noValue");

/**
 * Whether a value has the JavaScript type of a branch.
 *
 * Loose on numbers on purpose: 1.5 typed into a whole-number branch still
 * belongs to it, so the user sees that branch's error instead of the control
 * jumping to another branch under their cursor.
 */
export const branchHoldsType = (branch, value) => {
  if (value === null || value === undefined) return false;
  if (branch?.const !== undefined) return value === branch.const;
  if (Array.isArray(branch?.enum)) return branch.enum.includes(value);
  switch (branch?.type) {
    case "integer":
    case "number":
      return typeof value === "number";
    case "string":
      return typeof value === "string";
    case "boolean":
      return typeof value === "boolean";
    case "array":
      return Array.isArray(value);
    case "object":
      return typeof value === "object" && !Array.isArray(value);
    default:
      return false;
  }
};

/** Stricter than `branchHoldsType`: an integer branch takes whole numbers. */
const branchFits = (branch, value) =>
  branch?.type === "integer"
    ? Number.isInteger(value)
    : branchHoldsType(branch, value);

/**
 * The choices a union offers, as the backend declares them.
 *
 * One choice per option of an enum branch, named by its `enumNames`; one per
 * other branch, named by its `title` and edited with that branch's own input;
 * and "none", named by `x-none-label`, when the field admits null. A branch
 * that admits a single value (`literal_field`) is one option, named by its
 * `title`; a boolean branch is two, one per value.
 *
 * A field that is a value or nothing has a single typed branch, which the
 * backend does not name: it is offered as "Set a value".
 *
 * @param {object} schema the field's schema
 * @param {function} t i18next translation function
 * @returns {Array<object>} choices with `key`, `label`, `kind` ("option",
 *   "branch" or "none"), and `value` (options) or `branch` (branches)
 */
export const unionChoices = (schema, t) => {
  const choices = [];
  const single = valueBranches(schema).length === 1;
  (schema?.anyOf ?? []).forEach((branch, index) => {
    if (isNullBranch(branch)) return;
    if (Array.isArray(branch.enum)) {
      branch.enum.forEach((option, optionIndex) => {
        choices.push({
          key: `option:${index}:${optionIndex}`,
          kind: "option",
          value: option,
          label: branch.enumNames?.[optionIndex] ?? String(option),
        });
      });
    } else if (branch.const !== undefined) {
      choices.push({
        key: `option:${index}:0`,
        kind: "option",
        value: branch.const,
        label: branch.title ?? String(branch.const),
      });
    } else if (branch.type === "boolean") {
      [true, false].forEach((option) => {
        choices.push({
          key: `option:${index}:${option}`,
          kind: "option",
          value: option,
          label: branch.title
            ? `${branch.title}: ${t(option ? "common:yes" : "common:no")}`
            : t(
                option
                  ? "configurableObject:optionTrue"
                  : "configurableObject:optionFalse",
              ),
        });
      });
    } else {
      choices.push({
        key: `branch:${index}`,
        kind: "branch",
        branch,
        // A branch the backend did not name (a plugin's, say) falls back to
        // its type, which is still better than an empty radio.
        label:
          branch.title ??
          (single
            ? t("configurableObject:setValue")
            : t(`common:fieldType.${branch.type}`, {
                defaultValue: branch.type,
              })),
      });
    }
  });
  if (admitsNull(schema)) {
    choices.push({
      key: "none",
      kind: "none",
      value: null,
      label: noneLabel(schema, t),
    });
  }
  return choices;
};

/**
 * Which choice a value stands for.
 *
 * Without a pick, a whole number belongs to the whole-number branch wherever
 * the union declares it: 10 also fits a decimal branch, but a saved count that
 * came back as "a fraction" would be read as something else.
 *
 * @param {Array<object>} choices output of `unionChoices`
 * @param {*} value the field's value
 * @param {string|null} preferredKey the choice the user picked last, kept
 *   while the value still has its type (or is empty: a cleared input stays on
 *   the branch it was cleared in)
 * @returns {string|null} the key of the choice, or null if none matches
 */
export const choiceForValue = (choices, value, preferredKey = null) => {
  const preferred = choices.find((choice) => choice.key === preferredKey);
  const empty = value === null || value === undefined || value === "";

  if (preferred?.kind === "branch") {
    if (empty || branchHoldsType(preferred.branch, value)) return preferred.key;
  }
  if (empty) {
    return choices.find((choice) => choice.kind === "none")?.key ?? null;
  }
  const option = choices.find(
    (choice) => choice.kind === "option" && choice.value === value,
  );
  if (option) return option.key;
  const branches = choices.filter((choice) => choice.kind === "branch");
  return (
    branches.find(
      (choice) =>
        choice.branch.type === "integer" && branchFits(choice.branch, value),
    )?.key ??
    branches.find((choice) => branchFits(choice.branch, value))?.key ??
    branches.find((choice) => branchHoldsType(choice.branch, value))?.key ??
    null
  );
};

/**
 * The value a branch starts with when the user switches to it.
 *
 * What they typed there before, else the field's default when that is the
 * branch the default belongs to, else nothing: no number is invented for them,
 * and a default of 2 components does not turn up as a fraction of 2.
 *
 * @param {Array<object>} choices output of `unionChoices`
 * @param {object} choice the branch choice picked
 * @param {*} remembered what was typed under it before, if anything
 * @param {*} placeholder the field's default
 * @returns {*} the value to store
 */
export const startingValue = (choices, choice, remembered, placeholder) => {
  if (remembered !== undefined && remembered !== null) return remembered;
  if (
    placeholder !== null &&
    placeholder !== undefined &&
    choiceForValue(choices, placeholder) === choice.key
  ) {
    return placeholder;
  }
  // A list is edited row by row, so it starts as one with no rows.
  return choice.branch.type === "array" ? [] : null;
};

/**
 * The name a value has in a schema, for showing it read-only.
 *
 * Looks up enum options at the top level and inside every `anyOf` branch, so
 * a parameter saved as "mle" reads "Guessed from the data (Minka's MLE)"
 * wherever it is shown.
 *
 * @returns {string|undefined} the declared name, or undefined if none
 */
export const optionName = (schema, value) => {
  const holders = [schema, ...(schema?.anyOf ?? [])];
  for (const holder of holders) {
    if (holder?.const !== undefined && holder.const === value) {
      return holder.title;
    }
    if (!Array.isArray(holder?.enum) || !Array.isArray(holder?.enumNames)) {
      continue;
    }
    const index = holder.enum.indexOf(value);
    if (index !== -1 && holder.enumNames[index] !== undefined) {
      return holder.enumNames[index];
    }
  }
  return undefined;
};
