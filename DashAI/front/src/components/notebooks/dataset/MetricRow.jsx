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
      <Typography
        variant="subtitle2"
        sx={{ color: theme.palette.text.secondary }}
      >
        {label}
      </Typography>
      <Typography
        variant="subtitle2"
        sx={{
          fontWeight: 600,
          fontFamily: "fontFamilyMono",
        }}
      >
        {value}
      </Typography>
    </Box>
  );
};
