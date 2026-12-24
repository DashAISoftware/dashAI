import { alpha, type Theme } from "@mui/material/styles";

export const cancelledAlertSx = (theme: Theme) => ({
  bgcolor: alpha(
    theme.palette.cancelled.text,
    theme.palette.mode === "dark" ? 0.12 : 0.07,
  ),
  color: "text.primary",
  border: `1px solid ${alpha(theme.palette.cancelled.text, 0.35)}`,
  "& .MuiAlert-icon": { color: theme.palette.cancelled.text },
});
