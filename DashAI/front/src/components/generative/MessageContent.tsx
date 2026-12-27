import { Box } from "@mui/material";
import { TextMessage } from "./TextMessage";
import { ImageMessage } from "./ImageMessage";
import { AudioMessage } from "./AudioMessage";
import { VideoMessage } from "./VideoMessage";
import type { ReferenceMap } from "./citations";

export interface MessageRow {
  id: number | string;
  data: string;
  data_type: string;
}

interface MessageContentProps {
  messages?: MessageRow[] | null;
  isUser?: boolean;
  references?: ReferenceMap | null;
}

export default function MessageContent({
  messages,
  isUser = false,
  references = null,
}: MessageContentProps) {
  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
      {(messages ?? []).map((message) => {
        const type = message.data_type;
        if (type === "str") {
          return (
            <TextMessage
              key={message.id}
              message={message.data}
              isUser={isUser}
              references={references}
            />
          );
        }
        if (type === "Image") {
          return (
            <Box key={message.id}>
              <ImageMessage image={message.data} />
            </Box>
          );
        }
        if (type === "Audio") {
          return <AudioMessage key={message.id} audio={message.data} />;
        }
        if (type === "Video") {
          return <VideoMessage key={message.id} video={message.data} />;
        }
        return null;
      })}
    </Box>
  );
}
