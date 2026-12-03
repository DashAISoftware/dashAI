import type { ComponentType, ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";

interface RightBarHeaderProps {
  title: string;
  Icon?: ComponentType<SvgIconProps>;
  actions?: ReactNode;
}

export default function RightBarHeader({
  title,
  Icon,
  actions,
}: RightBarHeaderProps) {
  const theme = useTheme();
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 2,
        px: 4.5,
        py: 4,
        minHeight: 56,
        flexShrink: 0,
        borderBottom: `1px solid ${theme.palette.divider}`,
      }}
    >
      {Icon && <Icon sx={{ fontSize: 19, color: "text.secondary" }} />}
      <Typography
        component="h2"
        noWrap
        title={title}
        sx={{ fontSize: 15, fontWeight: 600, flex: 1, minWidth: 0 }}
      >
        {title}
      </Typography>
      {actions}
    </Box>
  );
}
