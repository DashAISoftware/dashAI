import React, { useRef, useState } from "react";
import { Paper, Typography, Tooltip } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { cardSurfaceSx } from "../../../styles/surfaces";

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
        ...cardSurfaceSx(theme),
        width: "200px",
        overflow: "hidden",
      }}
    >
      <Tooltip title={isTruncated ? String(value) : ""} placement="top">
        <Typography
          component="p"
          variant="h2"
          ref={textRef}
          fontWeight={700}
          onMouseEnter={handleMouseEnter}
          sx={{
            fontFamily: "fontFamilyMono",
            color: theme.palette.text.primary,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {value}
        </Typography>
      </Tooltip>
      <Typography variant="body2" sx={{ mt: 0.5, color: "text.secondary" }}>
        {label}
      </Typography>
    </Paper>
  );
};
