import { alpha } from "@mui/material/styles";

export const cardSurfaceSx = (
  theme,
  { selected = false, interactive = true, marked = false, accent } = {},
) => {
  const tone = accent ?? theme.palette.primary.main;
  const { radius, motion, dash } = theme.layout;
  const ease = `${motion.base} ${motion.easing}`;
  const restingDash = selected || marked ? 28 : 0;

  return {
    position: "relative",
    overflow: "hidden",
    textAlign: "left",
    backgroundColor: selected
      ? alpha(tone, theme.palette.mode === "dark" ? 0.1 : 0.05)
      : theme.palette.background.paper,
    border: `1px solid ${
      selected ? alpha(tone, 0.7) : theme.palette.ui.border
    }`,
    borderRadius: `${radius.surface}px`,
    boxShadow: selected ? `0 0 0 3px ${alpha(tone, 0.12)}` : "none",
    transition: `border-color ${ease}, background-color ${ease}, transform ${ease}, box-shadow ${ease}`,
    "&::before": {
      content: '""',
      position: "absolute",
      top: 0,
      left: 16,
      width: restingDash,
      height: 3,
      backgroundColor: tone,
      transform: `skewY(${dash.slope})`,
      transformOrigin: "left top",
      transition: `width ${motion.slow} ${motion.easing}`,
    },
    ...(interactive && {
      cursor: "pointer",
      "&:hover": {
        borderColor: alpha(tone, 0.55),
        transform: "translateY(-2px)",
        boxShadow: `0 10px 24px -12px ${alpha(
          theme.palette.primary.dark,
          theme.palette.mode === "dark" ? 0.9 : 0.35,
        )}`,
      },
      "&:hover::before": { width: 40 },
      "&:focus-visible": {
        outline: `2px solid ${theme.palette.primary.main}`,
        outlineOffset: 2,
      },
      "&:hover .card-arrow": {
        color: tone,
        borderColor: alpha(tone, 0.45),
        transform: "translateX(3px)",
      },
    }),
  };
};

export const cardArrowSx = (theme) => ({
  width: 28,
  height: 28,
  flexShrink: 0,
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  borderRadius: `${theme.layout.radius.control}px`,
  border: `1px solid ${theme.palette.ui.border}`,
  color: theme.palette.text.disabled,
  transition: `color ${theme.layout.motion.base} ${theme.layout.motion.easing}, border-color ${theme.layout.motion.base} ${theme.layout.motion.easing}, transform ${theme.layout.motion.base} ${theme.layout.motion.easing}`,
  "& svg": { fontSize: 16 },
});

export const iconTileSx = (theme, tone, size = 40) => ({
  width: size,
  height: size,
  flexShrink: 0,
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  borderRadius: `${theme.layout.radius.control}px`,
  color: tone,
  backgroundColor: alpha(tone, theme.palette.mode === "dark" ? 0.14 : 0.1),
  boxShadow: `inset 0 0 0 1px ${alpha(tone, 0.16)}`,
});

export const dialogElevation = (theme) =>
  theme.palette.mode === "dark"
    ? "0 2px 6px rgba(0, 0, 0, 0.45), 0 12px 28px -12px rgba(0, 0, 0, 0.6)"
    : "0 2px 6px rgba(0, 0, 0, 0.06), 0 12px 28px -12px rgba(0, 0, 0, 0.18)";

export const modalBackdropSx = (theme) => ({
  backgroundColor:
    theme.palette.mode === "dark" ? "rgba(10,10,9,0.62)" : "rgba(0,28,52,0.32)",
});

export const dialogSurfaceSx = (theme) => ({
  position: "relative",
  overflow: "hidden",
  backgroundImage: "none",
  backgroundColor: theme.palette.background.paper,
  border: `1px solid ${theme.palette.ui.borderMed}`,
  borderRadius: `${theme.layout.radius.dialog}px`,
  boxShadow: dialogElevation(theme),
  animation: `dashRise ${theme.layout.motion.slow} ${theme.layout.motion.easing}`,
  "&::before": {
    content: '""',
    position: "absolute",
    top: 0,
    left: 24,
    width: 40,
    height: 4,
    zIndex: 1,
    backgroundColor: theme.palette.primary.main,
    transform: `skewY(${theme.layout.dash.slope})`,
    transformOrigin: "left top",
    pointerEvents: "none",
  },
});

export const floatingPanelSx = (theme) => ({
  backgroundColor: theme.palette.background.paper,
  backgroundImage: "none",
  border: `1px solid ${theme.palette.ui.borderMed}`,
  borderRadius: `${theme.layout.radius.sheet}px`,
  boxShadow: `0 24px 56px -24px ${alpha(
    theme.palette.primary.dark,
    theme.palette.mode === "dark" ? 0.9 : 0.45,
  )}`,
});

export const richTooltipSlotProps = (theme) => ({
  tooltip: {
    sx: {
      ...floatingPanelSx(theme),
      color: theme.palette.text.primary,
      maxWidth: 300,
      px: 3.5,
      py: 3,
      fontSize: 12.5,
      fontWeight: 400,
      lineHeight: 1.5,
    },
  },
  arrow: {
    sx: {
      color: theme.palette.background.paper,
      "&::before": { border: `1px solid ${theme.palette.ui.borderMed}` },
    },
  },
});
