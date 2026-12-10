import type { ComponentType } from "react";
import { Box, Popover, Typography } from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import {
  floatingPanelSx as floatingPanelSxJs,
  iconTileSx as iconTileSxJs,
} from "../../../styles/surfaces";
import { ModelIcon as ModelIconView } from "./ModelIcon";

export interface HoveredModel {
  name: string;
  display_name?: string | null;
  description?: string | null;
  color?: string;
  download_size_bytes?: number | null;
  metadata?: {
    icon?: string;
    color?: string;
    description?: string | null;
    download_size_bytes?: number | null;
    [key: string]: unknown;
  } | null;
  [key: string]: unknown;
}

interface HoverModelInfoProps {
  anchorEl: HTMLElement | null;
  hoveredModel: HoveredModel | null;
  handleMouseLeave: () => void;
}

const floatingPanelSx = floatingPanelSxJs as unknown as (
  theme: Theme,
) => Record<string, unknown>;
const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  tone: string,
  size?: number,
) => Record<string, unknown>;
const ModelIcon = ModelIconView as unknown as ComponentType<{
  iconName?: string;
  color?: string;
}>;

const formatSize = (bytes?: number | null) => {
  if (!bytes) return null;
  const mb = bytes / 1024 / 1024;
  if (mb >= 1024) return `${(mb / 1024).toFixed(1)} GB`;
  return `${Math.round(mb)} MB`;
};

export default function HoverModelInfo({
  anchorEl,
  hoveredModel,
  handleMouseLeave,
}: HoverModelInfoProps) {
  const { t } = useTranslation(["common", "custom"]);
  const theme = useTheme();
  const tone =
    hoveredModel?.color ||
    hoveredModel?.metadata?.color ||
    theme.palette.primary.main;
  const size = formatSize(
    hoveredModel?.metadata?.download_size_bytes ||
      hoveredModel?.download_size_bytes,
  );

  return (
    <Popover
      open={Boolean(anchorEl)}
      anchorEl={anchorEl}
      onClose={handleMouseLeave}
      anchorOrigin={{ vertical: "center", horizontal: "left" }}
      transformOrigin={{ vertical: "center", horizontal: "right" }}
      disableRestoreFocus
      sx={{ pointerEvents: "none" }}
      slotProps={{
        paper: {
          sx: {
            ...floatingPanelSx(theme),
            ml: -2,
            width: 320,
            maxWidth: "calc(100vw - 32px)",
            overflow: "hidden",
          },
        },
      }}
    >
      {hoveredModel && (
        <>
          <Box sx={{ px: 4, pt: 3.5, pb: 3.5 }}>
            <Box sx={{ display: "flex", alignItems: "center", gap: 2.5 }}>
              <Box
                sx={{
                  ...iconTileSx(theme, tone, 32),
                  "& svg": { fontSize: 18 },
                }}
              >
                <ModelIcon
                  iconName={hoveredModel.metadata?.icon || "Science"}
                  color={tone}
                />
              </Box>
              <Typography
                component="h2"
                sx={{ fontSize: 14.5, fontWeight: 700, lineHeight: 1.35 }}
              >
                {hoveredModel.display_name || hoveredModel.name}
              </Typography>
            </Box>
            <Typography
              sx={{
                mt: 2,
                fontSize: 13,
                lineHeight: 1.5,
                color: "text.secondary",
              }}
            >
              {hoveredModel.description ||
                hoveredModel.metadata?.description ||
                t("common:noDescription")}
            </Typography>
          </Box>
          {size && (
            <Typography
              sx={{
                px: 4,
                py: 2.5,
                fontSize: 12,
                color: "text.secondary",
                bgcolor: "background.box",
                borderTop: `1px solid ${theme.palette.divider}`,
              }}
            >
              {t("custom:modelSize", { size })}
            </Typography>
          )}
        </>
      )}
    </Popover>
  );
}
