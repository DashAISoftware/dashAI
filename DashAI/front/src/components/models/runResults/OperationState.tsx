import type { ReactNode } from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import LoadingMark from "../../shared/logo/LoadingMark";
import EmptyStateMark from "../../shared/logo/EmptyStateMark";
import { logoPatternSx } from "../../shared/logo/logoPatternSx";

export type OperationStateKind =
  "running" | "loading" | "failed" | "cancelled" | "empty";

interface OperationStateProps {
  kind: OperationStateKind;
  children: ReactNode;
  detail?: ReactNode;
  minHeight?: number;
  loadingMark?: boolean;
  emptyMark?: boolean;
}

export default function OperationState({
  kind,
  children,
  detail,
  minHeight = 120,
  loadingMark = false,
  emptyMark = false,
}: OperationStateProps) {
  const theme = useTheme();
  const markLoading = kind === "loading" && loadingMark;
  const markEmpty = kind === "empty" && emptyMark;
  const border =
    kind === "failed"
      ? alpha(theme.palette.error.main, 0.5)
      : kind === "cancelled"
        ? alpha(theme.palette.cancelled.main, 0.7)
        : theme.palette.ui.borderMed;
  const icon =
    kind === "running" || kind === "loading" ? (
      <CircularProgress size={16} sx={{ color: "primary.main" }} />
    ) : kind === "failed" ? (
      <ErrorOutlineRoundedIcon sx={{ fontSize: 18, color: "error.main" }} />
    ) : kind === "cancelled" ? (
      <DoNotDisturbOnOutlinedIcon
        sx={{ fontSize: 18, color: theme.palette.cancelled.text }}
      />
    ) : (
      <InfoOutlinedIcon sx={{ fontSize: 18, color: "text.secondary" }} />
    );
  return (
    <Box
      role="status"
      aria-busy={kind === "running" || kind === "loading" || undefined}
      sx={{
        minHeight,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 1.5,
        px: 6,
        py: 4,
        textAlign: "center",
        borderRadius: `${theme.layout.radius.control}px`,
        border: `1px dashed ${border}`,
        ...(markEmpty && logoPatternSx(theme)),
      }}
    >
      {markLoading && <LoadingMark sx={{ mb: 0.5 }} />}
      {markEmpty && <EmptyStateMark sx={{ mb: 0.5 }} />}
      <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        {!markLoading && !markEmpty && icon}
        <Typography
          component="div"
          sx={{
            fontSize: 13,
            color: kind === "failed" ? "error.main" : "text.secondary",
          }}
        >
          {children}
        </Typography>
      </Box>
      {detail && (
        <Typography
          component="div"
          sx={{
            maxWidth: 640,
            fontFamily: '"Geist Mono", monospace',
            fontSize: 11.5,
            lineHeight: 1.5,
            color: "text.secondary",
            whiteSpace: "pre-wrap",
            overflowWrap: "anywhere",
          }}
        >
          {detail}
        </Typography>
      )}
    </Box>
  );
}
