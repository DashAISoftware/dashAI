import { Box, type SxProps, type Theme } from "@mui/material";
import { LOGO_LINE } from "./logoShapes";
import { STACK_HEIGHT, STACK_PITCHES } from "./stackShape";

interface LogoStackProps {
  width: number;
  color: string;
  opacities?: number[];
  sx?: SxProps<Theme>;
}

export default function LogoStack({
  width,
  color,
  opacities,
  sx,
}: LogoStackProps) {
  return (
    <Box
      component="svg"
      viewBox={`0 0 ${LOGO_LINE.width} ${STACK_HEIGHT}`}
      aria-hidden
      focusable="false"
      sx={[
        {
          display: "block",
          flexShrink: 0,
          width,
          height: (width * STACK_HEIGHT) / LOGO_LINE.width,
          color,
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {STACK_PITCHES.map((pitch, index) => (
        <path
          key={pitch}
          fill="currentColor"
          fillOpacity={opacities?.[index]}
          d={LOGO_LINE.path}
          transform={pitch ? `translate(0 ${pitch})` : undefined}
        />
      ))}
    </Box>
  );
}
