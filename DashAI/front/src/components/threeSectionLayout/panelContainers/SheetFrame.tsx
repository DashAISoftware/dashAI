import type { ReactNode } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";

interface SheetFrameProps {
  side: "left" | "center" | "right";
  children: ReactNode;
}

export default function SheetFrame({ side, children }: SheetFrameProps) {
  const theme = useTheme();
  return (
    <Box
      sx={{
        height: "100%",
        minWidth: 0,
        pl: side === "left" ? 0 : 1.5,
        pr: side === "right" ? 0 : 1.5,
      }}
    >
      <Box
        sx={{
          height: "100%",
          minWidth: 0,
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          bgcolor: "background.paper",
          border: `1px solid ${theme.palette.ui.borderMed}`,
          borderRadius: `${theme.layout.radius.sheet}px`,
        }}
      >
        {children}
      </Box>
    </Box>
  );
}
