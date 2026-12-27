import { forwardRef } from "react";
import { TextField } from "@mui/material";
import { styled } from "@mui/material/styles";

const StyledInput = styled(TextField)(() => ({
  width: "100%",
  ".MuiFormHelperText-root": {
    margin: "2px 0 0",
  },
}));

export const Input = forwardRef(function Input(props, ref) {
  return <StyledInput ref={ref} size="small" {...props} />;
});
