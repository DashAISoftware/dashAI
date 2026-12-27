import type { Theme } from "@mui/material/styles";
import type { SystemStyleObject } from "@mui/system";

const TOGGLE_WIDTH = 18;

export function panelToggleSx(
  theme: Theme,
  animating: boolean,
  property: "left" | "right",
): SystemStyleObject<Theme> {
  return {
    position: "absolute",
    transform: "translateY(-50%)",
    bgcolor: "primary.main",
    color: "primary.contrastText",
    boxShadow: 2,
    width: TOGGLE_WIDTH,
    height: 32,
    borderRadius: `${theme.layout.radius.control - 2}px`,
    zIndex: 11,
    transition: animating
      ? `${property} 0.3s cubic-bezier(0.4, 0, 0.2, 1), background-color 0.2s ease, transform 0.2s ease`
      : "background-color 0.2s ease, transform 0.2s ease",
    "&:hover": {
      bgcolor: "secondary.main",
      transform: "translateY(-50%) scale(1.1)",
    },
  };
}

export function panelToggleOffset(
  theme: Theme,
  visible: boolean,
  widthPercent: number,
): string {
  const inset = theme.spacing(3);
  const gutter = theme.spacing(1.5);
  return visible
    ? `calc(${inset} + (100% - 2 * ${inset}) * ${widthPercent / 100} - ${TOGGLE_WIDTH / 2}px)`
    : `calc((${inset} + ${gutter}) / 2 - ${TOGGLE_WIDTH / 2}px)`;
}

export const resizeHandleSx = (
  edge: "left" | "right",
): SystemStyleObject<Theme> => ({
  position: "absolute",
  [edge]: -2,
  top: 0,
  bottom: 0,
  width: "5px",
  cursor: "col-resize",
  bgcolor: "transparent",
  transition: "background-color 0.2s ease",
  "&:hover": { bgcolor: "primary.main" },
  zIndex: 10,
});
