import type { SxProps, Theme } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import DashMark from "../../shell/DashMark";

interface EmptyStateMarkProps {
  sx?: SxProps<Theme>;
}

export default function EmptyStateMark({ sx }: EmptyStateMarkProps) {
  const theme = useTheme();
  return (
    <DashMark
      sx={[
        {
          width: 72,
          height: "auto",
          flexShrink: 0,
          color:
            theme.palette.mode === "dark"
              ? theme.palette.accent.tealBorder
              : theme.palette.primary.light,
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    />
  );
}
