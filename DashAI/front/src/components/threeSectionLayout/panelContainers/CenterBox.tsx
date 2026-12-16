import type { ReactNode } from "react";
import { Box } from "@mui/material";

interface CenterBoxProps {
  children?: ReactNode;
}

export default function CenterBox({ children }: CenterBoxProps) {
  return (
    <Box
      width="100%"
      height="100%"
      sx={{
        overflow: "auto",
        scrollbarGutter: "stable",
      }}
    >
      {children}
    </Box>
  );
}
