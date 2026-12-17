import { Box, Chip, Tooltip, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import { getChunkExcerpt } from "../citations";
import { getDocumentTitle } from "../RAG/traceUtils";

/**
 * A small clickable marker for one cited chunk inside an answer. Hovering it
 * shows the document, page and an excerpt; clicking it opens the cited
 * chunk on its own.
 *
 * @param {object} props
 * @param {number} props.citationNumber - The number shown in the answer.
 * @param {object} props.chunk - The cited chunk (see citations.ts).
 * @param {Function} props.onOpen - Called with the citation number on click.
 * @returns {JSX.Element} The citation chip.
 */
export function CitationChip({ citationNumber, chunk, onOpen }) {
  const { t } = useTranslation("generative");

  const title = getDocumentTitle(chunk, chunk.document_id, t);

  const tooltipContent = (
    <Box sx={{ maxWidth: 320 }}>
      <Typography variant="caption" component="div" sx={{ fontWeight: "bold" }}>
        {title}
      </Typography>
      {chunk.page != null && (
        <Typography variant="caption" component="div">
          {t("citation.page", { page: chunk.page })}
        </Typography>
      )}
      <Typography variant="caption" component="div">
        {getChunkExcerpt(chunk.text)}
      </Typography>
    </Box>
  );

  return (
    <Tooltip title={tooltipContent} describeChild>
      <Chip
        component="button"
        size="small"
        clickable
        color="primary"
        variant="outlined"
        label={citationNumber}
        onClick={() => onOpen(citationNumber)}
        aria-label={t("citation.chipLabel", { number: citationNumber })}
        sx={{
          height: 18,
          minWidth: 18,
          ml: 0.25,
          verticalAlign: "super",
          fontFamily: "fontFamilyMono",
          fontSize: "caption.fontSize",
          fontWeight: 600,
          lineHeight: 1,
          "& .MuiChip-label": { px: 0.5 },
        }}
      />
    </Tooltip>
  );
}
