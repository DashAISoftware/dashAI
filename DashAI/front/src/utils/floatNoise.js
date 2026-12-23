const SAFE_DIGITS = 15;
const PLAIN_DECIMAL = /^-?(0|[1-9]\d*)\.\d+$/;
const WHOLE_AS_DECIMAL = /^(-?\d+)\.0$/;

export function withoutFloatNoise(value) {
  if (typeof value !== "number" || Number.isInteger(value)) return value;
  return Number(value.toPrecision(SAFE_DIGITS));
}

export function withoutFloatNoiseText(text) {
  if (typeof text !== "string" || !PLAIN_DECIMAL.test(text)) return text;
  const number = Number(text);
  if (String(number) !== text) return text;
  return String(withoutFloatNoise(number));
}

export function getCategoryLabels(categories) {
  const texts = new Set(
    (categories ?? []).filter((category) => category != null).map(String),
  );
  const labels = new Map();
  const shownCounts = new Map();
  texts.forEach((text) => {
    const shown = withoutFloatNoiseText(text);
    if (shown !== text) labels.set(text, shown);
    const look = shown.replace(WHOLE_AS_DECIMAL, "$1");
    shownCounts.set(look, (shownCounts.get(look) ?? 0) + 1);
  });
  const collides = [...labels.values()].some(
    (shown) => shownCounts.get(shown) > 1,
  );
  return collides ? new Map() : labels;
}

export function getCategoryLabel(labels, value) {
  if (value == null) return value;
  const text = String(value);
  return labels?.get(text) ?? text;
}

function columnsOfType(columnTypes, type) {
  return Object.entries(columnTypes ?? {}).filter(
    ([, info]) => (info?.type ?? info) === type,
  );
}

export function getColumnCategoryLabels(columnTypes) {
  return Object.fromEntries(
    columnsOfType(columnTypes, "Categorical").map(([column, info]) => [
      column,
      getCategoryLabels(info?.categories),
    ]),
  );
}

export function getFloatColumns(columnTypes) {
  return columnsOfType(columnTypes, "Float").map(([column]) => column);
}
