import { lazy, Suspense } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { CopyButton } from "./CopyButton";

const CodeHighlighter = lazy(() => import("./CodeHighlighter"));

interface CodeBlockProps {
  language?: string | null;
  children: string;
}

export function CodeBlock({ language, children }: CodeBlockProps) {
  const theme = useTheme();
  const isDark = theme.palette.mode === "dark";
  const code = String(children).replace(/\n$/, "");
  const shownLanguage = language || "text";

  return (
    <Box
      sx={{
        my: 2.5,
        overflow: "hidden",
        bgcolor: "background.paper",
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.control}px`,
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          height: 34,
          pl: 3,
          pr: 1,
          bgcolor: "background.box",
          borderBottom: `1px solid ${theme.palette.divider}`,
        }}
      >
        <Typography variant="code" sx={{ color: "text.secondary" }}>
          {shownLanguage}
        </Typography>
        <CopyButton text={code} />
      </Box>
      <Box
        sx={{
          "& > div, & > pre": {
            background: "transparent !important",
            margin: "0 !important",
            padding: "12px 16px !important",
            overflowX: "auto",
            fontFamily: `${theme.typography.fontFamilyMono} !important`,
            fontSize: "0.85em !important",
            lineHeight: "1.6 !important",
          },
          "& code": {
            fontFamily: `${theme.typography.fontFamilyMono} !important`,
            background: "transparent !important",
          },
        }}
      >
        <Suspense
          fallback={
            <Box component="pre" sx={{ whiteSpace: "pre" }}>
              {code}
            </Box>
          }
        >
          <CodeHighlighter
            code={code}
            language={shownLanguage}
            isDark={isDark}
          />
        </Suspense>
      </Box>
    </Box>
  );
}
