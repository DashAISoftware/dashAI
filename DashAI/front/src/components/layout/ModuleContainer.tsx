import { Box, type BoxProps } from "@mui/material";
import { SheetLayoutContext } from "./sheetLayout";

interface ModuleContainerProps extends BoxProps {
  sheets?: boolean;
}

export default function ModuleContainer({
  children,
  sheets = false,
  ...props
}: ModuleContainerProps) {
  return (
    <SheetLayoutContext.Provider value={sheets}>
      <Box
        sx={{
          height: "100dvh",
          position: "relative",
          ...(sheets && {
            p: 3,
            bgcolor: "background.box",
          }),
        }}
        width="100%"
        display="flex"
        data-container="datasets"
        {...props}
      >
        {children}
      </Box>
    </SheetLayoutContext.Provider>
  );
}
