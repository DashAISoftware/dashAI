import { forwardRef, type MouseEvent, type ReactNode } from "react";
import {
  Badge,
  Box,
  CircularProgress,
  IconButton,
  Tooltip,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

export interface RailButtonProps {
  label: string;
  tooltip?: ReactNode;
  icon: ReactNode;
  onClick?: (event: MouseEvent<HTMLButtonElement>) => void;
  active?: boolean;
  disabled?: boolean;
  badge?: boolean;
  count?: number;
  busy?: boolean;
  corner?: string;
  popupOpen?: boolean;
}

const RailButton = forwardRef<HTMLButtonElement, RailButtonProps>(
  function RailButton(
    {
      label,
      tooltip,
      icon,
      onClick,
      active,
      disabled,
      badge,
      count = 0,
      busy = false,
      corner,
      popupOpen,
    },
    ref,
  ) {
    const theme = useTheme();
    const { radius, motion } = theme.layout;

    return (
      <Tooltip title={tooltip ?? label} placement="right">
        <Box component="span" sx={{ display: "inline-flex" }}>
          <IconButton
            ref={ref}
            onClick={onClick}
            disabled={disabled}
            aria-label={label}
            aria-haspopup={popupOpen === undefined ? undefined : true}
            aria-expanded={popupOpen === undefined ? undefined : popupOpen}
            sx={{
              position: "relative",
              width: 40,
              height: 36,
              borderRadius: `${radius.surface}px`,
              color: active ? "primary.main" : "text.secondary",
              backgroundColor: active
                ? alpha(theme.palette.primary.main, 0.1)
                : "transparent",
              transition: `background-color ${motion.fast} ${motion.easing}, color ${motion.fast} ${motion.easing}`,
              "&:hover": {
                backgroundColor: theme.palette.ui.hover,
                color: "text.primary",
              },
              "&.Mui-disabled": { color: "text.disabled", opacity: 0.6 },
              "&:focus-visible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: 1,
              },
              "& svg": { fontSize: 20 },
            }}
          >
            {busy && (
              <CircularProgress
                aria-hidden
                size={30}
                thickness={2.4}
                sx={{
                  position: "absolute",
                  top: 3,
                  left: 5,
                  color: alpha(theme.palette.primary.main, 0.55),
                }}
              />
            )}
            <Badge
              color="primary"
              variant={count > 0 ? "standard" : "dot"}
              badgeContent={count > 0 ? count : undefined}
              invisible={!badge && count === 0}
              overlap="circular"
              max={99}
              sx={{
                "& .MuiBadge-badge": {
                  fontFamily: "fontFamilyMono",
                  fontSize: "sectionLabel.fontSize",
                  height: 16,
                  minWidth: 16,
                  px: 0.5,
                },
              }}
            >
              {icon}
            </Badge>
            {corner && (
              <Box
                component="span"
                aria-hidden
                sx={{
                  position: "absolute",
                  right: 2,
                  bottom: 1,
                  fontFamily: "fontFamilyMono",
                  fontSize: "sectionLabel.fontSize",
                  fontWeight: 600,
                  lineHeight: 1,
                  color: "text.secondary",
                  textTransform: "uppercase",
                }}
              >
                {corner}
              </Box>
            )}
          </IconButton>
        </Box>
      </Tooltip>
    );
  },
);

export default RailButton;
