import {
  forwardRef,
  useCallback,
  useEffect,
  useRef,
  type ButtonHTMLAttributes,
  type ReactNode,
} from "react";
import { Box, CircularProgress, type SxProps, type Theme } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { dashButtonSx, type DashButtonTone } from "../../styles/dashButton";

interface DashButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  tone?: DashButtonTone;
  startIcon?: ReactNode;
  fullWidth?: boolean;
  loading?: boolean;
  sx?: SxProps<Theme>;
}

const DashButton = forwardRef<HTMLButtonElement, DashButtonProps>(
  function DashButton(
    {
      tone = "secondary",
      startIcon,
      fullWidth = false,
      loading = false,
      disabled,
      type = "button",
      sx,
      children,
      autoFocus,
      ...props
    },
    ref,
  ) {
    const theme = useTheme();
    const nodeRef = useRef<HTMLButtonElement | null>(null);
    const setRef = useCallback(
      (node: HTMLButtonElement | null) => {
        nodeRef.current = node;
        if (typeof ref === "function") ref(node);
        else if (ref) ref.current = node;
      },
      [ref],
    );

    useEffect(() => {
      if (!autoFocus) return undefined;
      const frame = requestAnimationFrame(() => nodeRef.current?.focus());
      return () => cancelAnimationFrame(frame);
    }, [autoFocus]);

    return (
      <Box
        ref={setRef}
        component="button"
        type={type}
        disabled={disabled || loading}
        aria-busy={loading || undefined}
        sx={[
          dashButtonSx(theme, tone),
          fullWidth ? { width: "100%" } : {},
          ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
        ]}
        {...props}
      >
        {loading && (
          <CircularProgress
            size={16}
            sx={{
              position: "absolute",
              left: "50%",
              ml: "-8px",
              color: "inherit",
            }}
          />
        )}
        <Box
          component="span"
          sx={{
            display: "inline-flex",
            alignItems: "center",
            gap: 2,
            visibility: loading ? "hidden" : "visible",
          }}
        >
          {startIcon}
          {children}
        </Box>
      </Box>
    );
  },
);

export default DashButton;
