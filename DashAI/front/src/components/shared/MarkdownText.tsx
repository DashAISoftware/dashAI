import type { AnchorHTMLAttributes } from "react";
import { Box } from "@mui/material";
import {
  alpha,
  useTheme,
  type SxProps,
  type Theme,
} from "@mui/material/styles";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

type AnchorProps = AnchorHTMLAttributes<HTMLAnchorElement> & {
  node?: unknown;
};

const isWebAddress = (href?: string) => /^https?:\/\//i.test(href ?? "");

const components = {
  a: ({ children, href, node: _node, ...props }: AnchorProps) =>
    isWebAddress(href) ? (
      <a {...props} href={href} target="_blank" rel="noopener noreferrer">
        {children}
      </a>
    ) : (
      <a {...props} href={href}>
        {children}
      </a>
    ),
};

const externalComponents = {
  a: (props: AnchorProps) =>
    isWebAddress(props.href) ? components.a(props) : <>{props.children}</>,
};

function readmeSx(theme: Theme): SxProps<Theme> {
  const border = `1px solid ${theme.palette.ui.borderMed}`;
  return {
    fontSize: "subtitle1.fontSize",
    lineHeight: 1.65,
    color: "text.primary",
    overflowWrap: "break-word",
    "& > :first-of-type": { mt: 0 },
    "& h1": { ...theme.typography.h2, mt: 5, mb: 2 },
    "& h2": { fontSize: "h5.fontSize", fontWeight: 700, mt: 5, mb: 2 },
    "& h3, & h4, & h5, & h6": {
      fontSize: "h6.fontSize",
      fontWeight: 600,
      mt: 4,
      mb: 1.5,
    },
    "& p": { my: 2 },
    "& ul, & ol": { pl: 5, my: 2 },
    "& li": { my: 0.5 },
    "& a": { color: "primary.main" },
    "& img": { maxWidth: "100%", verticalAlign: "middle" },
    "& code": {
      fontFamily: "fontFamilyMono",
      fontSize: "subtitle2.fontSize",
      px: 0.75,
      py: 0.25,
      borderRadius: "4px",
      bgcolor: "background.box",
    },
    "& pre": {
      fontFamily: "fontFamilyMono",
      fontSize: "subtitle2.fontSize",
      p: 3,
      my: 3,
      overflowX: "auto",
      border,
      borderRadius: `${theme.layout.radius.surface}px`,
      bgcolor: "background.box",
      "& code": { p: 0, bgcolor: "transparent" },
    },
    "& blockquote": {
      m: 0,
      my: 3,
      pl: 3,
      color: "text.secondary",
      borderLeft: `3px solid ${alpha(theme.palette.primary.main, 0.5)}`,
    },
    "& hr": { border: "none", borderTop: border, my: 4 },
    "& table": {
      width: "100%",
      my: 3,
      borderCollapse: "separate",
      borderSpacing: 0,
      border,
      borderRadius: `${theme.layout.radius.surface}px`,
      overflow: "hidden",
      fontSize: "subtitle2.fontSize",
    },
    "& th": {
      ...theme.typography.sectionLabel,
      textAlign: "left",
      color: "text.secondary",
      bgcolor: "background.box",
      px: 3,
      py: 2,
      borderBottom: border,
    },
    "& td": {
      px: 3,
      py: 2,
      verticalAlign: "top",
      borderTop: `1px solid ${theme.palette.divider}`,
    },
    "& tr:nth-of-type(1) td": { borderTop: "none" },
  };
}

const compactSx: SxProps<Theme> = {
  fontSize: "subtitle2.fontSize",
  color: "text.secondary",
  "& h1, & h2, & h3, & h4, & h5, & h6": {
    fontSize: "subtitle2.fontSize",
    fontWeight: 600,
    color: "text.primary",
    mt: 3,
    mb: 1,
  },
  "& > :last-child": { mb: 0 },
};

interface MarkdownTextProps {
  text: string;
  external?: boolean;
  compact?: boolean;
}

export default function MarkdownText({
  text,
  external = false,
  compact = false,
}: MarkdownTextProps) {
  const theme = useTheme();
  return (
    <Box
      sx={
        [
          readmeSx(theme),
          external && {
            overflowWrap: "anywhere",
            "& p": { whiteSpace: "pre-line" },
            "& table": { display: "block", overflowX: "auto" },
          },
          compact && compactSx,
        ] as SxProps<Theme>
      }
    >
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={external ? externalComponents : components}
        skipHtml={external}
        disallowedElements={external ? ["img"] : undefined}
      >
        {text}
      </Markdown>
    </Box>
  );
}
