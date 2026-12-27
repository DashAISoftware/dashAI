import { Box } from "@mui/material";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { CitationChip } from "./textMessage/CitationChip";
import { CitedChunkDialog } from "./textMessage/CitedChunkDialog";
import ReasoningToggle from "./textMessage/ReasoningToggle";
import { markdownComponents } from "./textMessage/markdownComponents";
import {
  CITATION_NODE_NAME,
  buildCitationTargets,
  remarkCitations,
} from "./citations";

// A complete reasoning block: an opening <think ...> or <thinking ...> tag
// paired with its own closing tag. Only complete pairs are recognised, so a
// tag that is still streaming stays ordinary text and never hides the reply.
// Groups: 1 opening tag, 2 tag name, 3 body, 4 closing tag.
const REASONING_BLOCK = /(<(think|thinking)\b[^<>]*>)([\s\S]*?)(<\/\2\s*>)/gi;

// The fence that opens a fenced code block on `line`, if any: the character
// that must close it and its length, since a closing fence is at least as long.
const openingFence = (line) => {
  let normalized = line;
  let quoteDepth = 0;
  let quotePrefix = /^ {0,3}> ?/.exec(normalized);
  while (quotePrefix) {
    normalized = normalized.slice(quotePrefix[0].length);
    quoteDepth += 1;
    quotePrefix = /^ {0,3}> ?/.exec(normalized);
  }
  const listPrefix = /^ {0,3}(?:[-+*]|\d+[.)]) +/.exec(normalized);
  if (listPrefix) {
    normalized = `  ${normalized.slice(listPrefix[0].length)}`;
  }
  const match = /^ {0,3}(`{3,}|~{3,})(.*)$/.exec(normalized);
  // A backtick fence's info string cannot hold backticks (CommonMark).
  if (!match || (match[1][0] === "`" && match[2].includes("`"))) {
    return null;
  }
  return { char: match[1][0], length: match[1].length, quoteDepth };
};

// Whether `line` closes `fence`: the same character, at least as long, and
// followed by nothing but whitespace.
const closingFence = (line, fence) => {
  let normalized = line;
  for (let depth = 0; depth < fence.quoteDepth; depth += 1) {
    const quotePrefix = /^ {0,3}> ?/.exec(normalized);
    if (!quotePrefix) {
      return false;
    }
    normalized = normalized.slice(quotePrefix[0].length);
  }
  const match = /^ {0,3}(`{3,}|~{3,})\s*$/.exec(normalized);
  return (
    match !== null &&
    match[1][0] === fence.char &&
    match[1].length >= fence.length
  );
};

// The [start, end) ranges of the fenced code blocks of a Markdown source. An
// unclosed fence runs to the end of the message, as Markdown reads it.
const fencedRanges = (source) => {
  const ranges = [];
  let offset = 0;
  let fence = null;
  for (const line of source.split("\n")) {
    const start = offset;
    offset += line.length + 1;
    if (fence === null) {
      const opened = openingFence(line);
      if (opened !== null) {
        fence = { ...opened, start };
      }
    } else if (closingFence(line, fence)) {
      ranges.push([fence.start, start + line.length]);
      fence = null;
    }
  }
  if (fence !== null) {
    ranges.push([fence.start, source.length]);
  }
  return ranges;
};

// The end of the first run of exactly `length` backticks in [from, to), or null
// when no matching delimiter exists.
const closingBackticks = (source, from, to, length) => {
  const signposts = /`+/g;
  signposts.lastIndex = from;
  let match = signposts.exec(source);
  while (match !== null && match.index < to) {
    if (match[0].length === length) {
      return match.index + match[0].length;
    }
    match = signposts.exec(source);
  }
  return null;
};

// The [start, end) ranges of the inline `code spans` of a region that holds no
// fenced block, so an unmatched backtick stays literal text.
const inlineCodeRanges = (source, from, to) => {
  const ranges = [];
  const runs = /`+/g;
  let cursor = from;
  while (cursor < to) {
    runs.lastIndex = cursor;
    const open = runs.exec(source);
    if (open === null || open.index >= to) {
      break;
    }
    const contentStart = open.index + open[0].length;
    const end = closingBackticks(source, contentStart, to, open[0].length);
    if (end === null) {
      cursor = contentStart;
      continue;
    }
    ranges.push([open.index, end]);
    cursor = end;
  }
  return ranges;
};

// The [start, end) ranges of a Markdown source that reasoning tags must not be
// read from: fenced blocks and inline code spans, in document order.
const codeRanges = (source) => {
  const ranges = [];
  let cursor = 0;
  for (const [start, end] of fencedRanges(source)) {
    ranges.push(...inlineCodeRanges(source, cursor, start), [start, end]);
    cursor = end;
  }
  ranges.push(...inlineCodeRanges(source, cursor, source.length));
  return ranges;
};

// Replaces every protected character with a placeholder of the same length, so
// tag positions still map to the original message while code stops reading as
// a tag.
const maskRanges = (source, ranges) => {
  const characters = source.split("");
  for (const [start, end] of ranges) {
    characters.fill("\u0000", start, end);
  }
  return characters.join("");
};

// Splits a message into ordered segments: `reasoning` text from complete
// <think ...>...</think ...> pairs and the `answer` Markdown between them.
// Nothing is reordered or joined, an incomplete tag stays ordinary text, and
// non-string data is returned untouched as a single answer.
export const splitReasoning = (message) => {
  if (typeof message !== "string") {
    return [{ type: "answer", text: message }];
  }

  const masked = maskRanges(message, codeRanges(message));
  const segments = [];
  let cursor = 0;

  for (const match of masked.matchAll(REASONING_BLOCK)) {
    const [whole, opening, , , closing] = match;
    const start = match.index;
    const end = start + whole.length;

    const answer = message.slice(cursor, start);
    if (answer !== "") {
      segments.push({ type: "answer", text: answer });
    }

    // Read from the original message, so code inside the block keeps its bytes.
    const reasoning = message
      .slice(start + opening.length, end - closing.length)
      .trim();
    if (reasoning !== "") {
      segments.push({ type: "reasoning", text: reasoning });
    }

    cursor = end;
  }

  const rest = message.slice(cursor);
  if (rest !== "") {
    segments.push({ type: "answer", text: rest });
  }
  return segments;
};

// Whether a segment is worth rendering: reasoning text is already trimmed and a
// blank answer fragment is skipped. Non-string data is rendered as it arrived.
const hasVisibleContent = (segment) =>
  segment.type === "reasoning" ||
  typeof segment.text !== "string" ||
  segment.text.trim() !== "";

const remarkPlugins = [remarkGfm];

/**
 * One chat text message rendered as markdown.
 *
 * For RAG answers, ``references`` (the message's referenceOutput) turns the
 * "[n]" markers that match a chunk into citation chips. Without it, or for
 * markers with no matching chunk, the text renders as plain markdown.
 *
 * @param {object} props
 * @param {string} props.message - The markdown text.
 * @param {boolean} [props.isUser] - Keeps the text as written.
 * @param {object|null} [props.references] - The RAG referenceOutput dictionary.
 * @returns {JSX.Element} The message.
 */
export function TextMessage({ message, isUser = false, references = null }) {
  const { t } = useTranslation("generative");
  const [activeChunk, setActiveChunk] = useState(null);
  // Reasoning tags only come from the model, so a user message is kept as
  // written. Segments render in their original order.
  const segments = (
    isUser ? [{ type: "answer", text: message }] : splitReasoning(message)
  ).filter(hasVisibleContent);

  const referencesKey = JSON.stringify(references ?? null);
  const targets = useMemo(
    () => buildCitationTargets(JSON.parse(referencesKey)),
    [referencesKey],
  );
  const answerPlugins = useMemo(
    () =>
      targets.size > 0
        ? [...remarkPlugins, remarkCitations(new Set(targets.keys()))]
        : remarkPlugins,
    [targets],
  );
  const answerComponents = useMemo(
    () => ({
      ...markdownComponents,
      [CITATION_NODE_NAME]: ({ citationNumber }) => {
        const target = targets.get(citationNumber);
        if (!target) return `[${citationNumber}]`;
        return (
          <CitationChip
            citationNumber={citationNumber}
            chunk={target.chunk}
            onOpen={() => setActiveChunk(target.chunk)}
          />
        );
      },
    }),
    [targets],
  );

  return (
    <Box
      sx={{
        color: "text.primary",
        fontSize: "body1.fontSize",
        lineHeight: 1.6,
        overflowWrap: "anywhere",
        "& strong": { fontWeight: 600 },
      }}
    >
      {segments.map((segment, index) =>
        segment.type === "reasoning" ? (
          <ReasoningToggle
            key={`reasoning-${index}`}
            text={segment.text}
            label={t("textMessage.reasoning")}
          />
        ) : (
          <Markdown
            key={`answer-${index}`}
            remarkPlugins={answerPlugins}
            components={answerComponents}
          >
            {segment.text}
          </Markdown>
        ),
      )}
      <CitedChunkDialog
        open={activeChunk !== null}
        onClose={() => setActiveChunk(null)}
        chunk={activeChunk}
      />
    </Box>
  );
}
