/**
 * Write and read a text value in a single-line input without losing any of it.
 *
 * A single-line input cannot hold a line break, and a space or an empty text
 * look like nothing. The items of a list of texts, such as the separators a
 * chunker splits on, are often exactly that. So the input shows an escaped
 * form: a line break is written `\n`, a tab `\t`, a carriage return `\r` and a
 * backslash `\\`. Any other backslash is kept as it is.
 *
 * `unescapeText(escapeText(value)) === value` for every string, so a value
 * read into the input and back is the same value.
 */

const ESCAPES = { "\\": "\\\\", "\n": "\\n", "\t": "\\t", "\r": "\\r" };
const UNESCAPES = { "\\": "\\", n: "\n", t: "\t", r: "\r" };

/**
 * Turn a text into the form the input shows.
 *
 * @param {string} value the text as it is stored
 * @returns {string} the text with line breaks, tabs, carriage returns and
 *   backslashes escaped
 */
export function escapeText(value) {
  let escaped = "";
  for (const char of String(value ?? "")) {
    escaped += ESCAPES[char] ?? char;
  }
  return escaped;
}

/**
 * Turn what the user typed into the text to store.
 *
 * `\n`, `\t`, `\r` and `\\` become the character they name. A backslash
 * followed by anything else, or at the end, stays a backslash, so a half
 * typed escape never loses a character.
 *
 * @param {string} typed the text in the input
 * @returns {string} the text to store
 */
export function unescapeText(typed) {
  const text = String(typed ?? "");
  let value = "";
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    const next = text[i + 1];
    if (char === "\\" && next !== undefined && next in UNESCAPES) {
      value += UNESCAPES[next];
      i += 1;
    } else {
      value += char;
    }
  }
  return value;
}

const VISIBLE = { " ": "␣", "\n": "↵", "\t": "→", "\r": "␍" };

/**
 * Show a text whose whitespace would otherwise be invisible.
 *
 * Only a text that is empty, is all whitespace, or starts or ends with
 * whitespace needs it: a plain word reads well as it is.
 *
 * @param {string} value the text as it is stored
 * @returns {{empty: boolean, shown: string}|null} `empty` for an empty text,
 *   otherwise the text with each whitespace character drawn as a symbol
 *   (space ␣, line break ↵, tab →, carriage return ␍, any other ·); null
 *   when the text needs no marker
 */
export function visibleWhitespace(value) {
  const text = String(value ?? "");
  if (text === "") return { empty: true, shown: "" };
  if (!/^\s|\s$/.test(text)) return null;
  const shown = text.replace(/\s/g, (char) => VISIBLE[char] ?? "·");
  return { empty: false, shown };
}
