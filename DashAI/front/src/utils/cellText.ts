const SAFE_DIGITS = 15;

export default function cellText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number" && !Number.isInteger(value)) {
    return String(Number(value.toPrecision(SAFE_DIGITS)));
  }
  return String(value);
}
