const SAFE_DIGITS = 15;

export function withoutFloatNoise(value) {
  if (typeof value !== "number" || Number.isInteger(value)) return value;
  return Number(value.toPrecision(SAFE_DIGITS));
}
