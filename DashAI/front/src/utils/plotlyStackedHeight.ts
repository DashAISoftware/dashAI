const ROW_HEIGHT = 300;
const MATRIX_ROW_HEIGHT = 170;
const MAX_HEIGHT = 1200;

interface PlotlyTrace {
  type?: string;
  dimensions?: unknown[];
  domain?: { y?: number[] };
}

interface PlotlyFigure {
  data?: PlotlyTrace[];
  layout?: Record<string, unknown> & { height?: unknown };
}

const domainKey = (domain?: unknown) =>
  Array.isArray(domain) && domain.length === 2
    ? domain.map((value) => Number(value).toFixed(3)).join(":")
    : "0.000:1.000";

const parseFigure = (payload: unknown): PlotlyFigure | null => {
  if (!payload) return null;
  if (typeof payload !== "string") return payload as PlotlyFigure;
  try {
    return JSON.parse(payload) as PlotlyFigure;
  } catch {
    return null;
  }
};

export default function plotlyStackedHeight(payload: unknown): number | null {
  const figure = parseFigure(payload);
  if (!figure) return null;
  const layout = figure.layout ?? {};
  const matrix = figure.data?.find((trace) => trace?.type === "splom");
  if (matrix?.dimensions) {
    return Math.min(matrix.dimensions.length * MATRIX_ROW_HEIGHT, MAX_HEIGHT);
  }
  const rows = new Set<string>();
  Object.entries(layout).forEach(([key, value]) => {
    if (/^yaxis\d*$/.test(key)) {
      rows.add(domainKey((value as { domain?: unknown } | null)?.domain));
    }
  });
  (figure.data ?? []).forEach((trace) => {
    if (trace?.domain?.y) rows.add(domainKey(trace.domain.y));
  });
  if (rows.size < 2) return null;
  const declared =
    typeof layout.height === "number" && layout.height > 0
      ? layout.height
      : rows.size * ROW_HEIGHT;
  return Math.min(declared, MAX_HEIGHT);
}
