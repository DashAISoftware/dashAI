import { alpha, type Theme } from "@mui/material/styles";
import type { SystemStyleObject } from "@mui/system";

export type DashButtonTone = "primary" | "secondary" | "text" | "danger";

export const DASH_HOVER_PARENT = "dash-hover-parent";

const DISABLED = "&:disabled, &[aria-disabled='true']";

export function dashButtonSx(
  theme: Theme,
  tone: DashButtonTone,
): SystemStyleObject<Theme> {
  const { radius, motion, dash } = theme.layout;
  const ease = `${motion.base} ${motion.easing}`;
  const hover = `&:hover, .${DASH_HOVER_PARENT}:hover &`;
  const disabledSx: SystemStyleObject<Theme> = {
    cursor: "default",
    opacity: 0.45,
    pointerEvents: "none",
  };
  const base: SystemStyleObject<Theme> = {
    position: "relative",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: 2,
    height: 34,
    px: "14px",
    border: "1px solid transparent",
    borderRadius: `${radius.control}px`,
    fontFamily: theme.typography.fontFamily,
    fontSize: 13,
    fontWeight: 600,
    lineHeight: 1,
    whiteSpace: "nowrap",
    textDecoration: "none",
    cursor: "pointer",
    flexShrink: 0,
    transition: `background-color ${ease}, border-color ${ease}, padding ${ease}, color ${ease}`,
    "& svg": { fontSize: 18 },
    [DISABLED]: disabledSx,
  };

  if (tone === "primary" || tone === "danger") {
    const danger = tone === "danger";
    const themeDisabledFill = !danger && theme.palette.mode === "dark";
    return {
      ...base,
      ...(themeDisabledFill && {
        [DISABLED]: {
          ...disabledSx,
          opacity: 1,
          backgroundColor: theme.palette.action.disabledBackground,
          color: theme.palette.action.disabled,
        },
      }),
      pr: "24px",
      clipPath: "polygon(0 0, 100% 0, calc(100% - 9px) 100%, 0 100%)",
      backgroundColor: danger
        ? theme.palette.error.main
        : theme.palette.primary.main,
      color: danger
        ? theme.palette.error.contrastText
        : theme.palette.primary.contrastText,
      [hover]: {
        backgroundColor: danger
          ? theme.palette.error.dark
          : theme.palette.secondary.main,
        pr: "28px",
      },
      "&:focus-visible": {
        outline: "none",
        boxShadow: `inset 0 0 0 2px ${
          danger
            ? alpha(theme.palette.error.contrastText, 0.8)
            : theme.palette.primary.light
        }`,
      },
    };
  }

  if (tone === "secondary") {
    return {
      ...base,
      overflow: "hidden",
      fontWeight: 500,
      backgroundColor: theme.palette.background.paper,
      color: theme.palette.text.primary,
      borderColor: theme.palette.ui.borderDark,
      "&::before": {
        content: '""',
        position: "absolute",
        top: 0,
        left: 10,
        width: 0,
        height: 3,
        backgroundColor: theme.palette.primary.main,
        transform: `skewY(${dash.slope})`,
        transformOrigin: "left top",
        transition: `width ${ease}`,
      },
      [hover]: {
        borderColor: theme.palette.primary.main,
        "&::before": { width: 20 },
      },
      "&:focus-visible": {
        outline: `2px solid ${theme.palette.primary.main}`,
        outlineOffset: 2,
      },
    };
  }

  return {
    ...base,
    px: "6px",
    backgroundColor: "transparent",
    color: theme.palette.primary.main,
    "&::after": {
      content: '""',
      position: "absolute",
      left: 6,
      bottom: 5,
      width: 0,
      height: 2,
      backgroundColor: "currentColor",
      transform: `skewY(${dash.slope})`,
      transition: `width ${ease}`,
    },
    [hover]: {
      backgroundColor: alpha(theme.palette.primary.main, 0.06),
      "&::after": { width: "calc(100% - 12px)" },
    },
    "&:focus-visible": {
      outline: `2px solid ${theme.palette.primary.main}`,
      outlineOffset: 2,
    },
  };
}
