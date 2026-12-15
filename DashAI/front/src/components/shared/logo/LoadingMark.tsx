import { Box, type SxProps, type Theme } from "@mui/material";
import { keyframes } from "@mui/material/styles";
import { LOGO_LINE } from "./logoShapes";

const PITCHES = [0, 88.11, 176.25];
const HEIGHT = PITCHES[PITCHES.length - 1] + LOGO_LINE.height;

const lit = keyframes`
  0%, 60%, 100% { fill-opacity: 0.25; }
  20% { fill-opacity: 1; }
`;

interface LoadingMarkProps {
  width?: number;
  color?: string;
  sx?: SxProps<Theme>;
}

export default function LoadingMark({
  width = 20,
  color = "primary.main",
  sx,
}: LoadingMarkProps) {
  return (
    <Box
      component="svg"
      viewBox={`0 0 ${LOGO_LINE.width} ${HEIGHT}`}
      aria-hidden
      focusable="false"
      sx={[
        {
          display: "block",
          flexShrink: 0,
          width,
          height: (width * HEIGHT) / LOGO_LINE.width,
          color,
          "& path": {
            fillOpacity: 0.25,
            animation: `${lit} 1.2s ease-in-out infinite`,
          },
          "& path:nth-of-type(2)": { animationDelay: "0.2s" },
          "& path:nth-of-type(3)": { animationDelay: "0.4s" },
          "@media (prefers-reduced-motion: reduce)": {
            "& path": { animation: "none", fillOpacity: 0.6 },
          },
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {PITCHES.map((pitch) => (
        <path
          key={pitch}
          fill="currentColor"
          d={LOGO_LINE.path}
          transform={pitch ? `translate(0 ${pitch})` : undefined}
        />
      ))}
    </Box>
  );
}
