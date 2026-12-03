import React, { useRef, useState } from "react";
import { Paper, Typography, Tooltip } from "@mui/material";
import { useTheme } from "@mui/material/styles";

export const StatBox = ({ label, value }) => {
  const theme = useTheme();
  const textRef = useRef(null);
  const [isTruncated, setIsTruncated] = useState(false);

  const handleMouseEnter = () => {
    if (textRef.current) {
      setIsTruncated(textRef.current.scrollWidth > textRef.current.clientWidth);
    }
  };

  return (
    <Paper
      elevation={0}
      sx={{
        px: 3.5,
        py: 3,
        textAlign: "left",
        borderRadius: `${theme.layout.radius.surface}px`,
        bgcolor: theme.palette.background.box,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        backgroundImage: "none",
        width: "200px",
        overflow: "hidden",
      }}
    >
      <Tooltip title={isTruncated ? String(value) : ""} placement="top">
        <Typography
          ref={textRef}
          fontWeight={700}
          onMouseEnter={handleMouseEnter}
          sx={{
            fontSize: 20,
            fontFamily: '"Geist Mono", monospace',
            color: theme.palette.text.primary,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {value}
        </Typography>
      </Tooltip>
      <Typography sx={{ mt: 0.5, fontSize: 12, color: "text.secondary" }}>
        {label}
      </Typography>
    </Paper>
  );
};
