import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import SubtitleMark from "../shared/logo/SubtitleMark";

interface SectionHeaderProps {
  label: string;
  count?: number;
  tone?: string;
  actions?: ReactNode;
  onClick?: () => void;
  expanded?: boolean;
}

export default function SectionHeader({
  label,
  count,
  tone,
  actions,
  onClick,
  expanded,
}: SectionHeaderProps) {
  const theme = useTheme();
  const clickable = Boolean(onClick);

  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 2,
        minHeight: 36,
        pl: 4,
        pr: 2,
        flexShrink: 0,
      }}
    >
      <Box
        component={clickable ? "button" : "div"}
        type={clickable ? "button" : undefined}
        onClick={onClick}
        aria-expanded={clickable ? expanded : undefined}
        sx={{
          flex: 1,
          minWidth: 0,
          display: "flex",
          alignItems: "center",
          gap: 2,
          p: 0,
          border: "none",
          background: "none",
          color: "inherit",
          font: "inherit",
          textAlign: "left",
          cursor: clickable ? "pointer" : "default",
          "&:focus-visible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 2,
            borderRadius: `${theme.layout.radius.control}px`,
          },
        }}
      >
        <SubtitleMark color={tone} />
        <Typography
          variant="sectionLabel"
          component="span"
          color="text.secondary"
          noWrap
          sx={{ minWidth: 0 }}
        >
          {label}
        </Typography>
        {count !== undefined && (
          <Typography
            component="span"
            sx={{
              ml: "auto",
              fontFamily: '"Geist Mono", monospace',
              fontSize: 11,
              fontWeight: 500,
              color: "text.secondary",
            }}
          >
            {count}
          </Typography>
        )}
      </Box>
      {actions && (
        <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
          {actions}
        </Box>
      )}
    </Box>
  );
}
