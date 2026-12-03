import React from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";

export const MetricRow = ({ label, value }) => {
  const theme = useTheme();

  return (
    <Box
      display="flex"
      justifyContent="space-between"
      gap={2}
      sx={{ py: 0.75, borderBottom: `1px dashed ${theme.palette.divider}` }}
    >
      <Typography sx={{ fontSize: 12.5, color: theme.palette.text.secondary }}>
        {label}
      </Typography>
      <Typography
        sx={{
          fontSize: 12.5,
          fontWeight: 600,
          fontFamily: '"Geist Mono", monospace',
        }}
      >
        {value}
      </Typography>
    </Box>
  );
};
