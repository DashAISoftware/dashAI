import { alpha, type Theme } from "@mui/material/styles";
import type { SystemStyleObject } from "@mui/system";

export const SEGMENTED_TRACK_SPACING = { gap: 0.5, p: 0.5 } as const;

export const SEGMENT_COUNT_SX = {
  fontFamily: "fontFamilyMono",
  fontSize: "code.fontSize",
  opacity: 0.75,
} as const;

export function segmentedTrackSx(theme: Theme): SystemStyleObject<Theme> {
  return {
    borderRadius: `${theme.layout.radius.control}px`,
    bgcolor: "background.box",
    border: `1px solid ${theme.palette.ui.borderMed}`,
  };
}

export function selectedSegmentSx(theme: Theme): SystemStyleObject<Theme> {
  return {
    color: "primary.main",
    bgcolor: "background.paper",
    boxShadow: `0 1px 2px ${alpha(theme.palette.common.black, 0.12)}`,
  };
}

export function segmentSx(
  theme: Theme,
  selected = false,
): SystemStyleObject<Theme> {
  return {
    borderRadius: `${theme.layout.radius.control - 2}px`,
    fontSize: "subtitle2.fontSize",
    fontWeight: 600,
    color: "text.secondary",
    bgcolor: "transparent",
    boxShadow: "none",
    ...(selected ? selectedSegmentSx(theme) : {}),
    "&.Mui-focusVisible": {
      outline: `2px solid ${theme.palette.primary.main}`,
    },
  };
}
