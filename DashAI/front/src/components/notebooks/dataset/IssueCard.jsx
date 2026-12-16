import React from "react";
import { Box, Typography, useTheme } from "@mui/material";
import { alpha } from "@mui/material/styles";

const IssueCard = ({ title, count, items, severity = "info" }) => {
  const theme = useTheme();
  const palette = theme.palette[severity] || theme.palette.info;

  return (
    <Box
      sx={{
        px: 3.5,
        py: 3,
        border: `1px solid ${alpha(palette.main, 0.35)}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        bgcolor: alpha(
          palette.main,
          theme.palette.mode === "dark" ? 0.08 : 0.04,
        ),
        color: palette.main,
        display: "flex",
        flexDirection: "column",
        gap: 1,
      }}
    >
      {/* Header */}
      <Box
        display="flex"
        alignItems="center"
        justifyContent="space-between"
        mb={1}
      >
        <Typography variant="body2" fontWeight={500}>
          {title}
        </Typography>
        <Box
          component="span"
          sx={{
            minWidth: 24,
            height: 20,
            px: 1.5,
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: `${theme.layout.radius.pill}px`,
            bgcolor: alpha(palette.main, 0.14),
            fontFamily: "fontFamilyMono",
            fontSize: "code.fontSize",
            fontWeight: 600,
          }}
        >
          {count}
        </Box>
      </Box>

      {/* Items */}
      {items.length > 0 && (
        <Typography variant="caption">
          {items.slice(0, 3).join(", ")}
          {items.length > 3 && ` +${items.length - 3}`}
        </Typography>
      )}
    </Box>
  );
};

export default IssueCard;
