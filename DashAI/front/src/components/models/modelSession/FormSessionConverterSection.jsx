import React, { useMemo, useState } from "react";
import PropTypes from "prop-types";
import { Box } from "@mui/material";
import ScopeStepSessionConverter from "./ScopeStepSessionConverter";
import { tableSourcePropType } from "../../../utils/tableSource";
import ParameterStepConverter from "../../notebooks/converterCreation/ParameterStepConverter";

/**
 * "Add a converter" form for the session wizard's preprocessing step,
 * mirroring the notebook's FormConverterSection (same two-step scope/params
 * flow, same ParameterStepConverter for the second step). A session
 * converter is never fit immediately: saving here only appends
 * `{converter, params, scope}` to the session's local `preprocessing` list.
 * What the step produces is estimated by the backend afterwards (see
 * usePreprocessingStructure), and the actual fit happens once, when the
 * session is created (see the backend's PreprocessingJob).
 *
 * The form starts from the session's own defaults, which the backend sends
 * as `metadata.session_params`: a session fits on the training rows only, so
 * an encoder there treats a category it did not see, while its schema stays
 * strict for the notebook.
 */
export default function FormSessionConverterSection({
  step,
  setStep,
  handleClose,
  tool,
  newExp,
  setNewExp,
  finalState,
  stepDisplayNames,
  tableSource,
  hideButtons = false,
}) {
  const [scope, setScope] = useState([]);
  const sessionParams = useMemo(
    () => tool.metadata?.session_params || {},
    [tool.metadata?.session_params],
  );

  const handleSaveConverter = async (params) => {
    const newStep = {
      converter: tool.name,
      params: params || {},
      scope,
    };
    setNewExp({
      ...newExp,
      preprocessing: [...(newExp.preprocessing || []), newStep],
    });
    handleClose();
  };

  return (
    <Box
      sx={{
        overflow: "visible",
        display: "flex",
        flexDirection: "column",
        flex: 1,
        maxHeight: "100%",
        minHeight: 0,
      }}
    >
      {step === 0 && (
        <ScopeStepSessionConverter
          tool={tool}
          finalState={finalState}
          stepDisplayNames={stepDisplayNames}
          tableSource={tableSource}
          scope={scope}
          setScope={setScope}
          nextStep={
            Object.values(tool.schema.properties).length > 0
              ? () => setStep((s) => s + 1)
              : () => handleSaveConverter({})
          }
        />
      )}

      {step === 1 && (
        <ParameterStepConverter
          converter={tool.name}
          tool={tool}
          selectedColumns={scope}
          initialParams={sessionParams}
          handleSaveConverter={handleSaveConverter}
          setStep={setStep}
          hideButtons={hideButtons}
          warnAboutLeakage={false}
        />
      )}
    </Box>
  );
}

FormSessionConverterSection.propTypes = {
  step: PropTypes.number.isRequired,
  setStep: PropTypes.func.isRequired,
  handleClose: PropTypes.func.isRequired,
  tool: PropTypes.object.isRequired,
  newExp: PropTypes.object.isRequired,
  setNewExp: PropTypes.func.isRequired,
  // The estimated dataset state at the end of the chain, where the new
  // converter will be appended.
  finalState: PropTypes.array.isRequired,
  stepDisplayNames: PropTypes.arrayOf(PropTypes.string).isRequired,
  tableSource: tableSourcePropType,
  hideButtons: PropTypes.bool,
};
