export function getNextAvailableName(name, existingDatasets) {
  const existingNames = new Set(existingDatasets.map((d) => d.name));
  let i = 1;
  while (existingNames.has(`${name} (${i})`)) i++;
  return `${name} (${i})`;
}

// Turns a display text (e.g. a translated model or task name) into a name
// base: accents are stripped, punctuation other than "_" and "-" is dropped
// and whitespace runs become a single "_", so "Árbol de Decisión" becomes
// "Arbol_de_Decision" and "K-Vecinos (KNN)" becomes "K-Vecinos_KNN".
export function toNameBase(text) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^\p{L}\p{N}_\s-]/gu, " ")
    .trim()
    .replace(/\s+/g, "_");
}

export function toDisplayNameBase(text) {
  const base = text
    .replace(/\s*[(\uff08][^()\uff08\uff09]*[)\uff09]\s*$/u, "")
    .replace(/\s+/g, " ")
    .trim();
  return base || text.trim();
}

export function toSentenceCase(text, language = "") {
  const locale = language || undefined;
  const keepCase = /^de\b/i.test(language);
  const sentence = text
    .split(" ")
    .map((word, index) =>
      index > 0 && !keepCase && /^\p{Lu}\p{Ll}+$/u.test(word)
        ? word.toLocaleLowerCase(locale)
        : word,
    )
    .join(" ");
  return sentence.charAt(0).toLocaleUpperCase(locale) + sentence.slice(1);
}

export function generateSequentialName({
  base,
  items = [],
  getName = (item) => item.name,
  filter = () => true,
  allowExtension = false, // Whether to allow file extensions (e.g., .json) in the name
  startAt = 1,
  spaced = false,
}) {
  const nameBase = spaced ? toDisplayNameBase(base) : toNameBase(base);
  const separator = spaced ? " " : "_";
  const escapedBase = nameBase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const extPart = allowExtension ? "(?:\\.[^.]+)?" : "";
  const regex = new RegExp(`^${escapedBase}${separator}(\\d+)${extPart}$`, "i");

  const numbers = items
    .filter(filter)
    .map((item) => {
      const name = getName(item) || "";
      const match = name.match(regex);
      return match ? parseInt(match[1], 10) : null;
    })
    .filter((n) => n !== null);

  const max = numbers.length ? Math.max(...numbers) : startAt - 1;
  const next = max + 1;

  const generatedName = `${nameBase}${separator}${next}`;

  return {
    defaultName: generatedName,
    placeholderName: generatedName,
  };
}
