import type { ReactNode } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useSheetLayout } from "../../layout/sheetLayout";

interface CenterBoxProps {
  children?: ReactNode;
}

export default function CenterBox({ children }: CenterBoxProps) {
  const theme = useTheme();
  const sheets = useSheetLayout();

  return (
    <Box
      width="100%"
      height="100%"
      sx={{
        border: sheets ? "none" : `0.1px solid ${theme.palette.divider}`,
        borderTop: "none",
        overflow: "auto",
        scrollbarGutter: "stable",
      }}
      p={sheets ? 0 : 2}
    >
      {children}
    </Box>
  );
}
