import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import SwapHorizRoundedIcon from "@mui/icons-material/SwapHorizRounded";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import { useTranslation } from "react-i18next";
import { iconTileSx } from "../../styles/surfaces";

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
  const Icon = isModelChange ? SwapHorizRoundedIcon : TuneRoundedIcon;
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
      sx={{ width: "100%", maxWidth: 640, mx: "auto", py: 1.5 }}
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
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 22)}>
            <Icon sx={{ fontSize: 14 }} />
          </Box>
          <Typography
            component="h3"
            sx={{ fontSize: 12.5, fontWeight: 600, color: "text.primary" }}
          >
            {title}
          </Typography>
          {time && (
            <Typography
              component="span"
              sx={{
                fontSize: 11.5,
                fontFamily: "fontFamilyMono",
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
          display: "grid",
          gridTemplateColumns: "auto minmax(0, auto)",
          alignItems: "baseline",
          columnGap: 4,
          rowGap: 1.25,
          px: 3.5,
          py: 2.5,
          borderRadius: `${theme.layout.radius.control + 2}px`,
          border: `1px solid ${theme.palette.ui.borderMed}`,
          bgcolor: "background.box",
        }}
      >
        {changes.map((change) => (
          <Box key={change.key} sx={{ display: "contents" }}>
            <Box
              component="dt"
              sx={{ fontSize: 12.5, color: "text.secondary" }}
            >
              {change.label}
            </Box>
            <Box
              component="dd"
              sx={{
                m: 0,
                minWidth: 0,
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                columnGap: 1.5,
                rowGap: 0.5,
                fontFamily: "fontFamilyMono",
                fontSize: 12.5,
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
                sx={{ fontSize: 14, color: "primary.main", flexShrink: 0 }}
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
