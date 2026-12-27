interface Trace {
  name?: unknown;
  showlegend?: boolean;
  visible?: unknown;
  marker?: { coloraxis?: string };
}

type Settings = Record<string, unknown>;

interface Figure {
  data?: Trace[];
  layout?: Settings;
}

const BAR_ABOVE = {
  orientation: "h",
  x: 0.5,
  xanchor: "center",
  y: 0.999,
  yanchor: "bottom",
  thickness: 12,
  ypad: 4,
};
const TITLE_AT_THE_TOP = {
  yref: "container",
  y: 1,
  yanchor: "top",
  pad: { t: 14 },
};
const TOP_FOR_BOTH = 100;
const LINE = "<br>";
const LINE_HEIGHT = 18;
const LEGEND_LETTERS = 24;
const BAR_LETTERS = 40;
const CHOSEN_PLACE = ["orientation", "x", "y"];

const asSettings = (value: unknown): Settings =>
  value && typeof value === "object" ? (value as Settings) : {};

const asTitle = (value: unknown): Settings =>
  typeof value === "string" ? { text: value } : asSettings(value);

function inLines(text: unknown, most: number): unknown {
  if (typeof text !== "string" || text.length <= most || text.includes("<")) {
    return text;
  }
  const lines = [""];
  (text.match(/[^\s_]+[\s_]*|[\s_]+/g) ?? [])
    .flatMap((word) => word.match(new RegExp(`.{1,${most}}`, "gsu")) ?? [])
    .forEach((word) => {
      const last = lines.length - 1;
      if ((lines[last] + word).trimEnd().length <= most) lines[last] += word;
      else lines.push(word);
    });
  return lines.map((line) => line.trimEnd()).join(LINE);
}

const isBesideTheChart = (legend: Settings) =>
  legend.orientation !== "h" && Number(legend.x ?? 1) >= 1;

export default function withClearLegend<T extends Figure | null>(figure: T): T {
  const layout = figure?.layout;
  if (!figure || !layout || !Array.isArray(figure.data)) return figure;
  const colorAxis = asSettings(layout.coloraxis);
  const bar = asSettings(colorAxis.colorbar);
  const named = figure.data.filter(
    ({ showlegend, visible }) => showlegend && visible !== false,
  );
  if (
    !named.some(({ marker }) => marker?.coloraxis === "coloraxis") ||
    layout.showlegend === false ||
    colorAxis.showscale === false ||
    !isBesideTheChart(asSettings(layout.legend)) ||
    CHOSEN_PLACE.some((key) => bar[key] !== undefined)
  ) {
    return figure;
  }
  const legend = asSettings(layout.legend);
  const legendTitle = asTitle(legend.title);
  const barTitle = asTitle(bar.title);
  const barName = inLines(barTitle.text, BAR_LETTERS);
  const next: Settings = {
    ...layout,
    legend: {
      ...legend,
      title: {
        ...legendTitle,
        text: inLines(legendTitle.text, LEGEND_LETTERS),
      },
    },
    coloraxis: {
      ...colorAxis,
      colorbar: {
        ...bar,
        ...BAR_ABOVE,
        title: { ...barTitle, text: barName, side: "top" },
      },
    },
  };
  const title = asTitle(layout.title);
  if (title.text && title.y === undefined) {
    const margin = asSettings(layout.margin);
    const top =
      TOP_FOR_BOTH + (String(barName).split(LINE).length - 1) * LINE_HEIGHT;
    next.title = { ...title, ...TITLE_AT_THE_TOP };
    next.margin = {
      ...margin,
      t: Math.max(Number(margin.t ?? top), top),
    };
  }
  return {
    ...figure,
    data: figure.data.map((trace) => ({
      ...trace,
      name: inLines(trace.name, LEGEND_LETTERS),
    })),
    layout: next,
  };
}
