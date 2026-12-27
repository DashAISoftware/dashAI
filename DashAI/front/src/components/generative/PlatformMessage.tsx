import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import LoadingMark from "../shared/logo/LoadingMark";

interface PlatformMessageProps {
  children: ReactNode;
}

export default function PlatformMessage({ children }: PlatformMessageProps) {
  const theme = useTheme();
  return (
    <Box
      role="status"
      aria-live="polite"
      aria-atomic="true"
      sx={{
        display: "flex",
        alignItems: "flex-start",
        gap: 2.5,
        width: "fit-content",
        maxWidth: "80%",
        px: 3.5,
        py: 2.5,
        bgcolor: "background.box",
        border: `1px solid ${alpha(theme.palette.primary.main, 0.35)}`,
        borderRadius: `${theme.layout.radius.surface}px`,
      }}
    >
      <Box sx={{ pt: 0.75, flexShrink: 0 }}>
        <LoadingMark width={16} />
      </Box>
      <Box sx={{ minWidth: 0 }}>
        <Typography
          variant="subtitle2"
          sx={{ fontWeight: 600, color: "primary.main", mb: 0.25 }}
        >
          dashAI
        </Typography>
        {children}
      </Box>
    </Box>
  );
}
