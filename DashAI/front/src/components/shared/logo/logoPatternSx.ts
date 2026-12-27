import { alpha, type Theme } from "@mui/material/styles";
import { LOGO_LINE } from "./logoShapes";

const TILE_WIDTH = 560;
const TILE_HEIGHT = 176.26;
const OFFSETS = [
  [0, 0],
  [TILE_WIDTH / 2, TILE_HEIGHT / 2],
];
const SHOWN_WIDTH = 120;

function patternUrl(color: string) {
  const paths = OFFSETS.map(
    ([x, y]) =>
      `<path fill="${color}" d="${LOGO_LINE.path}" transform="translate(${x} ${y})"/>`,
  ).join("");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${TILE_WIDTH} ${TILE_HEIGHT}">${paths}</svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}

export function logoPatternSx(theme: Theme) {
  const color =
    theme.palette.mode === "dark"
      ? alpha(theme.palette.primary.light, 0.05)
      : alpha(theme.palette.primary.main, 0.06);
  return {
    backgroundImage: patternUrl(color),
    backgroundSize: `${SHOWN_WIDTH}px ${(SHOWN_WIDTH * TILE_HEIGHT) / TILE_WIDTH}px`,
    backgroundRepeat: "repeat",
  } as const;
}
