import { useState, type ReactNode } from "react";
import { Box, Link, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import ReactMarkdown, { type Components } from "react-markdown";
import { FormCardProvider } from "../../contexts/FormCardContext";
import { toMarkdownText } from "../../utils/markdownText";
import { fieldTitle } from "../../utils/schema";

const CHAR_LIMIT = 120;

const markdownComponents = (color: string): Components => ({
  p: ({ children }) => (
    <Typography
      component="span"
      sx={{
        display: "block",
        fontSize: 12,
        lineHeight: 1.45,
        color,
        "& + span": { mt: 1 },
      }}
    >
      {children}
    </Typography>
  ),
  a: ({ href, children }) => (
    <Link
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      sx={{ fontSize: 12 }}
    >
      {children}
    </Link>
  ),
  code: ({ children }) => (
    <Box
      component="code"
      sx={{
        fontFamily: '"Geist Mono", monospace',
        fontSize: 11,
        bgcolor: "action.hover",
        borderRadius: "4px",
        px: 1,
        py: 0.25,
      }}
    >
      {children}
    </Box>
  ),
  pre: ({ children }) => (
    <Box
      component="pre"
      sx={{
        fontFamily: '"Geist Mono", monospace',
        fontSize: 11,
        bgcolor: "action.hover",
        borderRadius: "6px",
        p: 3,
        mt: 2,
        overflowX: "auto",
        whiteSpace: "pre-wrap",
        wordBreak: "break-word",
      }}
    >
      {children}
    </Box>
  ),
  strong: ({ children }) => (
    <Box component="strong" sx={{ fontWeight: 700 }}>
      {children}
    </Box>
  ),
  em: ({ children }) => (
    <Box component="em" sx={{ fontStyle: "italic" }}>
      {children}
    </Box>
  ),
  ul: ({ children }) => (
    <Box component="ul" sx={{ pl: 5, my: 1, "& li": { fontSize: 12 } }}>
      {children}
    </Box>
  ),
  ol: ({ children }) => (
    <Box component="ol" sx={{ pl: 5, my: 1, "& li": { fontSize: 12 } }}>
      {children}
    </Box>
  ),
});

interface DescriptionBlockProps {
  text?: unknown;
  isError?: boolean;
}

export function DescriptionBlock({
  text,
  isError = false,
}: DescriptionBlockProps) {
  const theme = useTheme();
  const [expanded, setExpanded] = useState(false);
  const { t } = useTranslation(["common"]);

  const content = toMarkdownText(text);
  if (!content) return null;

  const needsTruncation = content.length > CHAR_LIMIT;
  const shown =
    expanded || !needsTruncation ? content : `${content.slice(0, CHAR_LIMIT)}…`;
  const color = isError
    ? theme.palette.error.main
    : theme.palette.text.secondary;

  return (
    <Box sx={{ mt: 2 }}>
      <ReactMarkdown components={markdownComponents(color)}>
        {shown}
      </ReactMarkdown>
      {needsTruncation && (
        <Link
          component="button"
          type="button"
          underline="hover"
          color={isError ? "error" : "primary"}
          onClick={() => setExpanded((prev) => !prev)}
          sx={{ mt: 0.5, fontSize: 12, display: "inline-block" }}
        >
          {expanded ? t("common:viewLess") : t("common:viewMore")}
        </Link>
      )}
    </Box>
  );
}

interface FormSchemaFieldCardProps {
  label?: string;
  paramKey?: string;
  description?: unknown;
  errorMessage?: string;
  headerRight?: ReactNode;
  children: ReactNode;
}

export default function FormSchemaFieldCard({
  label,
  paramKey,
  description,
  errorMessage,
  headerRight,
  children,
}: FormSchemaFieldCardProps) {
  const theme = useTheme();
  const { radius } = theme.layout;

  return (
    <Box
      sx={{
        position: "relative",
        bgcolor: "background.paper",
        border: `1px solid ${
          errorMessage
            ? alpha(theme.palette.error.main, 0.6)
            : theme.palette.ui.borderMed
        }`,
        borderRadius: `${radius.sheet - 2}px`,
        px: 3.5,
        pt: 3,
        pb: 3,
        transition: `border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}, box-shadow ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
        "&:focus-within": {
          borderColor: errorMessage
            ? theme.palette.error.main
            : theme.palette.primary.main,
          boxShadow: `0 0 0 3px ${alpha(
            errorMessage
              ? theme.palette.error.main
              : theme.palette.primary.main,
            0.1,
          )}`,
        },
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2,
          minHeight: 22,
          mb: 2,
        }}
      >
        <Typography
          sx={{
            flex: 1,
            minWidth: 0,
            fontSize: 13,
            fontWeight: 600,
            lineHeight: 1.4,
            color: errorMessage ? "error.main" : "text.primary",
          }}
        >
          {fieldTitle(label, paramKey)}
        </Typography>
        {headerRight}
      </Box>

      <FormCardProvider>
        <Box
          sx={{
            "& .MuiInputLabel-root": { display: "none" },
            "& .MuiOutlinedInput-notchedOutline legend > span": {
              display: "none",
            },
            "& .MuiOutlinedInput-root": { borderRadius: `${radius.control}px` },
            "& .MuiInputBase-root": { fontSize: 13 },
            "& .MuiOutlinedInput-input, & .MuiSelect-select.MuiOutlinedInput-input":
              {
                paddingTop: "7px",
                paddingBottom: "7px",
                paddingLeft: "10px",
                minHeight: "auto",
              },
            "& .MuiSelect-select .MuiListItemText-root": { my: 0 },
            "& .MuiSelect-select .MuiListItemText-primary": {
              fontSize: 13,
              lineHeight: 1.4375,
            },
            "& .MuiFormHelperText-root": { mt: 0.5, mx: 0, fontSize: 11 },
          }}
        >
          {children}
        </Box>
        {(description || errorMessage) && (
          <DescriptionBlock
            text={errorMessage ?? description}
            isError={Boolean(errorMessage)}
          />
        )}
      </FormCardProvider>
    </Box>
  );
}
