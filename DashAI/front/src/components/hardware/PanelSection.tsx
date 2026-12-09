import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";

const MONO = '"Geist Mono", monospace';

export default function PanelSection({
  title,
  meta,
  children,
}: {
  title: ReactNode;
  meta?: ReactNode;
  children: ReactNode;
}) {
  const theme = useTheme();
  return (
    <Box
      component="section"
      sx={{ px: 4, py: 3, borderTop: `1px solid ${theme.palette.divider}` }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "baseline",
          justifyContent: "space-between",
          gap: 2,
          mb: 0.5,
        }}
      >
        <Typography
          variant="sectionLabel"
          component="h3"
          color="text.secondary"
          sx={{ m: 0 }}
        >
          {title}
        </Typography>
        {meta && (
          <Typography
            component="span"
            sx={{ fontFamily: MONO, fontSize: 11.5, color: "text.secondary" }}
          >
            {meta}
          </Typography>
        )}
      </Box>
      {children}
    </Box>
  );
}
