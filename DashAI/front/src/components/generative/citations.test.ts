import {
  CITATION_NODE_NAME,
  buildCitationTargets,
  getChunkExcerpt,
  groupReferencesByDocument,
  remarkCitations,
  splitCitationSegments,
  type ReferenceMap,
} from "./citations";

const ALL_CITABLE = new Set([1, 2, 3]);

const references: ReferenceMap = {
  "7_0": {
    document_id: 7,
    document_name: "paper.pdf",
    document_position: 0,
    text: "First chunk",
    page: 3,
    citation_number: 1,
  },
  "7_1": {
    document_id: 7,
    document_name: "paper.pdf",
    document_position: 1,
    text: "Second chunk",
    page: null,
    citation_number: 2,
  },
  "name:gone.txt": {
    document_id: null,
    document_name: "gone.txt",
    document_position: 0,
    text: "Deleted document chunk",
    page: null,
    citation_number: 3,
  },
};

describe("splitCitationSegments", () => {
  test("splits text around a single marker", () => {
    expect(
      splitCitationSegments("Paris is big [1] and old.", ALL_CITABLE),
    ).toEqual([
      { type: "text", value: "Paris is big " },
      { type: "citation", number: 1 },
      { type: "text", value: " and old." },
    ]);
  });

  test("keeps adjacent markers as separate citations without text between", () => {
    expect(splitCitationSegments("Claim.[1][3]", ALL_CITABLE)).toEqual([
      { type: "text", value: "Claim." },
      { type: "citation", number: 1 },
      { type: "citation", number: 3 },
    ]);
  });

  test("returns an empty list for empty text", () => {
    expect(splitCitationSegments("", ALL_CITABLE)).toEqual([]);
  });

  test.each([
    ["an index after a word", "a[0] is the first"],
    ["a chained index after a word", "arr[1][2] is a cell"],
    ["an index after a closing parenthesis", "f(x)[1] is plain"],
    ["an index after a closing bracket", "x[1][2] is plain"],
  ])("leaves %s as plain text", (_, text) => {
    const citable = new Set([0, 1, 2]);
    expect(splitCitationSegments(text, citable)).toEqual([
      { type: "text", value: text },
    ]);
  });

  test("reads a marker after punctuation or an opening bracket as a citation", () => {
    expect(splitCitationSegments("(see [2])", ALL_CITABLE)).toEqual([
      { type: "text", value: "(see " },
      { type: "citation", number: 2 },
      { type: "text", value: ")" },
    ]);
  });

  test("keeps a marker with no matching chunk as plain text inside a run", () => {
    expect(splitCitationSegments("Fact.[1][9]", new Set([1]))).toEqual([
      { type: "text", value: "Fact." },
      { type: "citation", number: 1 },
      { type: "text", value: "[9]" },
    ]);
  });

  test("returns plain text when no citation numbers are citable", () => {
    expect(splitCitationSegments("Fact.[1]", new Set())).toEqual([
      { type: "text", value: "Fact.[1]" },
    ]);
  });
});

describe("buildCitationTargets", () => {
  test("maps each citation number to its chunk and document group", () => {
    const targets = buildCitationTargets(references);
    expect(targets.get(1)).toEqual({
      groupKey: "7",
      chunk: { key: "7_0", ...references["7_0"] },
    });
    expect(targets.get(3)?.groupKey).toBe("name:gone.txt");
    expect(targets.has(4)).toBe(false);
  });

  test("leaves out chunks without a citation_number (older messages)", () => {
    const legacy: ReferenceMap = {
      "7_0": {
        document_id: 7,
        document_name: "paper.pdf",
        document_position: 0,
        text: "Old chunk",
        page: null,
      },
    };
    expect(buildCitationTargets(legacy).size).toBe(0);
  });

  test("returns no targets when there are no references", () => {
    expect(buildCitationTargets(null).size).toBe(0);
    expect(buildCitationTargets(undefined).size).toBe(0);
  });
});

describe("groupReferencesByDocument", () => {
  test("groups chunks by document and keeps their keys", () => {
    const groups = groupReferencesByDocument(references);
    expect(Object.keys(groups)).toEqual(["7", "name:gone.txt"]);
    expect(groups["7"].map((chunk) => chunk.key)).toEqual(["7_0", "7_1"]);
  });

  test("returns no groups without references", () => {
    expect(groupReferencesByDocument(null)).toEqual({});
  });
});

describe("getChunkExcerpt", () => {
  test("flattens escaped and real newlines into single spaces", () => {
    expect(getChunkExcerpt("one\\ntwo\n\nthree")).toBe("one two three");
  });

  test("truncates long text with an ellipsis", () => {
    expect(getChunkExcerpt("abcdefghij", 5)).toBe("abcde…");
  });

  test("keeps short text unchanged", () => {
    expect(getChunkExcerpt("short", 5)).toBe("short");
  });
});

describe("remarkCitations", () => {
  type Node = {
    type: string;
    value?: string;
    children?: Node[];
    data?: Record<string, unknown>;
  };

  const runPlugin = (tree: Node, citable: Set<number>): Node => {
    const transform = remarkCitations(citable)() as (node: Node) => void;
    transform(tree);
    return tree;
  };

  test("turns matching markers in text nodes into citation nodes", () => {
    const tree = runPlugin(
      {
        type: "root",
        children: [
          {
            type: "paragraph",
            children: [{ type: "text", value: "Fact [1]." }],
          },
        ],
      },
      new Set([1]),
    );

    expect(tree.children?.[0].children).toEqual([
      { type: "text", value: "Fact " },
      {
        type: CITATION_NODE_NAME,
        data: {
          hName: CITATION_NODE_NAME,
          hProperties: { citationNumber: 1 },
        },
        children: [{ type: "text", value: "[1]" }],
      },
      { type: "text", value: "." },
    ]);
  });

  test("leaves code spans and code blocks untouched", () => {
    const paragraph = {
      type: "paragraph",
      children: [{ type: "inlineCode", value: "arr[1]" }],
    };
    const block = { type: "code", value: "x = [1]" };
    const tree = runPlugin(
      { type: "root", children: [paragraph, block] },
      new Set([1]),
    );

    expect(tree.children).toEqual([paragraph, block]);
  });

  test("leaves text without citable markers as the same node", () => {
    const text = { type: "text", value: "No markers here." };
    const tree = runPlugin(
      { type: "root", children: [{ type: "paragraph", children: [text] }] },
      new Set([1]),
    );

    expect(tree.children?.[0].children?.[0]).toBe(text);
  });
});
