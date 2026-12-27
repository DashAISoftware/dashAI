import type { ReactNode } from "react";
import { Box } from "@mui/material";
import AppRail from "./AppRail";

interface AppShellProps {
  children: ReactNode;
}

export default function AppShell({ children }: AppShellProps) {
  return (
    <Box
      sx={{
        display: "flex",
        height: "100dvh",
        overflow: "hidden",
        bgcolor: "background.default",
      }}
    >
      <AppRail />
      <Box
        component="main"
        sx={{
          flex: 1,
          minWidth: 0,
          height: "100%",
          overflow: "auto",
          position: "relative",
        }}
      >
        {children}
      </Box>
    </Box>
  );
}
