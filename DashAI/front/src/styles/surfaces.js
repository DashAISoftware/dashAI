import { alpha } from "@mui/material/styles";
import logoLineUrl from "../assets/logo/line.svg";
import { LOGO_LINE } from "../components/shared/logo/logoShapes";

const DIALOG_LINE_WIDTH = 14;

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
    top: 8,
    left: 24,
    width: DIALOG_LINE_WIDTH,
    height: (DIALOG_LINE_WIDTH * LOGO_LINE.height) / LOGO_LINE.width,
    zIndex: 1,
    backgroundColor: theme.palette.primary.main,
    maskImage: `url("${logoLineUrl}")`,
    maskSize: "100% 100%",
    maskRepeat: "no-repeat",
    WebkitMaskImage: `url("${logoLineUrl}")`,
    WebkitMaskSize: "100% 100%",
    WebkitMaskRepeat: "no-repeat",
    pointerEvents: "none",
  },
});

export const floatingPanelSx = (theme) => ({
  backgroundColor: theme.palette.background.paper,
  backgroundImage: "none",
  border: `1px solid ${theme.palette.ui.borderMed}`,
  borderRadius: `${theme.layout.radius.sheet}px`,
  boxShadow: dialogElevation(theme),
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
