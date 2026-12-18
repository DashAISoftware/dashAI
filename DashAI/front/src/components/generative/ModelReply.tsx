import type { ReactNode } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import { useTranslation } from "react-i18next";
import ChatBubble from "./ChatBubble";
import ChatTimestamp from "./ChatTimeStamp";
import MessageContent, { type MessageRow } from "./MessageContent";
import ModelMark from "./ModelMark";
import { splitReasoning } from "./TextMessage";
import { CopyButton } from "./textMessage/CopyButton";
import type { ReferenceMap } from "./citations";
import StatusMark, { type StatusMarkState } from "../shared/logo/StatusMark";
import LoadingText from "../shared/LoadingText";
import redactPaths from "../../utils/redactPaths";
import jobStatusTone from "../../utils/jobStatusTone";

const FINISHED = 3;
const FAILED = 4;
const CANCELLED = 5;
const QUEUED = [0, 1];

export const replyAnswerText = (rows?: MessageRow[] | null) =>
  (rows ?? [])
    .filter((row) => row?.data_type === "str" && typeof row.data === "string")
    .map((row) =>
      splitReasoning(row.data)
        .filter((segment) => segment.type === "answer")
        .map((segment) => segment.text)
        .join(""),
    )
    .join("\n\n")
    .trim();

interface ReplyStateProps {
  state: StatusMarkState;
  color: string;
  label: string;
  live?: boolean;
}

function ReplyState({ state, color, label, live = false }: ReplyStateProps) {
  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
      <StatusMark color={color} state={state} />
      <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
        {live ? <LoadingText>{label}</LoadingText> : label}
      </Typography>
    </Box>
  );
}

interface ReplyActionProps {
  outlined?: boolean;
  icon?: ReactNode;
  onClick: () => void;
  children: ReactNode;
}

function ReplyAction({
  outlined = false,
  icon,
  onClick,
  children,
}: ReplyActionProps) {
  const theme = useTheme();
  return (
    <ButtonBase
      onClick={onClick}
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1,
        height: 26,
        px: 2,
        borderRadius: `${theme.layout.radius.control - 2}px`,
        border: `1px solid ${outlined ? theme.palette.ui.borderDark : "transparent"}`,
        bgcolor: outlined ? "background.paper" : "transparent",
        color: "text.secondary",
        fontSize: "subtitle2.fontSize",
        fontWeight: 500,
        lineHeight: 1,
        whiteSpace: "nowrap",
        "& svg": { fontSize: 15 },
        "&:hover": {
          bgcolor: alpha(theme.palette.primary.main, 0.06),
          color: "primary.main",
        },
        "&.Mui-focusVisible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: 2,
        },
      }}
    >
      {icon}
      {children}
    </ButtonBase>
  );
}

interface ModelReplyProps {
  status: number;
  output?: MessageRow[] | null;
  references?: ReferenceMap | null;
  endTime?: string | null;
  sources?: ReactNode;
  onRetry: () => void;
  onDismiss: () => void;
}

export default function ModelReply({
  status,
  output,
  references = null,
  endTime,
  sources = null,
  onRetry,
  onDismiss,
}: ModelReplyProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "common"]);
  const done = status === FINISHED;
  const failed = status === FAILED;
  const cancelled = status === CANCELLED;
  const settled = done || failed || cancelled;
  const answer = done ? replyAnswerText(output) : "";
  const errorDetail = failed ? redactPaths(replyAnswerText(output)) : "";

  const state: ReplyStateProps | null = done
    ? null
    : failed
      ? {
          state: "done",
          color: jobStatusTone(theme, "error"),
          label: t("generative:error.replyFailed"),
        }
      : cancelled
        ? {
            state: "partial",
            color: jobStatusTone(theme, "cancelled"),
            label: t("generative:message.replyCancelled"),
          }
        : QUEUED.includes(status)
          ? {
              state: "waiting",
              color: jobStatusTone(theme, "queued"),
              label: t("common:jobQueue.status.queued"),
            }
          : {
              state: "active",
              color: jobStatusTone(theme, "started"),
              label: t("generative:message.generatingReply"),
              live: true,
            };

  return (
    <Box
      role="group"
      aria-label={t("common:model")}
      sx={{ display: "flex", alignItems: "flex-start", gap: 2.5, mb: 4 }}
    >
      <ModelMark />
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 2,
            minHeight: 26,
            mb: 1,
          }}
        >
          <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
            {t("common:model")}
          </Typography>
          <ChatTimestamp timestamp={settled ? endTime : null} />
        </Box>
        <Box sx={{ maxWidth: "calc(80% + 40px)" }}>
          {state ? (
            <ChatBubble side="model" error={failed} fit>
              <Box sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
                <ReplyState {...state} />
                {errorDetail && (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
                  >
                    {errorDetail}
                  </Typography>
                )}
              </Box>
            </ChatBubble>
          ) : (
            <ChatBubble side="model">
              <MessageContent messages={output} references={references} />
            </ChatBubble>
          )}
          {sources}
          {(failed || cancelled) && (
            <Box sx={{ display: "flex", gap: 1.5, flexWrap: "wrap", mt: 1.5 }}>
              <ReplyAction
                outlined
                icon={<ReplayRoundedIcon />}
                onClick={onRetry}
              >
                {t("generative:button.retryReply")}
              </ReplyAction>
              <ReplyAction onClick={onDismiss}>
                {t("generative:button.dismissReply")}
              </ReplyAction>
            </Box>
          )}
          {answer && (
            <Box sx={{ display: "flex", gap: 1, mt: 1 }}>
              <CopyButton
                text={answer}
                label={t("generative:button.copyAnswer")}
              />
            </Box>
          )}
        </Box>
      </Box>
    </Box>
  );
}
