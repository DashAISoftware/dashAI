import type { ReactNode } from "react";
import { Typography, type SxProps, type Theme } from "@mui/material";
import LogoLine from "./LogoLine";

export type ModuleAccent = "amber" | "teal" | "purple" | "coral";

interface ModuleTitleProps {
  accent: ModuleAccent;
  children: ReactNode;
  sx?: SxProps<Theme>;
}

export default function ModuleTitle({
  accent,
  children,
  sx,
}: ModuleTitleProps) {
  return (
    <Typography
      component="h1"
      sx={[
        {
          display: "flex",
          alignItems: "center",
          gap: 2.5,
          fontSize: 24,
          fontWeight: 700,
          letterSpacing: "-0.01em",
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      <LogoLine width={14} color={`accent.${accent}`} />
      {children}
    </Typography>
  );
}
