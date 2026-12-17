import type { Theme } from "@mui/material/styles";
import type { SystemStyleObject } from "@mui/system";

export const CARD_MIN_WIDTH = 500;
export const CARD_MAX_WIDTH = 560;
export const CARD_GRID_GAP = 12;

const COLUMN_LIMIT = 16;

const columnQueries = Object.fromEntries(
  Array.from({ length: COLUMN_LIMIT - 1 }, (_, index) => {
    const columns = index + 2;
    const minWidth = columns * CARD_MIN_WIDTH + (columns - 1) * CARD_GRID_GAP;
    return [
      `@container (min-width: ${minWidth}px)`,
      {
        gridTemplateColumns: `repeat(${columns}, minmax(0, ${CARD_MAX_WIDTH}px))`,
      },
    ];
  }),
);

export const CARD_GRID_SX: SystemStyleObject<Theme> = {
  display: "grid",
  gridTemplateColumns: `minmax(0, ${CARD_MAX_WIDTH}px)`,
  justifyContent: "start",
  gap: `${CARD_GRID_GAP}px`,
  ...columnQueries,
};
