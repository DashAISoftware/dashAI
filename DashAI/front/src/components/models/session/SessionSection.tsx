import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import SubtitleMark from "../../shared/logo/SubtitleMark";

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
        <SubtitleMark />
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
