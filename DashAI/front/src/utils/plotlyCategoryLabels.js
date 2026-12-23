import { getCategoryLabel, withoutFloatNoise } from "./floatNoise";

const LINE_BREAK = "<br>";
const EXTRA = "<extra>";
const PARTS_SEPARATOR = ", ";
const MARKER_KEYS = ["color", "size"];
const DIMENSION_TRACES = new Set(["parcats", "splom"]);

function toPlainArray(values) {
  if (values?.dtype !== "f8" || typeof values.bdata !== "string") return values;
  const bytes = Uint8Array.from(atob(values.bdata), (char) =>
    char.charCodeAt(0),
  );
  return Array.from(new Float64Array(bytes.buffer));
}

function parseHover(hovertemplate, columns) {
  const extraStart = hovertemplate.indexOf(EXTRA);
  const end = extraStart === -1 ? hovertemplate.length : extraStart;
  const parts = hovertemplate
    .slice(0, end)
    .split(LINE_BREAK)
    .map((text) => {
      const known = columns.find((column) => text.startsWith(`${column}=`));
      const cut = known === undefined ? text.indexOf("=") : known.length;
      return cut === -1
        ? { text }
        : { text, column: text.slice(0, cut), value: text.slice(cut + 1) };
    });
  return { parts, extra: hovertemplate.slice(end) };
}

function labelValues(values, labels) {
  if (!labels?.size || !Array.isArray(values)) return values;
  return values.map((value) =>
    typeof value === "string" ? getCategoryLabel(labels, value) : value,
  );
}

function cleanMarkerValues(values, labels) {
  const plain = toPlainArray(values);
  if (!Array.isArray(plain) || labels?.size === 0) return values;
  return plain.map((value) => {
    if (typeof value !== "number") return value;
    return labels
      ? Number(getCategoryLabel(labels, value))
      : withoutFloatNoise(value);
  });
}

function labelTrace(trace, columnLabels) {
  const labeled = { ...trace };
  let axisColumns = { x: trace.name, y: trace.name };

  if (typeof trace.hovertemplate === "string") {
    const { parts, extra } = parseHover(
      trace.hovertemplate,
      Object.keys(columnLabels),
    );
    const columnOf = (axis) =>
      parts.find((part) => part.value === `%{${axis}}`)?.column;
    axisColumns = { x: columnOf("x"), y: columnOf("y") };

    MARKER_KEYS.forEach((key) => {
      const column = columnOf(`marker.${key}`);
      if (column === undefined || !trace.marker?.[key]) return;
      labeled.marker = {
        ...labeled.marker,
        [key]: cleanMarkerValues(trace.marker[key], columnLabels[column]),
      };
    });

    const groups = parts.filter(
      (part) => part.value !== undefined && !part.value.includes("%{"),
    );
    const shownGroup = (part) =>
      getCategoryLabel(columnLabels[part.column], part.value);
    const nameGroups = groups
      .map((_, index) => groups.slice(0, index + 1))
      .find(
        (candidate) =>
          candidate.map((part) => part.value).join(PARTS_SEPARATOR) ===
          trace.name,
      );
    if (nameGroups) {
      labeled.name = nameGroups.map(shownGroup).join(PARTS_SEPARATOR);
    }
    labeled.hovertemplate =
      parts
        .map((part) =>
          groups.includes(part)
            ? `${part.column}=${shownGroup(part)}`
            : part.text,
        )
        .join(LINE_BREAK) + extra;
  }

  ["x", "y"].forEach((axis) => {
    if (axis in trace) {
      labeled[axis] = labelValues(trace[axis], columnLabels[axisColumns[axis]]);
    }
  });

  if (DIMENSION_TRACES.has(trace.type) && Array.isArray(trace.dimensions)) {
    labeled.dimensions = trace.dimensions.map((dimension) => {
      const labels = columnLabels[dimension.label];
      if (!labels) return dimension;
      const values =
        trace.type === "parcats"
          ? toPlainArray(dimension.values)
          : dimension.values;
      if (!Array.isArray(values)) return dimension;
      return {
        ...dimension,
        values:
          trace.type === "parcats"
            ? values.map((value) => getCategoryLabel(labels, value))
            : labelValues(values, labels),
      };
    });
  }
  return labeled;
}

function labelAnnotation(annotation, columnLabels) {
  const text = annotation?.text;
  if (typeof text !== "string") return annotation;
  const column = Object.keys(columnLabels).find((name) =>
    text.startsWith(`${name}=`),
  );
  if (column === undefined) return annotation;
  const value = text.slice(column.length + 1);
  return {
    ...annotation,
    text: `${column}=${getCategoryLabel(columnLabels[column], value)}`,
  };
}

export function labelFigureCategories(figure, columnLabels) {
  if (!columnLabels || !Array.isArray(figure?.data)) return figure;
  const annotations = figure.layout?.annotations;
  return {
    ...figure,
    data: figure.data.map((trace) => labelTrace(trace, columnLabels)),
    ...(Array.isArray(annotations) && {
      layout: {
        ...figure.layout,
        annotations: annotations.map((annotation) =>
          labelAnnotation(annotation, columnLabels),
        ),
      },
    }),
  };
}
