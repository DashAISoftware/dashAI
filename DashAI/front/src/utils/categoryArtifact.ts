import cellText, { categoryLabel, type CategoryLabel } from "./cellText";

type Labels = Record<string, CategoryLabel | undefined>;

interface Trace {
  [key: string]: unknown;
  hovertemplate?: unknown;
  name?: unknown;
  dimensions?: unknown;
  marker?: unknown;
}

interface Figure {
  data?: Trace[];
  layout?: Record<string, unknown>;
}

const AXES = ["x", "y"];
const MARKER_VALUES = ["color", "size"];
const LINE = "<br>";
const NAME_SEPARATOR = ", ";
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

function plainNumbers(values: unknown): unknown {
  const { dtype, bdata } = (values ?? {}) as {
    dtype?: string;
    bdata?: string;
  };
  if (dtype !== "f8" || typeof bdata !== "string") return values;
  const bytes = Uint8Array.from(atob(bdata), (char) => char.charCodeAt(0));
  return Array.from(new Float64Array(bytes.buffer));
}

function cleanMarker(trace: Trace, labels: Labels): unknown {
  const marker = trace.marker as Record<string, unknown> | undefined;
  if (!marker) return marker;
  const next = { ...marker };
  const lines = hoverLines(trace);
  MARKER_VALUES.forEach((key) => {
    const line = lines.find((text) => text.endsWith(`=%{marker.${key}}`));
    const values = plainNumbers(marker[key]);
    if (line === undefined || !Array.isArray(values)) return;
    const label = labels[line.slice(0, line.lastIndexOf("="))] ?? cellText;
    next[key] = values.map((value) =>
      typeof value === "number" ? Number(label(value)) : value,
    );
  });
  return next;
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

function nameGroups(trace: Trace, layout: Record<string, unknown>) {
  const title = (layout.legend as { title?: { text?: unknown } } | undefined)
    ?.title?.text;
  if (typeof title !== "string" || typeof trace.name !== "string") return null;
  const columns = title.split(NAME_SEPARATOR);
  const values = trace.name.split(NAME_SEPARATOR);
  const lines = hoverLines(trace);
  if (
    columns.length !== values.length ||
    !columns.every((name) => lines.some((line) => line.startsWith(`${name}=`)))
  ) {
    return null;
  }
  return columns.map((column, index) => ({ column, value: values[index] }));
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
  if (trace.marker) next.marker = cleanMarker(trace, labels);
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
    const named = nameGroups(trace, layout);
    if (named) {
      next.name = named
        .map(({ column, value }) => labels[column]?.(value) ?? value)
        .join(NAME_SEPARATOR);
    } else if (typeof trace.name === "string") {
      next.name = trace.name
        .split(NAME_SEPARATOR)
        .map((piece) => {
          const index = groups.findIndex(({ value }) => value === piece);
          return index < 0 ? piece : groups.splice(index, 1)[0].text;
        })
        .join(NAME_SEPARATOR);
    }
  }
  return next;
}

function floatGroupLabels(figure: Figure, floatColumns: string[]): Labels {
  const annotations = figure.layout?.annotations;
  const lines = [
    ...(figure.data ?? []).flatMap(hoverLines),
    ...(Array.isArray(annotations) ? annotations : []).map(({ text }) => text),
  ].filter((line): line is string => typeof line === "string");
  const named = (figure.data ?? []).flatMap(
    (trace) => nameGroups(trace, figure.layout ?? {}) ?? [],
  );
  return Object.fromEntries(
    floatColumns.map((column) => [
      column,
      categoryLabel([
        ...lines
          .filter((line) => line.startsWith(`${column}=`))
          .map((line) => line.slice(column.length + 1))
          .filter((value) => !value.startsWith("%{")),
        ...named
          .filter((group) => group.column === column)
          .map(({ value }) => value),
      ]),
    ]),
  );
}

export function relabelFigure<T extends Figure>(
  figure: T,
  categories: Labels,
  floatColumns: string[] = [],
): T {
  if (!Array.isArray(figure?.data)) return figure;
  const labels: Labels = Object.assign(
    Object.create(null),
    floatGroupLabels(figure, floatColumns),
    categories,
  );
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
>(artifact: T, labels: Labels, floatColumns: string[] = []): T {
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
    return {
      ...artifact,
      payload: relabelFigure(figure, labels, floatColumns),
    };
  } catch {
    return artifact;
  }
}
