import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import { useTranslation } from "react-i18next";

/**
 * Card shown under a section's presets when its configuration matches none of
 * them, because it was set in the advanced dialog.
 *
 * It wears the selected preset treatment (tinted background, slanted mark,
 * tick) so the list reads as having one selected entry even when that entry is
 * not a preset. It is informative only: the advanced button below it is what
 * opens the dialog.
 *
 * @returns {JSX.Element} The card.
 */
export default function AdvancedAppliedCard() {
  const { t } = useTranslation(["generative"]);
  const theme = useTheme();
  const { radius, dash } = theme.layout;

  return (
    <Box
      role="status"
      sx={{
        position: "relative",
        display: "flex",
        alignItems: "center",
        gap: 2,
        pl: 3.5,
        pr: 2.5,
        py: 2,
        overflow: "hidden",
        border: `1px solid ${theme.palette.divider}`,
        borderRadius: `${radius.surface}px`,
        bgcolor: alpha(theme.palette.primary.main, 0.07),
        "&::before": {
          content: '""',
          position: "absolute",
          left: 0,
          top: 8,
          bottom: 8,
          width: 3,
          borderRadius: "0 2px 2px 0",
          bgcolor: "primary.main",
          transform: `skewY(${dash.slope})`,
        },
      }}
    >
      <Typography
        variant="subtitle2"
        sx={{ flex: 1, minWidth: 0, fontWeight: 600, color: "primary.main" }}
      >
        {t("generative:rag.config.advancedApplied")}
      </Typography>
      <CheckCircleIcon color="primary" sx={{ fontSize: 17, flexShrink: 0 }} />
    </Box>
  );
}
