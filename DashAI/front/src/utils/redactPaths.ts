const PATHS =
  /(["']?)((?:\b[A-Za-z]:[\\/]+|\\\\)(?:[^\\/\r\n"'<>|:*?]*[\\/]+)*)([^\s\\/"'<>|:*?]*)(["']?)|(^|[\s"'(=[])(["']?)(~?\/+(?:[^\s\\/"'<>|:*?]+\/+)+)([^\s\\/"'<>|:*?]*)(["']?)/gm;
const FILE_NAME = /[^.]\.[A-Za-z0-9]{1,8}$/;
const TRAILING = /[.,;!?)\]]+$/;
const GONE = String.fromCharCode(0xe000);
const LINE_START = new RegExp(`^[ \\t]*${GONE}[ \\t]*`, "gm");
const BEFORE_PUNCTUATION = new RegExp(
  `[ \\t]*${GONE}[ \\t]*(?=[.,;:!?)\\]]|$)`,
  "gm",
);
const INSIDE = new RegExp(`([ \\t]*)${GONE}([ \\t]*)`, "g");

const shortenPath = (open: string, last: string, close: string) => {
  const tail = last.match(TRAILING)?.[0] ?? "";
  const name = last.slice(0, last.length - tail.length);
  if (FILE_NAME.test(name)) return `${open}${name}${tail}${close}`;
  const quoted = open !== "" && open === close;
  return quoted ? `${GONE}${tail}` : `${open}${GONE}${tail}${close}`;
};

const tidy = (text: string) =>
  text
    .replace(LINE_START, "")
    .replace(BEFORE_PUNCTUATION, "")
    .replace(INSIDE, (_match, before: string, after: string) =>
      before || after ? " " : "",
    );

export default function redactPaths(text: string): string {
  if (typeof text !== "string") return text;
  const shortened = text.replace(
    PATHS,
    (
      _match: string,
      open: string | undefined,
      drive: string | undefined,
      last: string,
      close: string,
      lead: string,
      posixOpen: string,
      _posix: string,
      posixLast: string,
      posixClose: string,
    ) => {
      if (drive !== undefined) return shortenPath(open ?? "", last, close);
      if (posixOpen === "" && /["']/.test(lead)) {
        return shortenPath(lead, posixLast, posixClose);
      }
      return lead + shortenPath(posixOpen, posixLast, posixClose);
    },
  );
  return shortened.includes(GONE) ? tidy(shortened) : shortened;
}
