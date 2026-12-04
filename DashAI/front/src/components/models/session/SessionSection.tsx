import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";

interface SessionSectionProps {
  label: string;
  count?: number;
  actions?: ReactNode;
  children: ReactNode;
  dataTour?: string;
}

export default function SessionSection({
  label,
  count,
  actions,
  children,
  dataTour,
}: SessionSectionProps) {
  const theme = useTheme();
  return (
    <Box component="section" data-tour={dataTour} sx={{ minWidth: 0 }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 2,
          minHeight: 34,
          mb: 2,
        }}
      >
        <Box
          aria-hidden
          sx={{
            width: 14,
            height: 4,
            flexShrink: 0,
            borderRadius: "1px",
            bgcolor: "primary.main",
            transform: `skewY(${theme.layout.dash.slope})`,
          }}
        />
        <Typography
          variant="sectionLabel"
          component="h2"
          color="text.secondary"
          noWrap
        >
          {label}
        </Typography>
        {count !== undefined && (
          <Typography
            component="span"
            sx={{
              fontFamily: '"Geist Mono", monospace',
              fontSize: 11,
              fontWeight: 500,
              color: "text.secondary",
            }}
          >
            {count}
          </Typography>
        )}
        {actions && (
          <Box
            sx={{
              ml: "auto",
              display: "flex",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 2,
            }}
          >
            {actions}
          </Box>
        )}
      </Box>
      {children}
    </Box>
  );
}
