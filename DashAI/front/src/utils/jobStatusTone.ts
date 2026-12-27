import type { Theme } from "@mui/material/styles";

export default function jobStatusTone(theme: Theme, status: string): string {
  switch (status) {
    case "started":
      return theme.palette.primary.main;
    case "finished":
      return theme.palette.success.main;
    case "error":
    case "killed":
      return theme.palette.error.main;
    case "cancelled":
      return theme.palette.cancelled.text;
    case "deleted":
      return theme.palette.text.disabled;
    default:
      return theme.palette.text.secondary;
  }
}
