import i18n from "i18next";
import * as Yup from "yup";

export const fieldName = (params) =>
  params?.label || i18n.t("configurableObject:validation.thisField");

export const withTitle = (validator, title) =>
  typeof title === "string" && title ? validator.label(title) : validator;

const isEmpty = (value) =>
  value === undefined ||
  value === null ||
  value === "" ||
  (typeof value === "number" && Number.isNaN(value));

const required = (params) =>
  i18n.t("configurableObject:validation.required", {
    field: fieldName(params),
  });

const notType = (params) => {
  if (isEmpty(params.originalValue)) return required(params);
  if (params.type === "number") {
    return i18n.t("configurableObject:validation.mustBeNumber", {
      field: fieldName(params),
    });
  }
  return i18n.t("configurableObject:validation.wrongType", {
    field: fieldName(params),
  });
};

Yup.setLocale({
  mixed: {
    required,
    notType,
    oneOf: (params) =>
      i18n.t("configurableObject:validation.oneOf", {
        field: fieldName(params),
        values: params.values,
      }),
  },
  number: {
    min: (params) =>
      i18n.t("configurableObject:validation.min", {
        field: fieldName(params),
        min: params.min,
      }),
    max: (params) =>
      i18n.t("configurableObject:validation.max", {
        field: fieldName(params),
        max: params.max,
      }),
    integer: (params) =>
      i18n.t("configurableObject:validation.integer", {
        field: fieldName(params),
      }),
  },
  array: {
    min: (params) =>
      i18n.t("configurableObject:validation.tooFewValues", {
        field: fieldName(params),
        min: params.min,
      }),
    max: (params) =>
      i18n.t("configurableObject:validation.tooManyValues", {
        field: fieldName(params),
        max: params.max,
      }),
  },
});
