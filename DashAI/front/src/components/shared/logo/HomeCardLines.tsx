import { Box, type SxProps, type Theme } from "@mui/material";
import LogoLine from "./LogoLine";

const LINES = [
  { width: 48, opacity: 1 },
  { width: 28, opacity: 0.55 },
  { width: 16, opacity: 0.3 },
];

interface HomeCardLinesProps {
  color: string;
  sx?: SxProps<Theme>;
}

export default function HomeCardLines({ color, sx }: HomeCardLinesProps) {
  return (
    <Box
      aria-hidden
      sx={[
        { display: "flex", alignItems: "center", gap: 1.25 },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {LINES.map(({ width, opacity }) => (
        <LogoLine key={width} width={width} color={color} opacity={opacity} />
      ))}
    </Box>
  );
}
