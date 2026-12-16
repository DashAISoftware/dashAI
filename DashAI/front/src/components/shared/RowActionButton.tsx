import type { MouseEvent, ReactNode } from "react";
import { Box, CircularProgress } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import { dashButtonSx } from "../../styles/dashButton";
import LoadingText from "./LoadingText";

interface RowActionButtonProps {
  onClick: () => void;
  busy?: boolean;
  icon?: ReactNode;
  ariaLabel?: string;
  sx?: SxProps<Theme>;
  children: ReactNode;
}

const stop = (event: MouseEvent) => event.stopPropagation();

export default function RowActionButton({
  onClick,
  busy = false,
  icon,
  ariaLabel,
  sx = [],
  children,
}: RowActionButtonProps) {
  const theme = useTheme();
  return (
    <Box
      component="button"
      type="button"
      aria-label={ariaLabel}
      onClick={(event: MouseEvent) => {
        stop(event);
        onClick();
      }}
      onDoubleClick={stop}
      sx={[
        dashButtonSx(theme, "secondary"),
        { height: 28, px: "10px", fontSize: "subtitle2.fontSize" },
        busy && { gap: 1.25, color: "text.secondary", fontWeight: 500 },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {busy ? <CircularProgress size={12} color="inherit" /> : icon}
      {busy ? <LoadingText>{children}</LoadingText> : children}
    </Box>
  );
}
