export type NumberValue = number | string | null | undefined;

const TYPABLE = /^[+-]?\d*\.?\d*(e[+-]?\d*)?$/i;

const decimalsOf = (value: number): number => {
  const [mantissa, exponent = "0"] = String(value).split("e");
  const fraction = mantissa.split(".")[1]?.length ?? 0;
  return Math.max(0, fraction - Number(exponent));
};

export function toDecimalText(value: NumberValue): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "";
  return String(value);
}

export function cleanDecimalText(typed: string): string | null {
  const text = typed.trim().replace(",", ".");
  return TYPABLE.test(text) ? text : null;
}

export function decimalValue(text: string): string {
  return text !== "" && Number.isFinite(Number(text))
    ? String(Number(text))
    : "";
}

export function isSameDecimal(text: string, value: NumberValue): boolean {
  const typed = decimalValue(text);
  const current = toDecimalText(value);
  if (typed === "" || current === "") return typed === current;
  return Number(typed) === Number(current);
}

export function stepDecimal(
  text: string,
  direction: 1 | -1,
  { step, min, max }: { step?: number; min?: number; max?: number },
): string {
  const increment = step && step > 0 ? step : 1;
  const current = Number(decimalValue(text) || 0);
  const digits = Math.min(
    100,
    Math.max(decimalsOf(current), decimalsOf(increment)),
  );
  let next = Number((current + direction * increment).toFixed(digits));
  if (min !== undefined) next = Math.max(min, next);
  if (max !== undefined) next = Math.min(max, next);
  return toDecimalText(next);
}
