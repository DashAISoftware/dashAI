import { alpha, darken, lighten, type Theme } from "@mui/material/styles";

export const getChartPalette = (theme: Theme) => {
  const { palette } = theme;
  const dark = palette.mode === "dark";
  const [, , , , , teal] = palette.chart.palette;

  return {
    series: palette.primary.main,
    seriesFill: alpha(palette.primary.main, 0.2),
    categorical: [
      palette.primary.main,
      dark
        ? darken(palette.accent.brown, 0.2)
        : lighten(palette.accent.brown, 0.1),
      teal,
      dark ? palette.accentInverse.purple : palette.accent.purple,
      dark ? darken(palette.dataType.text, 0.1) : palette.dataType.text,
    ],
    outlier: dark ? palette.warning.main : palette.warning.dark,
    diverging: {
      negative: dark ? palette.accentInverse.brown : palette.placeholder.text,
      neutral: palette.background.paper,
      positive: dark ? palette.secondary.main : palette.primary.main,
    },
    divergingText: {
      negative: palette.accent.brown,
      positive: dark ? palette.primary.light : palette.secondary.main,
    },
    track: palette.ui.border,
    grid: palette.ui.border,
    axisLine: palette.ui.borderMed,
    tick: palette.text.secondary,
    text: palette.text.primary,
    surface: palette.background.paper,
  };
};

export const getRechartsStyles = (theme: Theme) => {
  const colors = getChartPalette(theme);
  const axis = {
    tick: { fill: colors.tick },
    axisLine: { stroke: colors.axisLine },
    tickLine: { stroke: colors.axisLine },
  };

  return {
    grid: { stroke: colors.grid, strokeDasharray: "3 3" },
    axis,
    tooltip: {
      contentStyle: {
        backgroundColor: colors.surface,
        borderRadius: 4,
        color: colors.text,
        border: `1px solid ${theme.palette.ui.borderMed}`,
      },
      labelStyle: { color: colors.text },
      itemStyle: { color: colors.text },
    },
  };
};

export const getPlotlyHoverLabel = (theme: Theme) => ({
  bgcolor: theme.palette.background.paper,
  bordercolor: theme.palette.ui.borderMed,
  font: { color: theme.palette.text.primary },
});
