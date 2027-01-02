import withDefaultColorsOf from "./plotlyDefaults";
import { decomposeColor } from "@mui/material/styles";

const solidColor = (color, background) => {
  const [red, green, blue, alpha = 1] = decomposeColor(color).values;
  const behind = decomposeColor(background).values;
  const mixed = [red, green, blue].map((value, index) =>
    Math.round(value * alpha + behind[index] * (1 - alpha)),
  );
  return `rgb(${mixed.join(", ")})`;
};

const withThemedAxes = (area, names, colors) => ({
  ...area,
  ...Object.fromEntries(
    names.map((name) => [name, { ...area?.[name], ...colors }]),
  ),
});

/**
 * Apply MUI theme colors to a Plotly layout object that comes from the backend.
 * Strips fixed width/height so the caller can define its own sizing.
 *
 * @param {object} baseLayout  Raw layout object received from the backend.
 * @param {object} theme       MUI theme object (from useTheme()).
 * @returns {object}           New layout with theme colors applied.
 */
function applyThemeToLayout(baseLayout, theme) {
  const bg = theme.palette.background.paper;
  const textColor = theme.palette.text.primary;
  const gridColor = theme.palette.divider;

  // Strip backend-provided fixed dimensions so the caller's sizing takes over
  const { width: _w, height: _h, ...given } = baseLayout ?? {};
  const rest = withDefaultColorsOf(theme, given);

  const axisOverride = {
    gridcolor: gridColor,
    zerolinecolor: gridColor,
  };

  const sceneGridColor = solidColor(gridColor, bg);
  const scenes = Object.keys(rest).filter((key) => /^scene\d*$/.test(key));
  const ternaries = Object.keys(rest).filter((key) => /^ternary\d*$/.test(key));

  return {
    ...rest,
    ...Object.fromEntries(
      scenes.map((key) => [
        key,
        withThemedAxes(rest[key], ["xaxis", "yaxis", "zaxis"], {
          backgroundcolor: bg,
          color: textColor,
          gridcolor: sceneGridColor,
          zerolinecolor: sceneGridColor,
        }),
      ]),
    ),
    ...Object.fromEntries(
      ternaries.map((key) => [
        key,
        withThemedAxes(
          { ...rest[key], bgcolor: bg },
          ["aaxis", "baxis", "caxis"],
          { color: textColor, gridcolor: gridColor, linecolor: gridColor },
        ),
      ]),
    ),
    paper_bgcolor: bg,
    plot_bgcolor: bg,
    font: {
      ...baseLayout?.font,
      color: textColor,
      family: theme.typography.fontFamily,
    },
    xaxis: {
      ...baseLayout?.xaxis,
      ...axisOverride,
      tickfont: { ...baseLayout?.xaxis?.tickfont, color: textColor },
    },
    yaxis: {
      ...baseLayout?.yaxis,
      ...axisOverride,
      tickfont: { ...baseLayout?.yaxis?.tickfont, color: textColor },
    },
    legend: {
      ...baseLayout?.legend,
      bgcolor: bg,
      bordercolor: gridColor,
    },
    title: {
      ...baseLayout?.title,
      font: { ...baseLayout?.title?.font, color: textColor },
    },
    ...(baseLayout?.updatemenus && {
      updatemenus: baseLayout.updatemenus.map((menu) => ({
        ...menu,
        bgcolor: theme.palette.background.paper,
        bordercolor: gridColor,
        font: {
          ...menu.font,
          color: textColor,
        },
        activecolor: theme.palette.primary.main,
        buttons: menu.buttons?.map((button) => {
          const layoutArgs = button.args?.[1];
          if (!layoutArgs) return button;
          const updatedLayoutArgs = { ...layoutArgs };
          if (typeof updatedLayoutArgs.title === "string") {
            updatedLayoutArgs.title = {
              text: updatedLayoutArgs.title,
              font: { color: textColor },
            };
          } else if (updatedLayoutArgs.title != null) {
            updatedLayoutArgs.title = {
              ...updatedLayoutArgs.title,
              font: { ...updatedLayoutArgs.title.font, color: textColor },
            };
          }
          return {
            ...button,
            args: button.args.map((arg, i) =>
              i === 1 ? updatedLayoutArgs : arg,
            ),
          };
        }),
      })),
    }),
    ...(baseLayout?.polar && {
      polar: {
        ...baseLayout.polar,
        bgcolor: bg,
        radialaxis: {
          ...baseLayout.polar.radialaxis,
          gridcolor: gridColor,
          linecolor: gridColor,
          tickfont: {
            ...baseLayout.polar.radialaxis?.tickfont,
            color: textColor,
          },
        },
        angularaxis: {
          ...baseLayout.polar.angularaxis,
          color: textColor,
          gridcolor: gridColor,
          linecolor: gridColor,
        },
      },
    }),
  };
}

export { applyThemeToLayout };
