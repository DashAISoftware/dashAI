import type { ReactNode } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";

interface InlineCodeProps {
  children?: ReactNode;
}

export function InlineCode({ children }: InlineCodeProps) {
  const theme = useTheme();
  return (
    <Box
      component="code"
      sx={{
        px: 1,
        py: 0.25,
        borderRadius: "5px",
        fontFamily: "fontFamilyMono",
        fontSize: "0.85em",
        bgcolor: "background.box",
        border: `1px solid ${theme.palette.divider}`,
        overflowWrap: "anywhere",
      }}
    >
      {children}
    </Box>
  );
}
