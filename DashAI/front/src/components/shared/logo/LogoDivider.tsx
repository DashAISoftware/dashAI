import { Box, type SxProps, type Theme } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { LOGO_LINE } from "./logoShapes";

const LINE_WIDTH = 14;
const GAP = 6;
const TILE_WIDTH = LINE_WIDTH + GAP;
const LINE_HEIGHT = (LINE_WIDTH * LOGO_LINE.height) / LOGO_LINE.width;

function tileUrl(color: string) {
  const scale = LINE_WIDTH / LOGO_LINE.width;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${TILE_WIDTH} ${LINE_HEIGHT}"><path fill="${color}" d="${LOGO_LINE.path}" transform="scale(${scale})"/></svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}

interface LogoDividerProps {
  count?: number;
  sx?: SxProps<Theme>;
}

export default function LogoDivider({ count, sx }: LogoDividerProps) {
  const theme = useTheme();
  return (
    <Box
      aria-hidden
      sx={[
        {
          flexShrink: 0,
          width: count ? count * TILE_WIDTH - GAP : undefined,
          height: LINE_HEIGHT,
          backgroundImage: tileUrl(theme.palette.ui.borderMed),
          backgroundSize: `${TILE_WIDTH}px ${LINE_HEIGHT}px`,
          backgroundRepeat: count ? "repeat-x" : "space no-repeat",
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    />
  );
}
