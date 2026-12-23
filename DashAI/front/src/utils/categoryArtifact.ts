import type { CategoryLabel } from "./cellText";

type Labels = Record<string, CategoryLabel | undefined>;

interface Trace {
  [key: string]: unknown;
  hovertemplate?: unknown;
  name?: unknown;
  dimensions?: unknown;
}

interface Figure {
  data?: Trace[];
  layout?: Record<string, unknown>;
}

const AXES = ["x", "y"];
const LINE = "<br>";
const EXTRA = "<extra>";

const relabelValues = (values: unknown, label?: CategoryLabel) =>
  label && Array.isArray(values)
    ? values.map((value) => (typeof value === "string" ? label(value) : value))
    : values;

const hoverLines = (trace: Trace) =>
  typeof trace.hovertemplate === "string"
    ? trace.hovertemplate.split(EXTRA)[0].split(LINE)
    : [];

function axisLabel(
  trace: Trace,
  layout: Record<string, unknown>,
  axis: string,
  labels: Labels,
): CategoryLabel | undefined {
  const lines = hoverLines(trace);
  const column = Object.keys(labels).find((name) =>
    lines.includes(`${name}=%{${axis}}`),
  );
  if (column !== undefined) return labels[column];
  const title = (
    layout[axisKey(trace, axis)] as { title?: { text?: unknown } } | undefined
  )?.title?.text;
  return typeof title === "string" ? labels[title] : undefined;
}

const axisKey = (trace: Trace, axis: string) => {
  const id = trace[`${axis}axis`];
  return `${axis}axis${typeof id === "string" ? id.slice(1) : ""}`;
};

function relabelGroup(line: string, labels: Labels) {
  const column = Object.keys(labels).find((name) =>
    line.startsWith(`${name}=`),
  );
  if (column === undefined) return null;
  const value = line.slice(column.length + 1);
  if (value.startsWith("%{")) return null;
  const text = labels[column]?.(value) ?? value;
  return { value, text, line: `${column}=${text}` };
}

function relabelTrace(
  trace: Trace,
  layout: Record<string, unknown>,
  labels: Labels,
): Trace {
  const next: Trace = { ...trace };
  AXES.forEach((axis) => {
    if (Array.isArray(trace[axis])) {
      next[axis] = relabelValues(
        trace[axis],
        axisLabel(trace, layout, axis, labels),
      );
    }
  });
  if (Array.isArray(trace.dimensions)) {
    next.dimensions = trace.dimensions.map(
      (dimension: { label?: string; values?: unknown }) => ({
        ...dimension,
        values: relabelValues(dimension.values, labels[dimension.label ?? ""]),
      }),
    );
  }
  if (typeof trace.hovertemplate === "string") {
    const groups: { value: string; text: string }[] = [];
    const lines = hoverLines(trace).map((line) => {
      const group = relabelGroup(line, labels);
      if (!group) return line;
      groups.push(group);
      return group.line;
    });
    const rest = trace.hovertemplate.slice(
      trace.hovertemplate.split(EXTRA)[0].length,
    );
    next.hovertemplate = lines.join(LINE) + rest;
    if (typeof trace.name === "string") {
      next.name = trace.name
        .split(", ")
        .map((piece) => {
          const index = groups.findIndex(({ value }) => value === piece);
          return index < 0 ? piece : groups.splice(index, 1)[0].text;
        })
        .join(", ");
    }
  }
  return next;
}

export function relabelFigure<T extends Figure>(figure: T, labels: Labels): T {
  if (!Array.isArray(figure?.data)) return figure;
  const layout = { ...figure.layout };
  if (Array.isArray(layout.annotations)) {
    layout.annotations = layout.annotations.map((note: { text?: unknown }) => {
      const group =
        typeof note.text === "string" ? relabelGroup(note.text, labels) : null;
      return group ? { ...note, text: group.line } : note;
    });
  }
  figure.data.forEach((trace) => {
    AXES.forEach((axis) => {
      const key = axisKey(trace, axis);
      const settings = figure.layout?.[key] as
        { categoryarray?: unknown } | undefined;
      if (!Array.isArray(settings?.categoryarray)) return;
      layout[key] = {
        ...settings,
        categoryarray: relabelValues(
          settings.categoryarray,
          axisLabel(trace, figure.layout ?? {}, axis, labels),
        ),
      };
    });
  });
  return {
    ...figure,
    data: figure.data.map((trace) =>
      relabelTrace(trace, figure.layout ?? {}, labels),
    ),
    layout,
  };
}

function relabelSummary(
  payload: { columns?: string[]; rows?: unknown[][] },
  labels: Labels,
) {
  const top = payload.columns?.indexOf("top") ?? -1;
  if (payload.columns?.[0] !== "index" || top < 0) return payload;
  return {
    ...payload,
    rows: payload.rows?.map((row) => {
      const label = labels[String(row[0])];
      return label && row[top] != null
        ? row.map((value, index) => (index === top ? label(value) : value))
        : row;
    }),
  };
}

export default function relabelArtifact<
  T extends { type?: string; payload?: unknown },
>(artifact: T, labels: Labels): T {
  if (Object.keys(labels).length === 0) return artifact;
  if (artifact.type === "table") {
    return {
      ...artifact,
      payload: relabelSummary(artifact.payload ?? {}, labels),
    };
  }
  if (artifact.type !== "plotly") return artifact;
  try {
    const figure =
      typeof artifact.payload === "string"
        ? JSON.parse(artifact.payload)
        : artifact.payload;
    return { ...artifact, payload: relabelFigure(figure, labels) };
  } catch {
    return artifact;
  }
}
