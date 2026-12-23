import {
  getCategoryLabel,
  getCategoryLabels,
  withoutFloatNoise,
} from "./floatNoise";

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
  const groups = parts.filter(
    (part) => part.value !== undefined && !part.value.includes("%{"),
  );
  return { parts, groups, extra: hovertemplate.slice(end) };
}

function getNameGroups(name, hoverGroups, legendTitle) {
  if (typeof name !== "string") return [];
  const fromHover = hoverGroups
    .map((_, index) => hoverGroups.slice(0, index + 1))
    .find(
      (candidate) =>
        candidate.map((part) => part.value).join(PARTS_SEPARATOR) === name,
    );
  if (fromHover) return fromHover;
  if (typeof legendTitle !== "string") return [];
  const columns = legendTitle.split(PARTS_SEPARATOR);
  const values = name.split(PARTS_SEPARATOR);
  if (columns.length !== values.length) return [];
  return columns.map((column, index) => ({ column, value: values[index] }));
}

function parseAnnotation(annotation, columns) {
  const text = annotation?.text;
  if (typeof text !== "string") return null;
  const column = columns.find((name) => text.startsWith(`${name}=`));
  if (column === undefined) return null;
  return { column, value: text.slice(column.length + 1) };
}

function getFloatGroupLabels(figure, columns, floatColumns) {
  const valuesByColumn = new Map(floatColumns.map((column) => [column, []]));
  const collect = (group) =>
    valuesByColumn.get(group?.column)?.push(group.value);

  figure.data.forEach((trace) => {
    if (typeof trace.hovertemplate !== "string") return;
    const { groups } = parseHover(trace.hovertemplate, columns);
    groups.forEach(collect);
    getNameGroups(
      trace.name,
      groups,
      figure.layout?.legend?.title?.text,
    ).forEach(collect);
  });
  if (Array.isArray(figure.layout?.annotations)) {
    figure.layout.annotations.forEach((annotation) =>
      collect(parseAnnotation(annotation, columns)),
    );
  }
  return Object.fromEntries(
    [...valuesByColumn]
      .filter(([, values]) => values.length > 0)
      .map(([column, values]) => [column, getCategoryLabels(values)]),
  );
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

function labelTrace(trace, columnLabels, columns, legendTitle) {
  const labeled = { ...trace };
  let axisColumns = { x: trace.name, y: trace.name };

  if (typeof trace.hovertemplate === "string") {
    const { parts, groups, extra } = parseHover(trace.hovertemplate, columns);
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

    const shownGroup = (part) =>
      getCategoryLabel(columnLabels[part.column], part.value);
    const nameGroups = getNameGroups(trace.name, groups, legendTitle);
    if (nameGroups.length > 0) {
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

function labelAnnotation(annotation, columnLabels, columns) {
  const group = parseAnnotation(annotation, columns);
  if (!group) return annotation;
  const { column, value } = group;
  return {
    ...annotation,
    text: `${column}=${getCategoryLabel(columnLabels[column], value)}`,
  };
}

export function labelFigureCategories(
  figure,
  categoryLabels,
  floatColumns = [],
) {
  if (!categoryLabels || !Array.isArray(figure?.data)) return figure;
  const columns = [...Object.keys(categoryLabels), ...floatColumns];
  const columnLabels = {
    ...getFloatGroupLabels(figure, columns, floatColumns),
    ...categoryLabels,
  };
  const annotations = figure.layout?.annotations;
  const legendTitle = figure.layout?.legend?.title?.text;
  return {
    ...figure,
    data: figure.data.map((trace) =>
      labelTrace(trace, columnLabels, columns, legendTitle),
    ),
    ...(Array.isArray(annotations) && {
      layout: {
        ...figure.layout,
        annotations: annotations.map((annotation) =>
          labelAnnotation(annotation, columnLabels, columns),
        ),
      },
    }),
  };
}
