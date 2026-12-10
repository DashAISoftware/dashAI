export function toMarkdownText(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) {
    return value.filter((part) => typeof part === "string").join("");
  }
  return "";
}
