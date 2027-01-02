import {
  Box,
  MenuItem,
  Tooltip,
  IconButton,
  Dialog,
  DialogContent,
  DialogActions,
} from "@mui/material";
import PropTypes from "prop-types";
import { Input } from "../configurableObject/Inputs/InputStyles";
import React, { useState, useRef, useId } from "react";
import { FormSchemaProvider } from "../../contexts/schema";
import {
  formattedModel,
  formattedSubform,
  generateYupSchema,
  getModelFromSubform,
  getParamsFromSubform,
} from "../../utils/schema";
import useModelParents from "../../hooks/useModelParents";
import { Settings } from "@mui/icons-material";
import { useTranslation } from "react-i18next";
import FormSchemaFieldCard from "./FormSchemaFieldCard";
import FormSchema from "./FormSchema";
import FormSchemaLayout from "./FormSchemaLayout";
import useSchema from "../../hooks/useSchema";
import ComponentDownloadControl from "../models/model/ComponentDownloadControl";
import DialogHeader from "./DialogHeader";
import DashButton from "./DashButton";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";
import { resolveLocalizedText } from "../../utils/localize";
import { useTheme } from "@mui/material/styles";

// The select's value for the "nothing" option; never a component name.
const NONE_VALUE = "__none__";

/**
 * Renders a parent-model selector field as a card. The "configure sub-model"
 * icon button lives in the card header and the body contains the model select
 * dropdown.
 *
 * The declared parent is authoritative: it drives both the options request and
 * every value this component writes back. The current selection is read from
 * the field value itself, in either accepted shape, so the component works
 * without a form context.
 *
 * @param {object} props component props
 * @param {string} props.name field name in the parent form, used as the card key
 * @param {string} props.parent schema-declared parent class whose child
 *   components populate the dropdown
 * @param {string} props.label card label
 * @param {object} props.field current field state: `value` plus `onChange`
 * @param {string} [props.description] card description
 * @param {string} [props.errorMessage] validation message shown on the card
 * @param {boolean} [props.nullable] whether "nothing" is offered next to the
 *   components; choosing it writes null
 * @param {string} [props.noneLabel] what null means for the field, as the
 *   backend declares it (`x-none-label`); a generic "Don't specify" without it
 * @returns {JSX.Element} the selector card and its sub-model configuration dialog
 */
function FormSchemaFieldWithParent({
  name,
  parent,
  label,
  field,
  description,
  errorMessage,
  nullable = false,
  noneLabel = undefined,
}) {
  const parentComponent = parent;
  const { models, markDownloaded } = useModelParents({
    parent: parentComponent,
  });
  const { t, i18n } = useTranslation(["common", "configurableObject"]);
  const theme = useTheme();
  const subformTitleId = useId();

  // State for handling the sub-modal
  const [openSubModal, setOpenSubModal] = useState(false);
  const formikRef = useRef(null);

  const selectedModelName = getModelFromSubform(field?.value);
  const isNone = nullable && field?.value === null;

  // Get default values for the sub-model
  const { defaultValues: subModelDefaultValues } = useSchema({
    modelName: selectedModelName,
  });

  const selectedComponent = models?.find(
    (model) => model.name === selectedModelName,
  );
  const hasParameters =
    Object.keys(selectedComponent?.schema?.properties ?? {}).length > 0;
  const selectedDisplayName =
    resolveLocalizedText(selectedComponent?.display_name, i18n) ||
    selectedModelName;

  const handleOnChange = async (event) => {
    if (!parentComponent) {
      return;
    }
    if (nullable && event.target.value === NONE_VALUE) {
      field.onChange(null);
      return;
    }

    const model = models?.find((model) => model.name === event.target.value);
    if (!model?.schema) {
      return;
    }

    const { initialValues } = generateYupSchema(
      await formattedModel(model?.schema),
    );

    field.onChange(
      formattedSubform({
        parent: parentComponent,
        model: model?.name,
        params: initialValues,
      }),
    );
  };

  const handleClick = () => {
    if (selectedModelName) {
      setOpenSubModal(true);
    }
  };

  /**
   * Params to open the sub-model dialog with.
   *
   * `getParamsFromSubform` reads both accepted value shapes: the generated
   * nested form shape (`properties.params.comp.params`) and a canonical flat
   * ref (`{ component, params }`). When the field has no stored params, the
   * selected model's schema defaults are used instead.
   *
   * @returns {object} initial params for the nested configuration form
   */
  const getSubModelInitialValues = () =>
    getParamsFromSubform(field?.value) ?? subModelDefaultValues ?? {};

  /**
   * Persist the sub-model configuration.
   *
   * Builds a canonical subform from the declared parent rather than whatever
   * parent the stored value carries, so a legacy value that names a concrete
   * component as its parent cannot be re-persisted. Both accepted value shapes
   * are replaced by that canonical nested shape, and `onChange` is the only
   * state write: both call sites propagate the complete value to their own
   * state.
   *
   * @param {object} values params collected by the nested configuration form
   * @returns {void}
   */
  const handleSubModelSave = (values) => {
    if (!parentComponent || !selectedModelName) {
      return;
    }
    const updated = formattedSubform({
      parent: parentComponent,
      model: selectedModelName,
      params: values,
    });
    field.onChange(updated);
    setOpenSubModal(false);
  };

  /**
   * Save from the dialog's button, unless the form has errors: they are shown
   * next to their fields, and the dialog stays open on them.
   */
  const handleDialogSave = async () => {
    const formik = formikRef.current;
    if (!formik?.values) {
      handleSubModelSave(getSubModelInitialValues());
      return;
    }
    const errors = await formik.validateForm();
    if (Object.keys(errors).length > 0) return;
    handleSubModelSave(formik.values);
  };

  const configureButton = (
    <Tooltip title={t("common:configureSubmodel")}>
      <span>
        <IconButton
          size="small"
          onClick={handleClick}
          disabled={isNone}
          aria-label={t("common:configureSubmodel")}
        >
          <Settings fontSize="small" />
        </IconButton>
      </span>
    </Tooltip>
  );

  return (
    <>
      <FormSchemaFieldCard
        label={label}
        paramKey={name}
        description={description}
        errorMessage={errorMessage}
        headerRight={hasParameters ? configureButton : null}
      >
        <Input
          select
          value={isNone ? NONE_VALUE : (selectedModelName ?? "")}
          onChange={handleOnChange}
          size="small"
          sx={{ width: "100%" }}
        >
          {nullable && (
            <MenuItem value={NONE_VALUE}>
              {noneLabel ?? t("configurableObject:noValue")}
            </MenuItem>
          )}
          {models?.map((model) => (
            <MenuItem key={model.name} value={model.name}>
              {model.display_name || model.name}
            </MenuItem>
          ))}
        </Input>
        {selectedComponent?.metadata?.requires_download && (
          <Box sx={{ mt: 1 }}>
            <ComponentDownloadControl
              component={selectedComponent}
              onStatusChange={(isDownloaded) =>
                markDownloaded(selectedComponent.name, isDownloaded)
              }
            />
          </Box>
        )}
      </FormSchemaFieldCard>

      <Dialog
        open={openSubModal}
        onClose={() => setOpenSubModal(false)}
        maxWidth="sm"
        fullWidth
        aria-labelledby={subformTitleId}
        slotProps={{
          paper: {
            sx: [dialogSurfaceSx(theme), { maxHeight: "80vh", zIndex: 1400 }],
          },
          backdrop: { sx: { zIndex: 1399 } },
        }}
      >
        <DialogHeader
          id={subformTitleId}
          title={selectedDisplayName}
          icon={
            <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
              <Settings sx={{ fontSize: 20 }} />
            </Box>
          }
          onClose={() => setOpenSubModal(false)}
        />
        <FormSchemaProvider key={`subform-provider-${selectedModelName}`}>
          <DialogContent sx={{ minHeight: 200, px: 6, pb: 5 }}>
            {selectedModelName && (
              <FormSchemaLayout>
                <FormSchema
                  model={selectedModelName}
                  initialValues={getSubModelInitialValues()}
                  onFormSubmit={handleSubModelSave}
                  autoSave={false}
                  onCancel={() => setOpenSubModal(false)}
                  formSubmitRef={formikRef}
                  hideButtons={true}
                />
              </FormSchemaLayout>
            )}
          </DialogContent>
        </FormSchemaProvider>
        <DialogActions
          sx={{
            gap: 2,
            px: 6,
            py: 3.5,
            bgcolor: "background.box",
            borderTop: `1px solid ${theme.palette.ui.border}`,
            "& > :not(style) ~ :not(style)": { ml: 0 },
          }}
        >
          <DashButton tone="secondary" onClick={() => setOpenSubModal(false)}>
            {t("common:cancel")}
          </DashButton>
          <DashButton tone="primary" onClick={handleDialogSave}>
            {t("common:save")}
          </DashButton>
        </DialogActions>
      </Dialog>
    </>
  );
}

FormSchemaFieldWithParent.propTypes = {
  name: PropTypes.string.isRequired,
  parent: PropTypes.string.isRequired,
  label: PropTypes.string.isRequired,
  field: PropTypes.shape({
    value: PropTypes.any,
    onChange: PropTypes.func.isRequired,
    error: PropTypes.any,
  }).isRequired,
  description: PropTypes.string,
  errorMessage: PropTypes.string,
  nullable: PropTypes.bool,
  noneLabel: PropTypes.string,
};

export default FormSchemaFieldWithParent;
