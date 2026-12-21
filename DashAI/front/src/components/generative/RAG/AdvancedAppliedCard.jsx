import { Box, Typography } from "@mui/material";
import CheckIcon from "@mui/icons-material/Check";
import { useTranslation } from "react-i18next";

/**
 * Card shown under a section's presets when its configuration matches none of
 * them, because it was set in the advanced dialog.
 *
 * It wears the selected-preset treatment (primary border, tinted background,
 * tick) so the list reads as having one selected entry even when that entry is
 * not a preset. It is informative only: the advanced button below it is what
 * opens the dialog.
 *
 * @returns {JSX.Element} The card.
 */
export default function AdvancedAppliedCard() {
  const { t } = useTranslation(["generative"]);

  return (
    <Box
      role="status"
      sx={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 1,
        p: 2,
        border: 1,
        borderColor: "primary.main",
        borderRadius: 1,
        bgcolor: "action.selected",
      }}
    >
      <Typography variant="subtitle2">
        {t("generative:rag.config.advancedApplied")}
      </Typography>
      <CheckIcon fontSize="small" color="primary" sx={{ flexShrink: 0 }} />
    </Box>
  );
}
