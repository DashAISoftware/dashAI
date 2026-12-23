const LONG_NAME = 20;
const ROOM_FOR_TITLE = "<br><br>";
const PLACE_KEYS = ["x", "y", "orientation"];

const isPlaced = (item) => PLACE_KEYS.some((key) => item?.[key] !== undefined);

const textOf = (title) => (typeof title === "string" ? title : title?.text);

const withText = (title) =>
  typeof title === "string" ? { text: title } : { ...title };

const hasLegendAndColorbar = (data, layout) =>
  layout?.showlegend !== false &&
  Boolean(layout?.coloraxis) &&
  layout.coloraxis.showscale !== false &&
  Array.isArray(data) &&
  data.some((trace) => trace?.showlegend === true && trace.marker?.coloraxis);

export function keepLegendClear(data, layout) {
  if (!hasLegendAndColorbar(data, layout)) return layout;
  const { coloraxis, legend, title } = layout;
  const { colorbar } = coloraxis;
  if (isPlaced(legend) || isPlaced(colorbar)) return layout;

  const hasTitle = Boolean(textOf(title)?.trim());
  const legendTitle = withText(legend?.title);
  const barTitle = withText(colorbar?.title);

  return {
    ...layout,
    ...(hasTitle && {
      title: {
        yref: "container",
        y: 1,
        yanchor: "top",
        pad: { t: 12 },
        ...withText(title),
      },
    }),
    legend: {
      ...legend,
      orientation: "h",
      x: 1,
      xanchor: "right",
      y: 1,
      yanchor: "bottom",
      title: {
        ...legendTitle,
        side: "top",
        text: `${hasTitle ? ROOM_FOR_TITLE : ""}${legendTitle.text ?? ""}`,
      },
    },
    coloraxis: {
      ...coloraxis,
      colorbar: {
        ...colorbar,
        title: {
          ...barTitle,
          ...(barTitle.text?.length > LONG_NAME && { side: "right" }),
        },
      },
    },
  };
}
