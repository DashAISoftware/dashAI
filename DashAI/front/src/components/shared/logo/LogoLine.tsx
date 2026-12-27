import { Box, type SxProps, type Theme } from "@mui/material";
import { LOGO_LINE } from "./logoShapes";

export interface LogoLineProps {
  width?: number;
  color?: string;
  opacity?: number;
  inline?: boolean;
  sx?: SxProps<Theme>;
}

export default function LogoLine({
  width = 14,
  color = "primary.main",
  opacity,
  inline = false,
  sx,
}: LogoLineProps) {
  return (
    <Box
      component="svg"
      viewBox={`0 0 ${LOGO_LINE.width} ${LOGO_LINE.height}`}
      aria-hidden
      focusable="false"
      sx={[
        {
          display: inline ? "inline-block" : "block",
          flexShrink: 0,
          width,
          height: (width * LOGO_LINE.height) / LOGO_LINE.width,
          color,
          opacity,
          verticalAlign: inline ? "baseline" : undefined,
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      <path fill="currentColor" d={LOGO_LINE.path} />
    </Box>
  );
}
