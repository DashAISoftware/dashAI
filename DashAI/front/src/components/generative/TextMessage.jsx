import { useMemo, useState } from "react";
import { Box, Typography } from "@mui/material";
import Markdown from "react-markdown";
import { CodeBlock } from "./textMessage/CodeBlock";
import { InlineCode } from "./textMessage/InlineCode";
import { CitationChip } from "./textMessage/CitationChip";
import DocumentReferencesModal from "./DocumentReferencesModal";
import {
  CITATION_NODE_NAME,
  buildCitationTargets,
  remarkCitations,
} from "./citations";

const markdownComponents = {
  code({ className, children, ...props }) {
    const match = /language-(\w+)/.exec(className || "");
    if (match) {
      return <CodeBlock language={match[1]}>{children}</CodeBlock>;
    }
    return <InlineCode {...props}>{children}</InlineCode>;
  },
  pre({ children }) {
    return <>{children}</>;
  },
};

/**
 * One chat text message rendered as markdown.
 *
 * For RAG answers, ``references`` (the message's referenceOutput) turns the
 * "[n]" markers that match a chunk into citation chips. Without it, or for
 * markers with no matching chunk, the text renders as plain markdown.
 *
 * @param {object} props
 * @param {string} props.message - The markdown text.
 * @param {boolean} [props.isError] - Renders the text in the error color.
 * @param {object|null} [props.references] - The RAG referenceOutput dictionary.
 * @returns {JSX.Element} The message.
 */
export function TextMessage({ message, isError = false, references = null }) {
  const [activeCitation, setActiveCitation] = useState(null);

  const targets = useMemo(() => buildCitationTargets(references), [references]);
  const remarkPlugins = useMemo(
    () => (targets.size > 0 ? [remarkCitations(new Set(targets.keys()))] : []),
    [targets],
  );

  const components = useMemo(() => {
    // Opens the document viewer on the one chunk the citation points to; its
    // document and page are shown as context.
    const openCitation = (citationNumber) => {
      const target = targets.get(citationNumber);
      if (!target) return;
      setActiveCitation({
        document: { id: target.chunk.document_id ?? null },
        chunks: [target.chunk],
      });
    };

    return {
      ...markdownComponents,
      [CITATION_NODE_NAME]: ({ citationNumber }) => {
        const target = targets.get(citationNumber);
        if (!target) return `[${citationNumber}]`;
        return (
          <CitationChip
            citationNumber={citationNumber}
            chunk={target.chunk}
            onOpen={openCitation}
          />
        );
      },
    };
  }, [targets]);

  return (
    <Box>
      <Typography
        variant="body1"
        component="div"
        color={isError ? "red" : "text.primary"}
      >
        <Markdown components={components} remarkPlugins={remarkPlugins}>
          {message}
        </Markdown>
      </Typography>
      {references && (
        <DocumentReferencesModal
          open={activeCitation !== null}
          onClose={() => setActiveCitation(null)}
          document={activeCitation?.document ?? null}
          chunks={activeCitation?.chunks ?? null}
        />
      )}
    </Box>
  );
}
