import { Typography } from "@mui/material";

interface ChatTimestampProps {
  timestamp?: string | null;
}

export default function ChatTimestamp({ timestamp }: ChatTimestampProps) {
  if (!timestamp) return null;
  return (
    <Typography
      variant="code"
      component="span"
      sx={{ color: "text.secondary", whiteSpace: "nowrap" }}
    >
      {timestamp}
    </Typography>
  );
}
