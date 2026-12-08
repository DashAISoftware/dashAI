import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Box, type SxProps, type Theme } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { dashButtonSx, type DashButtonTone } from "../../styles/dashButton";

interface DashButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  tone?: DashButtonTone;
  startIcon?: ReactNode;
  fullWidth?: boolean;
  sx?: SxProps<Theme>;
}

const DashButton = forwardRef<HTMLButtonElement, DashButtonProps>(
  function DashButton(
    {
      tone = "secondary",
      startIcon,
      fullWidth = false,
      type = "button",
      sx,
      children,
      ...props
    },
    ref,
  ) {
    const theme = useTheme();
    return (
      <Box
        ref={ref}
        component="button"
        type={type}
        sx={[
          dashButtonSx(theme, tone),
          fullWidth ? { width: "100%" } : {},
          ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
        ]}
        {...props}
      >
        {startIcon}
        {children}
      </Box>
    );
  },
);

export default DashButton;
