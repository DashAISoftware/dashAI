/**
 * Inline citation markers in RAG answers.
 *
 * The backend numbers the retrieved chunks from 1 and the generated answer
 * cites them as "[n]" right after the claim they support. The helpers here turn
 * those markers into citation chips, mirroring DashAI/back/models/RAG/citations.py.
 */

// A run of one or more adjacent markers such as "[1]" or "[1][3]". Group 1 is
// the character before the run (or the start of the text), which must not be a
// word character, ")" or "]", so code-like indexing such as "a[0]" or
// "arr[1][2]" stays plain text. This is the backend lookbehind written as a
// captured prefix, because lookbehind is not supported by older WebKit builds.
const CITATION_RUN_PATTERN = /(^|[^\p{L}\p{N}_)\]])((?:\[[0-9]+\])+)/gu;
const CITATION_NUMBER_PATTERN = /\[([0-9]+)\]/g;
const CITATION_PREFIX_GROUP = 1;
const CITATION_RUN_GROUP = 2;
const CITATION_NUMBER_GROUP = 1;

const CITATION_EXCERPT_MAX_LENGTH = 200;
const ELLIPSIS = "…";
const ESCAPED_NEWLINE_PATTERN = /\\n/g;
const WHITESPACE_PATTERN = /\s+/g;
const DOCUMENT_NAME_GROUP_PREFIX = "name:";

// The markdown node that carries a citation chip through react-markdown. It is
// rendered as an element with this name, mapped to a component by the caller.
export const CITATION_NODE_NAME = "citation";
const CITATION_NODE_PROPERTY = "citationNumber";
const TEXT_NODE_TYPE = "text";

/** One chunk cited by an answer, as stored in a message's referenceOutput. */
export interface CitationReference {
  document_id: number | null;
  document_name?: string | null;
  document_position?: number | null;
  text: string;
  page?: number | null;
  /** 1-based number the answer uses for this chunk. Absent on older messages. */
  citation_number?: number;
}

/** A reference together with its key in the referenceOutput dictionary. */
export type ReferenceChunk = CitationReference & { key: string };

/** The referenceOutput dictionary keyed by "{document_id}_{position}". */
export type ReferenceMap = Record<string, CitationReference>;

/** Where a citation number points: the chunk and the document group it is in. */
export interface CitationTarget {
  groupKey: string;
  chunk: ReferenceChunk;
}

export interface TextSegment {
  type: "text";
  value: string;
}

export interface CitationSegment {
  type: "citation";
  number: number;
}

export type MessageSegment = TextSegment | CitationSegment;

interface MdastNode {
  type: string;
  value?: string;
  children?: MdastNode[];
  data?: Record<string, unknown>;
}

function requireMatchIndex(match: RegExpMatchArray): number {
  if (match.index === undefined) {
    throw new Error("A matchAll result always carries its index.");
  }
  return match.index;
}

/**
 * Split text into plain text and citation segments.
 *
 * Only markers whose number is in ``citableNumbers`` become citation segments.
 * Any other marker stays inside the surrounding text, so an unknown number or
 * a message without citation data renders exactly as plain text.
 *
 * @param text - The text to split, such as one markdown text node.
 * @param citableNumbers - Citation numbers that have a matching chunk.
 * @returns The segments in order. Empty for empty text.
 */
export function splitCitationSegments(
  text: string,
  citableNumbers: ReadonlySet<number>,
): MessageSegment[] {
  const segments: MessageSegment[] = [];
  let plainStart = 0;

  for (const run of text.matchAll(CITATION_RUN_PATTERN)) {
    const runStart = requireMatchIndex(run) + run[CITATION_PREFIX_GROUP].length;
    for (const marker of run[CITATION_RUN_GROUP].matchAll(
      CITATION_NUMBER_PATTERN,
    )) {
      const number = Number(marker[CITATION_NUMBER_GROUP]);
      if (!citableNumbers.has(number)) continue;

      const markerStart = runStart + requireMatchIndex(marker);
      if (markerStart > plainStart) {
        segments.push({
          type: "text",
          value: text.slice(plainStart, markerStart),
        });
      }
      segments.push({ type: "citation", number });
      plainStart = markerStart + marker[0].length;
    }
  }

  if (plainStart < text.length) {
    segments.push({ type: "text", value: text.slice(plainStart) });
  }
  return segments;
}

/**
 * The key a chunk is grouped under: its document, or its document name when
 * the document no longer exists.
 *
 * @param key - The chunk's key in the referenceOutput dictionary.
 * @param reference - The chunk.
 * @returns The group key shared by every chunk of the same document.
 */
export function getReferenceGroupKey(
  key: string,
  reference: CitationReference,
): string {
  if (reference.document_id != null) {
    return String(reference.document_id);
  }
  return `${DOCUMENT_NAME_GROUP_PREFIX}${reference.document_name ?? key}`;
}

/**
 * Group the chunks of an answer by document.
 *
 * @param references - The referenceOutput dictionary, if the message has one.
 * @returns The chunks of each document, keyed by group key.
 */
export function groupReferencesByDocument(
  references: ReferenceMap | null | undefined,
): Record<string, ReferenceChunk[]> {
  const groups: Record<string, ReferenceChunk[]> = {};
  for (const [key, reference] of Object.entries(references ?? {})) {
    const groupKey = getReferenceGroupKey(key, reference);
    if (!groups[groupKey]) {
      groups[groupKey] = [];
    }
    groups[groupKey].push({ key, ...reference });
  }
  return groups;
}

/**
 * Map each citation number to the chunk it refers to.
 *
 * Chunks without a citation_number (older messages) are left out, so markers
 * in those messages have no target and render as plain text.
 *
 * @param references - The referenceOutput dictionary, if the message has one.
 * @returns The target of every citation number that has a chunk.
 */
export function buildCitationTargets(
  references: ReferenceMap | null | undefined,
): Map<number, CitationTarget> {
  const targets = new Map<number, CitationTarget>();
  for (const [key, reference] of Object.entries(references ?? {})) {
    const number = reference.citation_number;
    if (typeof number !== "number" || targets.has(number)) continue;
    targets.set(number, {
      groupKey: getReferenceGroupKey(key, reference),
      chunk: { key, ...reference },
    });
  }
  return targets;
}

/**
 * A short single-line excerpt of a chunk for a tooltip.
 *
 * @param text - The chunk text, which may contain escaped newlines.
 * @param maxLength - The longest excerpt returned before the ellipsis.
 * @returns The flattened excerpt, truncated with an ellipsis when too long.
 */
export function getChunkExcerpt(
  text: string,
  maxLength: number = CITATION_EXCERPT_MAX_LENGTH,
): string {
  const flattened = text
    .replace(ESCAPED_NEWLINE_PATTERN, " ")
    .replace(WHITESPACE_PATTERN, " ")
    .trim();
  if (flattened.length <= maxLength) return flattened;
  return `${flattened.slice(0, maxLength).trimEnd()}${ELLIPSIS}`;
}

function toMarkdownNodes(
  value: string,
  citableNumbers: ReadonlySet<number>,
): MdastNode[] {
  return splitCitationSegments(value, citableNumbers).map((segment) => {
    if (segment.type === "text") {
      return { type: TEXT_NODE_TYPE, value: segment.value };
    }
    return {
      type: CITATION_NODE_NAME,
      data: {
        hName: CITATION_NODE_NAME,
        hProperties: { [CITATION_NODE_PROPERTY]: segment.number },
      },
      children: [{ type: TEXT_NODE_TYPE, value: `[${segment.number}]` }],
    };
  });
}

function replaceTextNodes(
  node: MdastNode,
  citableNumbers: ReadonlySet<number>,
): void {
  if (!node.children) return;
  node.children = node.children.flatMap((child) => {
    if (child.type !== TEXT_NODE_TYPE || child.value === undefined) {
      replaceTextNodes(child, citableNumbers);
      return [child];
    }
    const replaced = toMarkdownNodes(child.value, citableNumbers);
    const isPlain =
      replaced.length === 1 && replaced[0].type === TEXT_NODE_TYPE;
    return isPlain ? [child] : replaced;
  });
}

/**
 * A remark plugin for react-markdown that turns citation markers into citation
 * nodes. Only text nodes are split, so code spans and code blocks are never
 * touched.
 *
 * @param citableNumbers - Citation numbers that have a matching chunk.
 * @returns The remark attacher to pass in remarkPlugins.
 */
export function remarkCitations(citableNumbers: ReadonlySet<number>) {
  return () => (tree: MdastNode) => {
    replaceTextNodes(tree, citableNumbers);
  };
}
