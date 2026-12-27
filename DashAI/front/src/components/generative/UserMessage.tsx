import { Box } from "@mui/material";
import { useTranslation } from "react-i18next";
import ChatBubble from "./ChatBubble";
import ChatTimestamp from "./ChatTimeStamp";
import MessageContent, { type MessageRow } from "./MessageContent";

interface UserMessageProps {
  input?: MessageRow[] | null;
  time?: string | null;
}

export default function UserMessage({ input, time }: UserMessageProps) {
  const { t } = useTranslation(["common"]);
  return (
    <Box
      role="group"
      aria-label={t("common:user")}
      sx={{
        display: "flex",
        flexDirection: "column",
        alignItems: "flex-end",
        mb: 4,
      }}
    >
      <Box sx={{ maxWidth: "80%", minWidth: 0 }}>
        <ChatBubble side="user">
          <MessageContent messages={input} isUser />
        </ChatBubble>
      </Box>
      <Box sx={{ mt: 1, px: 1 }}>
        <ChatTimestamp timestamp={time} />
      </Box>
    </Box>
  );
}
