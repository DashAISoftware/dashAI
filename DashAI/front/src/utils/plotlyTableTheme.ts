import { alpha, type Theme } from "@mui/material/styles";

interface TablePart {
  fill?: { color?: unknown; [key: string]: unknown };
  font?: { color?: unknown; [key: string]: unknown };
  line?: { color?: unknown; [key: string]: unknown };
  [key: string]: unknown;
}

interface PlotlyTrace {
  type?: string;
  header?: TablePart;
  cells?: TablePart;
  [key: string]: unknown;
}

const themePart = (
  part: TablePart | undefined,
  fill: string,
  font: string,
  line: string,
): TablePart => ({
  ...part,
  fill: { ...part?.fill, color: part?.fill?.color ?? fill },
  font: { ...part?.font, color: part?.font?.color ?? font },
  line: { ...part?.line, color: part?.line?.color ?? line },
});

export default function themeTableTraces<T>(data: T, theme: Theme): T {
  if (!Array.isArray(data)) return data;
  if (!data.some((trace) => (trace as PlotlyTrace)?.type === "table")) {
    return data;
  }
  const dark = theme.palette.mode === "dark";
  const headerFill = alpha(theme.palette.primary.main, dark ? 0.22 : 0.1);
  const cellFill = theme.palette.background.paper;
  const textColor = theme.palette.text.primary;
  const lineColor = theme.palette.divider;
  return data.map((item) => {
    const trace = item as PlotlyTrace;
    if (trace?.type !== "table") return item;
    return {
      ...trace,
      header: themePart(trace.header, headerFill, textColor, lineColor),
      cells: themePart(trace.cells, cellFill, textColor, lineColor),
    };
  }) as T;
}
