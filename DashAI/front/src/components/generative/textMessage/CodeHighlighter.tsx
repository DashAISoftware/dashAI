import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import {
  oneDark,
  oneLight,
} from "react-syntax-highlighter/dist/esm/styles/prism";

interface CodeHighlighterProps {
  code: string;
  language: string;
  isDark: boolean;
}

export default function CodeHighlighter({
  code,
  language,
  isDark,
}: CodeHighlighterProps) {
  return (
    <SyntaxHighlighter
      language={language}
      style={isDark ? oneDark : oneLight}
      customStyle={{ margin: 0, borderRadius: 0, fontSize: "0.85em" }}
      PreTag="div"
    >
      {code}
    </SyntaxHighlighter>
  );
}
