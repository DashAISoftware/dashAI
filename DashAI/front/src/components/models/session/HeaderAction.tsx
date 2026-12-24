import type { ReactNode } from "react";
import { Box, CircularProgress, IconButton, Tooltip } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

interface HeaderActionProps {
  label: string;
  tooltip?: string;
  onClick: () => void;
  disabled?: boolean;
  danger?: boolean;
  busy?: boolean;
  children: ReactNode;
}

export default function HeaderAction({
  label,
  tooltip,
  onClick,
  disabled = false,
  danger = false,
  busy = false,
  children,
}: HeaderActionProps) {
  const theme = useTheme();
  const tone = danger ? theme.palette.error.main : theme.palette.primary.main;
  return (
    <Tooltip title={tooltip ?? label}>
      <Box component="span" sx={{ display: "inline-flex" }}>
        <IconButton
          size="small"
          aria-label={label}
          onClick={onClick}
          disabled={disabled || busy}
          sx={{
            width: 34,
            height: 34,
            border: `1px solid ${theme.palette.ui.borderDark}`,
            borderRadius: `${theme.layout.radius.control}px`,
            color: danger ? "error.main" : "text.primary",
            "& svg": { fontSize: 18 },
            "&:hover": {
              borderColor: tone,
              color: tone,
              bgcolor: alpha(tone, 0.06),
            },
            "&.Mui-disabled": {
              borderColor: theme.palette.ui.border,
            },
          }}
        >
          {busy ? <CircularProgress size={16} /> : children}
        </IconButton>
      </Box>
    </Tooltip>
  );
}
