import type { MouseEvent, ReactNode } from "react";
import { Box, CircularProgress, IconButton, Tooltip } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

interface RunActionProps {
  label: string;
  tooltip?: string;
  disabled?: boolean;
  danger?: boolean;
  busy?: boolean;
  size?: number;
  onClick: (event: MouseEvent<HTMLButtonElement>) => void;
  dataTour?: string;
  children: ReactNode;
}

export default function RunAction({
  label,
  tooltip,
  disabled = false,
  danger = false,
  busy = false,
  size = 32,
  onClick,
  dataTour,
  children,
}: RunActionProps) {
  const theme = useTheme();
  const tone = danger ? theme.palette.error.main : theme.palette.text.primary;
  return (
    <Tooltip title={tooltip ?? label}>
      <Box component="span" sx={{ display: "inline-flex" }}>
        <IconButton
          size="small"
          aria-label={label}
          disabled={disabled || busy}
          data-tour={dataTour}
          onClick={onClick}
          sx={{
            width: size,
            height: size,
            color: tone,
            "& svg": { fontSize: Math.round(size * 0.62) },
            "&:hover": { bgcolor: alpha(tone, 0.08) },
          }}
        >
          {busy ? <CircularProgress size={size * 0.48} /> : children}
        </IconButton>
      </Box>
    </Tooltip>
  );
}
