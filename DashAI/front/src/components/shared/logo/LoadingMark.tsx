import type { SxProps, Theme } from "@mui/material";
import LogoStack from "./LogoStack";
import { stackSweepSx } from "./stackShape";

const SWEEP_SX = {
  ...stackSweepSx(0.25),
  "@media (prefers-reduced-motion: reduce)": {
    "& path": { animation: "none", fillOpacity: 0.6 },
  },
};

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
    <LogoStack
      width={width}
      color={color}
      sx={[SWEEP_SX, ...(Array.isArray(sx) ? sx : [sx])]}
    />
  );
}
