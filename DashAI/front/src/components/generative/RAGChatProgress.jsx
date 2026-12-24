import { Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import LoadingText from "../shared/LoadingText";
import PlatformMessage from "./PlatformMessage";
import { resolveRAGProgressText } from "./utils";

/**
 * Live status line for an in-flight RAG answer, shown as a platform message.
 *
 * Renders the current RAG pipeline stage reported on `process.progress` while
 * the answer is still being produced. A payload may carry an LLM-authored
 * `message` (primary line) and `justification` (secondary line); the payload is
 * resolved through `resolveRAGProgressText`, so anything null or unrecognized
 * renders nothing and the parent falls back to the generic waiting bubble.
 * Once the final answer (or an error) arrives the backend resets `progress` to
 * null and the parent's finished branch replaces this component, so there is no
 * extra hiding logic here.
 *
 * @param {object} props
 * @param {{ stage?: string, queries?: string[], message?: string,
 *   justification?: string }|null} [props.progress] - The live process progress
 *   payload.
 * @returns {JSX.Element|null} The status row, or null when no status applies.
 */
export default function RAGChatProgress({ progress }) {
  const { t } = useTranslation(["generative", "common"]);

  const resolved = resolveRAGProgressText(progress);
  if (!resolved) return null;
  const primaryText =
    resolved.text ?? (resolved.key ? t(resolved.key, resolved.values) : "");

  return (
    <PlatformMessage>
      <Typography
        variant="body1"
        title={primaryText}
        sx={{
          overflowWrap: "anywhere",
          display: "-webkit-box",
          WebkitBoxOrient: "vertical",
          WebkitLineClamp: 3,
          overflow: "hidden",
        }}
      >
        <LoadingText>{primaryText}</LoadingText>
      </Typography>
      {resolved.detail ? (
        <Typography
          variant="body2"
          color="text.secondary"
          title={resolved.detail}
          sx={{
            mt: 0.5,
            overflowWrap: "anywhere",
            display: "-webkit-box",
            WebkitBoxOrient: "vertical",
            WebkitLineClamp: 2,
            overflow: "hidden",
          }}
        >
          {resolved.detail}
        </Typography>
      ) : null}
    </PlatformMessage>
  );
}
