import type { ComponentType, ReactNode } from "react";
import { Box, Typography, type SxProps, type Theme } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";

interface CalloutProps {
  tone: string;
  Icon: ComponentType<SvgIconProps>;
  title: ReactNode;
  children?: ReactNode;
  dataTour?: string;
  action?: ReactNode;
  sx?: SxProps<Theme>;
}

export default function Callout({
  tone,
  Icon,
  title,
  children,
  dataTour,
  action,
  sx,
}: CalloutProps) {
  const theme = useTheme();
  return (
    <Box
      role="status"
      data-tour={dataTour}
      sx={[
        {
          display: "flex",
          alignItems: "flex-start",
          gap: 3,
          px: 4,
          py: 3.5,
          borderRadius: `${theme.layout.radius.surface}px`,
          bgcolor: alpha(tone, theme.palette.mode === "dark" ? 0.12 : 0.07),
          border: `1px solid ${alpha(tone, 0.35)}`,
        },
        ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
      ]}
    >
      <Icon sx={{ fontSize: 20, color: tone, mt: 0.25, flexShrink: 0 }} />
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
          {title}
        </Typography>
        {children}
      </Box>
      {action && <Box sx={{ flexShrink: 0, mt: -1, mr: -1.5 }}>{action}</Box>}
    </Box>
  );
}
