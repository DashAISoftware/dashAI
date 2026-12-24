import { Box } from "@mui/material";
import PropTypes from "prop-types";
import React from "react";

function FormInputWrapper({ children }) {
  return <Box width="100%">{children}</Box>;
}

FormInputWrapper.propTypes = {
  children: PropTypes.node.isRequired,
};

export default FormInputWrapper;
