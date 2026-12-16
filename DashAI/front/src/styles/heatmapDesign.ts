import type { Theme } from "@mui/material/styles";
import { getChartPalette, getPlotlyHoverLabel } from "./chartPalette";

export type HeatmapScale = "diverging" | "sequential";

export const HEATMAP_TEXT_LIMIT = 30;
export const HEATMAP_TICK_ANGLE = -45;
export const HEATMAP_CONFIG = { displayModeBar: false, responsive: true };

type Trace = Record<string, unknown>;

export const heatmapColorscale = (theme: Theme, scale: HeatmapScale) => {
  const { diverging } = getChartPalette(theme);
  return scale === "diverging"
    ? [
        [0, diverging.negative],
        [0.5, diverging.neutral],
        [1, diverging.positive],
      ]
    : [
        [0, diverging.neutral],
        [1, diverging.positive],
      ];
};

export const heatmapTextFont = (theme: Theme) => ({
  color: getChartPalette(theme).text,
  size: 11,
});

export const heatmapTickFont = (theme: Theme) => ({
  color: getChartPalette(theme).tick,
  size: 11,
});

export const heatmapColorbar = (theme: Theme, title?: string) => {
  const colors = getChartPalette(theme);
  return {
    ...(title !== undefined && {
      title: { text: title, font: { color: colors.text } },
    }),
    tickfont: { color: colors.tick },
    outlinecolor: colors.grid,
  };
};

interface HeatmapTraceOptions {
  scale: HeatmapScale;
  x: unknown[];
  y: unknown[];
  z: unknown[][];
  text?: string[][];
  colorbarTitle?: string;
  colorbar?: Trace;
  [key: string]: unknown;
}

export const heatmapTrace = (
  theme: Theme,
  { scale, text, colorbarTitle, colorbar, ...rest }: HeatmapTraceOptions,
) => ({
  ...rest,
  type: "heatmap",
  colorscale: heatmapColorscale(theme, scale),
  ...(text && rest.x.length <= HEATMAP_TEXT_LIMIT
    ? {
        text,
        texttemplate: "%{text}",
        textfont: heatmapTextFont(theme),
      }
    : {}),
  showscale: true,
  colorbar: { ...colorbar, ...heatmapColorbar(theme, colorbarTitle) },
});

export const heatmapLayout = (theme: Theme, rowLabels: string[]) => {
  const longest = Math.max(...rowLabels.map((label) => label.length), 0);
  return {
    autosize: true,
    height: Math.max(400, rowLabels.length * 40 + 150),
    margin: { l: Math.min(longest * 7 + 20, 300), r: 40, t: 20, b: 120 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    hoverlabel: getPlotlyHoverLabel(theme),
    xaxis: {
      tickangle: HEATMAP_TICK_ANGLE,
      tickfont: heatmapTickFont(theme),
      side: "bottom",
    },
    yaxis: {
      tickfont: heatmapTickFont(theme),
      autorange: "reversed",
    },
  };
};

const numbersIn = (value: unknown): number[] =>
  Array.isArray(value)
    ? value.flatMap(numbersIn)
    : typeof value === "number" && Number.isFinite(value)
      ? [value]
      : [];

const isHeatmap = (trace: unknown): trace is Trace =>
  Boolean(trace) && (trace as Trace).type === "heatmap";

export const hasHeatmap = (data: unknown) =>
  Array.isArray(data) && data.some(isHeatmap);

export function themeHeatmapTraces<T>(data: T, theme: Theme): T {
  if (!Array.isArray(data)) return data;
  return data.map((trace: unknown) => {
    if (!isHeatmap(trace)) return trace;
    const {
      colorscale: _colorscale,
      reversescale: _reversescale,
      autocolorscale: _autocolorscale,
      xgap: _xgap,
      ygap: _ygap,
      text,
      texttemplate,
      ...rest
    } = trace;
    const columns = Array.isArray(trace.x)
      ? trace.x.length
      : ((trace.z as unknown[][] | undefined)?.[0]?.length ?? 0);
    const values = numbersIn(trace.z);
    const diverging = values.some((v) => v < 0) && values.some((v) => v > 0);
    const colorbar = (trace.colorbar ?? {}) as Trace;
    const title =
      typeof colorbar.title === "string"
        ? colorbar.title
        : ((colorbar.title as { text?: string } | undefined)?.text ??
          undefined);
    return {
      ...rest,
      colorscale: heatmapColorscale(
        theme,
        diverging ? "diverging" : "sequential",
      ),
      ...(diverging && { zmid: 0 }),
      ...(columns <= HEATMAP_TEXT_LIMIT && { text, texttemplate }),
      textfont: { ...(trace.textfont as Trace), ...heatmapTextFont(theme) },
      colorbar: { ...colorbar, ...heatmapColorbar(theme, title) },
    };
  }) as T;
}

export const themeHeatmapLayout = (layout: Trace, theme: Theme): Trace => {
  const xaxis = (layout.xaxis ?? {}) as Trace;
  const yaxis = (layout.yaxis ?? {}) as Trace;
  const title = layout.title as Trace | undefined;
  const { fontSize, fontWeight } = theme.typography.h5;
  return {
    ...layout,
    hoverlabel: getPlotlyHoverLabel(theme),
    ...(title && {
      title: {
        ...title,
        font: {
          ...(title.font as Trace),
          size: parseFloat(String(fontSize)),
          weight: fontWeight,
        },
      },
    }),
    xaxis: {
      ...xaxis,
      automargin: true,
      showgrid: false,
      tickangle: HEATMAP_TICK_ANGLE,
      tickfont: { ...(xaxis.tickfont as Trace), ...heatmapTickFont(theme) },
    },
    yaxis: {
      ...yaxis,
      automargin: true,
      showgrid: false,
      tickfont: { ...(yaxis.tickfont as Trace), ...heatmapTickFont(theme) },
    },
  };
};
