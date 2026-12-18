import type { ReactNode } from "react";
import { Box } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

const SPEAKER_CORNER = 4;

interface ChatBubbleProps {
  side: "user" | "model";
  error?: boolean;
  fit?: boolean;
  children: ReactNode;
}

export default function ChatBubble({
  side,
  error = false,
  fit = false,
  children,
}: ChatBubbleProps) {
  const theme = useTheme();
  const isUser = side === "user";
  return (
    <Box
      sx={{
        maxWidth: fit ? "80%" : "100%",
        width: fit ? "fit-content" : undefined,
        minWidth: 0,
        px: 4,
        py: 2.5,
        color: "text.primary",
        bgcolor: isUser ? "background.box" : "background.paper",
        border: `1px solid ${
          error
            ? alpha(theme.palette.error.main, 0.45)
            : theme.palette.ui.borderMed
        }`,
        borderRadius: `${theme.layout.radius.surface}px`,
        ...(isUser
          ? { borderTopRightRadius: SPEAKER_CORNER }
          : { borderTopLeftRadius: SPEAKER_CORNER }),
      }}
    >
      {children}
    </Box>
  );
}
