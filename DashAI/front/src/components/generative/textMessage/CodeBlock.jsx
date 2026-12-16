import { lazy, Suspense } from "react";
import { Box, Typography, useTheme } from "@mui/material";
import { CopyButton } from "./CopyButton";

const CodeHighlighter = lazy(() => import("./CodeHighlighter"));

export function CodeBlock({ language, children }) {
  const theme = useTheme();
  const isDark = theme.palette.mode === "dark";
  const code = String(children).replace(/\n$/, "");

  return (
    <Box
      sx={{
        borderRadius: 1,
        overflow: "hidden",
        my: 2,
        border: "1px solid",
        borderColor: "divider",
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          px: 3,
          py: 1,
          bgcolor: isDark ? "grey.900" : "grey.200",
        }}
      >
        <Typography variant="code" sx={{ color: "text.secondary" }}>
          {language || "code"}
        </Typography>
        <CopyButton text={code} />
      </Box>
      <Suspense
        fallback={
          <Box
            component="pre"
            sx={{
              m: 0,
              p: "1em",
              overflowX: "auto",
              fontSize: "0.85em",
              fontFamily: "fontFamilyMono",
              whiteSpace: "pre",
            }}
          >
            {code}
          </Box>
        }
      >
        <CodeHighlighter
          code={code}
          language={language || "text"}
          isDark={isDark}
        />
      </Suspense>
    </Box>
  );
}
