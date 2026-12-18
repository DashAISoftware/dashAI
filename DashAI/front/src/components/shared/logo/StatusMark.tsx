import { forwardRef, type ComponentPropsWithoutRef } from "react";
import { Box, type SxProps, type Theme } from "@mui/material";
import LogoStack from "./LogoStack";
import { stackSweepSx } from "./stackShape";

export type StatusMarkState = "active" | "waiting" | "partial" | "done";

const DIM = 0.35;
const SLOT_WIDTH = 14;
const SLOT_HEIGHT = 7;

const STILL_OPACITIES: Record<Exclude<StatusMarkState, "active">, number[]> = {
  waiting: [DIM, DIM, DIM],
  partial: [1, DIM, DIM],
  done: [1, 1, 1],
};

const CENTERED_SX = {
  position: "absolute",
  top: "50%",
  left: "50%",
  transform: "translate(-50%, -50%)",
} as const;

const ACTIVE_SX = {
  ...stackSweepSx(DIM),
  "@media (prefers-reduced-motion: reduce)": {
    "& path": { animation: "none", fillOpacity: 0.6 },
    "& path:first-of-type": { fillOpacity: 1 },
  },
};

interface StatusMarkProps extends Omit<
  ComponentPropsWithoutRef<"span">,
  "color"
> {
  color: string;
  state?: StatusMarkState;
  label?: string;
  sx?: SxProps<Theme>;
}

const StatusMark = forwardRef<HTMLSpanElement, StatusMarkProps>(
  function StatusMark({ color, state = "done", label, sx, ...rest }, ref) {
    const active = state === "active";
    return (
      <Box
        ref={ref}
        component="span"
        role={label ? "img" : undefined}
        aria-label={label}
        aria-hidden={label ? undefined : true}
        {...rest}
        sx={[
          {
            position: "relative",
            display: "inline-block",
            width: SLOT_WIDTH,
            height: SLOT_HEIGHT,
            flexShrink: 0,
          },
          ...(Array.isArray(sx) ? sx : [sx]),
        ]}
      >
        <LogoStack
          width={9}
          color={color}
          opacities={active ? undefined : STILL_OPACITIES[state]}
          sx={active ? [CENTERED_SX, ACTIVE_SX] : CENTERED_SX}
        />
      </Box>
    );
  },
);

export default StatusMark;
