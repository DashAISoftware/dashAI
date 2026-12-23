import { keyframes } from "@mui/material/styles";
import { LOGO_LINE } from "./logoShapes";

export const STACK_PITCHES = [0, 88.11, 176.25];
export const STACK_HEIGHT =
  STACK_PITCHES[STACK_PITCHES.length - 1] + LOGO_LINE.height;

export function stackSweepSx(dim: number) {
  const lit = keyframes`
    0%, 60%, 100% { fill-opacity: ${dim}; }
    20% { fill-opacity: 1; }
  `;
  return {
    "& path": {
      fillOpacity: dim,
      animation: `${lit} 1.2s ease-in-out infinite`,
    },
    "& path:nth-of-type(2)": { animationDelay: "0.2s" },
    "& path:nth-of-type(3)": { animationDelay: "0.4s" },
  };
}
