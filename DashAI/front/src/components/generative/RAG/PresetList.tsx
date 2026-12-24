import { useState, type KeyboardEvent } from "react";
import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";
import PresetInfoDialog from "./PresetInfoDialog";

export interface PresetOption {
  key: string;
  display_name: string;
  description?: string | null;
  what_it_does?: string | null;
  recommended_for?: string | null;
  component?: string;
  params?: Record<string, unknown>;
}

interface PresetListProps<T extends PresetOption> {
  presets: T[];
  activeKey?: string | null;
  onSelect: (preset: T) => void;
  disabled?: boolean;
}

export default function PresetList<T extends PresetOption>({
  presets,
  activeKey = null,
  onSelect,
  disabled = false,
}: PresetListProps<T>) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);
  const { radius, motion, dash } = theme.layout;
  const [infoPreset, setInfoPreset] = useState<T | null>(null);

  return (
    <>
      <Box
        component="ul"
        sx={{
          listStyle: "none",
          m: 0,
          p: 0,
          overflow: "hidden",
          border: `1px solid ${theme.palette.divider}`,
          borderRadius: `${radius.surface}px`,
          bgcolor: "background.paper",
        }}
      >
        {presets.map((preset) => {
          const isSelected = activeKey === preset.key;
          const choose = () => {
            if (!disabled) onSelect(preset);
          };
          const infoLabel = t("generative:rag.config.presetInfo.open", {
            name: preset.display_name,
          });
          return (
            <Box
              key={preset.key}
              component="li"
              sx={{
                position: "relative",
                display: "flex",
                alignItems: "center",
                bgcolor: isSelected
                  ? alpha(theme.palette.primary.main, 0.07)
                  : "transparent",
                borderTop: `1px solid ${theme.palette.divider}`,
                "&:first-of-type": { borderTop: "none" },
                transition: `background-color ${motion.fast} ${motion.easing}`,
                "&::before": {
                  content: '""',
                  position: "absolute",
                  left: 0,
                  top: 8,
                  bottom: 8,
                  width: 3,
                  borderRadius: "0 2px 2px 0",
                  bgcolor: isSelected ? "primary.main" : "transparent",
                  transform: `skewY(${dash.slope})`,
                },
              }}
            >
              <Box
                role="button"
                tabIndex={disabled ? -1 : 0}
                aria-pressed={isSelected}
                aria-disabled={disabled || undefined}
                onClick={choose}
                onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
                  if (event.target !== event.currentTarget) return;
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    choose();
                  }
                }}
                sx={{
                  flex: 1,
                  minWidth: 0,
                  alignSelf: "stretch",
                  display: "flex",
                  alignItems: "center",
                  gap: 2,
                  pl: 3.5,
                  pr: 1.5,
                  py: 2,
                  cursor: disabled ? "default" : "pointer",
                  opacity: disabled ? 0.6 : 1,
                  transition: `background-color ${motion.fast} ${motion.easing}`,
                  "&:hover": disabled
                    ? {}
                    : {
                        bgcolor: isSelected
                          ? alpha(theme.palette.primary.main, 0.03)
                          : theme.palette.action.hover,
                      },
                  "&:focus-visible": {
                    outline: `2px solid ${theme.palette.primary.main}`,
                    outlineOffset: -2,
                  },
                }}
              >
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography
                    variant="subtitle2"
                    sx={{
                      fontWeight: 600,
                      color: isSelected ? "primary.main" : "text.primary",
                    }}
                  >
                    {preset.display_name}
                  </Typography>
                  {preset.description && (
                    <Typography
                      variant="body2"
                      sx={{
                        mt: 0.25,
                        lineHeight: 1.4,
                        color: "text.secondary",
                        display: "-webkit-box",
                        WebkitLineClamp: 2,
                        WebkitBoxOrient: "vertical",
                        overflow: "hidden",
                      }}
                    >
                      {preset.description}
                    </Typography>
                  )}
                </Box>
                <CheckCircleIcon
                  color="primary"
                  sx={{
                    fontSize: 17,
                    flexShrink: 0,
                    visibility: isSelected ? "visible" : "hidden",
                  }}
                />
              </Box>
              <Tooltip title={infoLabel}>
                <IconButton
                  size="small"
                  aria-label={infoLabel}
                  onClick={() => setInfoPreset(preset)}
                  sx={{
                    flexShrink: 0,
                    mr: 1.5,
                    color: isSelected ? "primary.main" : "text.secondary",
                  }}
                >
                  <InfoOutlinedIcon sx={{ fontSize: 18 }} />
                </IconButton>
              </Tooltip>
            </Box>
          );
        })}
      </Box>
      <PresetInfoDialog
        open={infoPreset !== null}
        onClose={() => setInfoPreset(null)}
        preset={infoPreset}
      />
    </>
  );
}
