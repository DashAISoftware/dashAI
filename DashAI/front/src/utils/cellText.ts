const SAFE_DIGITS = 15;

export default function cellText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number" && !Number.isInteger(value)) {
    return String(Number(value.toPrecision(SAFE_DIGITS)));
  }
  return String(value);
}

export type CategoryLabel = (value: unknown) => string;

const PLAIN_DECIMAL = /^-?(0|[1-9]\d*)\.\d+$/;

function withoutTextNoise(text: string): string {
  if (!PLAIN_DECIMAL.test(text)) return text;
  const number = Number(text);
  return String(number) === text ? cellText(number) : text;
}

export function categoryLabel(categories: unknown[]): CategoryLabel {
  const labels = new Map<string, string>();
  categories.forEach((category) => {
    if (category === null || category === undefined) return;
    const text = String(category);
    labels.set(text, withoutTextNoise(text));
  });
  if (new Set(labels.values()).size < labels.size) {
    return (value) =>
      value === null || value === undefined ? "" : String(value);
  }
  return (value) => labels.get(String(value)) ?? cellText(value);
}

interface CategoricalType {
  type?: string;
  categories?: unknown[];
}

export function categoryLabels(
  columnTypes: Record<string, unknown> | null | undefined,
): Record<string, CategoryLabel> {
  const labels: Record<string, CategoryLabel> = Object.create(null);
  Object.entries(columnTypes ?? {}).forEach(([column, info]) => {
    const { type, categories } = (info ?? {}) as CategoricalType;
    if (type === "Categorical" && Array.isArray(categories)) {
      labels[column] = categoryLabel(categories);
    }
  });
  return labels;
}
