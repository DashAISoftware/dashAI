import { Box, type BoxProps } from "@mui/material";

export default function ModuleContainer({ children, ...props }: BoxProps) {
  return (
    <Box
      sx={{ height: "100dvh" }}
      width="100%"
      display="flex"
      data-container="datasets"
      {...props}
    >
      {children}
    </Box>
  );
}
