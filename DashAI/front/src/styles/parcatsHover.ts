import type { Theme } from "@mui/material/styles";

export const parcatsHoverSx = (theme: Theme) => ({
  "& .js-plotly-plot:has(.parcats) .hoverlayer .hovertext": {
    "& path": {
      fill: `${theme.palette.background.paper} !important`,
      fillOpacity: "1 !important",
      stroke: `${theme.palette.ui.borderMed} !important`,
    },
    "& text, & tspan": {
      fill: `${theme.palette.text.primary} !important`,
      fontFamily: `${theme.typography.fontFamily} !important`,
      fontSize: "13px !important",
    },
  },
});
