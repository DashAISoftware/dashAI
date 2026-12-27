import type { CSSProperties, ReactNode } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { Components } from "react-markdown";
import { CodeBlock } from "./CodeBlock";
import { InlineCode } from "./InlineCode";

interface HastNode {
  type: string;
  tagName?: string;
  value?: string;
  properties?: { className?: unknown };
  children?: HastNode[];
}

interface CellProps {
  children?: ReactNode;
  style?: CSSProperties;
}

const textOf = (node: HastNode): string =>
  node.type === "text"
    ? (node.value ?? "")
    : (node.children ?? []).map(textOf).join("");

const languageOf = (code: HastNode) => {
  const classNames = code.properties?.className;
  const list = Array.isArray(classNames) ? classNames.map(String) : [];
  return list
    .find((name) => name.startsWith("language-"))
    ?.slice("language-".length);
};

const guessLanguage = (text: string) => {
  const trimmed = text.trim();
  if (!trimmed.startsWith("{") && !trimmed.startsWith("[")) {
    return null;
  }
  try {
    JSON.parse(trimmed);
    return "json";
  } catch {
    return null;
  }
};

function Table({ children }: { children?: ReactNode }) {
  const theme = useTheme();
  return (
    <Box
      sx={{
        my: 2.5,
        overflowX: "auto",
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.control}px`,
      }}
    >
      <Box
        component="table"
        sx={{ width: "100%", minWidth: 0, borderCollapse: "collapse" }}
      >
        {children}
      </Box>
    </Box>
  );
}

function HeaderCell({ children, style }: CellProps) {
  const theme = useTheme();
  return (
    <Box
      component="th"
      sx={{
        textAlign: style?.textAlign || "left",
        py: 2,
        px: 3,
        fontSize: "subtitle2.fontSize",
        fontWeight: 600,
        color: "text.primary",
        bgcolor: "background.box",
        borderBottom: `1px solid ${theme.palette.ui.borderMed}`,
      }}
    >
      {children}
    </Box>
  );
}

function BodyCell({ children, style }: CellProps) {
  const theme = useTheme();
  return (
    <Box
      component="td"
      sx={{
        textAlign: style?.textAlign || "left",
        py: 1.75,
        px: 3,
        fontSize: "subtitle2.fontSize",
        fontVariantNumeric: "tabular-nums",
        borderBottom: `1px solid ${theme.palette.divider}`,
      }}
    >
      {children}
    </Box>
  );
}

export const markdownComponents: Components = {
  p: ({ children }) => (
    <Box component="p" sx={{ my: 1.5, "&:first-of-type": { mt: 0 } }}>
      {children}
    </Box>
  ),
  ol: ({ children }) => (
    <Box component="ol" sx={{ my: 1.5, pl: 5 }}>
      {children}
    </Box>
  ),
  ul: ({ children }) => (
    <Box component="ul" sx={{ my: 1.5, pl: 5 }}>
      {children}
    </Box>
  ),
  li: ({ children }) => (
    <Box component="li" sx={{ my: 0.75, pl: 1 }}>
      {children}
    </Box>
  ),
  table: ({ children }) => <Table>{children}</Table>,
  thead: ({ children }) => <thead>{children}</thead>,
  tbody: ({ children }) => (
    <Box
      component="tbody"
      sx={{ "& tr:last-of-type td": { borderBottom: "none" } }}
    >
      {children}
    </Box>
  ),
  tr: ({ children }) => <tr>{children}</tr>,
  th: ({ children, style }) => (
    <HeaderCell style={style}>{children}</HeaderCell>
  ),
  td: ({ children, style }) => <BodyCell style={style}>{children}</BodyCell>,
  pre({ node, children }) {
    const code = (node as HastNode | undefined)?.children?.find(
      (child) => child.tagName === "code",
    );
    if (!code) {
      return <pre>{children}</pre>;
    }
    const text = textOf(code);
    const language = languageOf(code) || guessLanguage(text) || "text";
    return <CodeBlock language={language}>{text}</CodeBlock>;
  },
  code({ children }) {
    return <InlineCode>{children}</InlineCode>;
  },
};
