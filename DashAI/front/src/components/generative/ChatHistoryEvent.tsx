import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import { useTranslation } from "react-i18next";
import SubtitleMark from "../shared/logo/SubtitleMark";

export interface HistoryChangeRow {
  key: string;
  label: string;
  from: string;
  to: string;
}

interface ChatHistoryEventProps {
  isModelChange: boolean;
  changes: HistoryChangeRow[];
  time?: string | null;
}

export default function ChatHistoryEvent({
  isModelChange,
  changes,
  time,
}: ChatHistoryEventProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);
  const title = isModelChange
    ? t("generative:history.modelChanged")
    : t("generative:history.parametersUpdated");
  const rule = (
    <Box
      aria-hidden
      sx={{ flex: 1, minWidth: 16, height: "1px", bgcolor: "divider" }}
    />
  );

  return (
    <Box
      component="section"
      aria-label={title}
      sx={{ width: "100%", py: 1, mb: 4 }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 2.5 }}>
        {rule}
        <Box
          sx={{
            display: "inline-flex",
            alignItems: "center",
            gap: 1.5,
            minWidth: 0,
          }}
        >
          <SubtitleMark color={theme.palette.primary.main} />
          <Typography
            variant="subtitle2"
            component="h3"
            sx={{ fontWeight: 600, color: "text.primary" }}
          >
            {title}
          </Typography>
          {time && (
            <Typography
              variant="code"
              component="span"
              sx={{
                color: "text.secondary",
              }}
            >
              {time}
            </Typography>
          )}
        </Box>
        {rule}
      </Box>
      <Box
        component="dl"
        sx={{
          m: 0,
          mt: 1.5,
          mx: "auto",
          width: "fit-content",
          maxWidth: "100%",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: 5,
          rowGap: 1,
          px: 3.5,
          py: 2,
          borderRadius: `${theme.layout.radius.control}px`,
          border: `1px solid ${theme.palette.ui.borderMed}`,
          bgcolor: "background.box",
        }}
      >
        {changes.map((change) => (
          <Box
            key={change.key}
            sx={{
              display: "inline-flex",
              alignItems: "baseline",
              flexWrap: "wrap",
              columnGap: 1.25,
              minWidth: 0,
              fontSize: "subtitle2.fontSize",
            }}
          >
            <Box component="dt" sx={{ color: "text.secondary" }}>
              {change.label}
            </Box>
            <Box
              component="dd"
              sx={{
                m: 0,
                minWidth: 0,
                display: "inline-flex",
                flexWrap: "wrap",
                alignItems: "baseline",
                columnGap: 1.25,
                fontFamily: "fontFamilyMono",
              }}
            >
              <Box
                component="span"
                sx={{ color: "text.secondary", overflowWrap: "anywhere" }}
              >
                {change.from}
              </Box>
              <ArrowForwardRoundedIcon
                titleAccess={t("generative:history.changedTo")}
                sx={{
                  fontSize: 13,
                  color: "primary.main",
                  flexShrink: 0,
                  alignSelf: "center",
                }}
              />
              <Box
                component="span"
                sx={{
                  fontWeight: 600,
                  color: "text.primary",
                  overflowWrap: "anywhere",
                }}
              >
                {change.to}
              </Box>
            </Box>
          </Box>
        ))}
      </Box>
    </Box>
  );
}
