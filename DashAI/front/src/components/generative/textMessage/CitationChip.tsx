import { Box, ButtonBase, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { getChunkExcerpt, type ReferenceChunk } from "../citations";
import { getDocumentTitle } from "../RAG/traceUtils";
import { richTooltipSlotProps } from "../../../styles/surfaces";

interface CitationChipProps {
  citationNumber: number;
  chunk: ReferenceChunk;
  onOpen: (citationNumber: number) => void;
}

export function CitationChip({
  citationNumber,
  chunk,
  onOpen,
}: CitationChipProps) {
  const theme = useTheme();
  const { t } = useTranslation("generative");
  const title = getDocumentTitle(chunk, chunk.document_id ?? "", t);
  const primary = theme.palette.primary.main;

  const tooltipContent = (
    <Box>
      <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
        {title}
      </Typography>
      {chunk.page != null && (
        <Typography variant="body2" color="text.secondary">
          {t("citation.page", { page: chunk.page })}
        </Typography>
      )}
      <Typography variant="body2" sx={{ mt: 1 }}>
        {getChunkExcerpt(chunk.text)}
      </Typography>
    </Box>
  );

  return (
    <Tooltip
      title={tooltipContent}
      slotProps={richTooltipSlotProps(theme)}
      describeChild
    >
      <ButtonBase
        onClick={() => onOpen(citationNumber)}
        aria-label={t("citation.chipLabel", { number: citationNumber })}
        sx={{
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          height: 17,
          minWidth: 17,
          px: 1,
          mx: 0.25,
          position: "relative",
          top: "-0.35em",
          borderRadius: `${theme.layout.radius.pill}px`,
          border: `1px solid ${alpha(primary, 0.5)}`,
          color: "primary.main",
          fontFamily: "fontFamilyMono",
          fontSize: "0.7em",
          fontWeight: 600,
          lineHeight: 1,
          verticalAlign: "baseline",
          "&:hover": { bgcolor: alpha(primary, 0.14) },
          "&.Mui-focusVisible": {
            outline: `2px solid ${primary}`,
            outlineOffset: 1,
          },
        }}
      >
        {citationNumber}
      </ButtonBase>
    </Tooltip>
  );
}
