import { useState, type ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import api from "../../../api/api";
import KindPill from "../../documents/KindPill";
import HoverCard from "../../shared/HoverCard";
import { CategoryIcon as CategoryIconView } from "./CategoryIcon";
import type { NotebookTool } from "./ToolRow";

const CategoryIcon = CategoryIconView as unknown as ComponentType<{
  icon?: string;
  color?: string;
}>;

const failedImages = new Set<string>();

interface HoverToolInfoProps {
  anchorEl: HTMLElement | null;
  hoveredTool: NotebookTool | null;
  handleMouseLeave: () => void;
}

function ToolPreview({ tool }: { tool: NotebookTool }) {
  const theme = useTheme();
  const src = `${api.defaults.baseURL}/v1/component/image/${tool.name}/`;
  const hasImage = Boolean(tool.metadata?.image_preview);
  const [failed, setFailed] = useState(
    () => !hasImage || failedImages.has(src),
  );
  const [loaded, setLoaded] = useState(false);
  const tone = tool.metadata?.color || theme.palette.primary.main;
  const dark = theme.palette.mode === "dark";

  return (
    <Box
      sx={{
        height: 160,
        bgcolor: failed ? alpha(tone, dark ? 0.08 : 0.05) : "background.box",
        borderBottom: `1px solid ${theme.palette.divider}`,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      {failed ? (
        <Box
          aria-hidden
          sx={{
            width: 64,
            height: 64,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: `${theme.layout.radius.sheet}px`,
            bgcolor: alpha(tone, dark ? 0.2 : 0.12),
            boxShadow: `inset 0 0 0 1px ${alpha(tone, 0.16)}`,
            "& svg": { fontSize: "32px !important" },
          }}
        >
          <CategoryIcon icon={tool.metadata?.icon} color={tone} />
        </Box>
      ) : (
        <Box
          component="img"
          src={src}
          alt={tool.display_name ?? tool.name}
          onLoad={() => setLoaded(true)}
          onError={() => {
            failedImages.add(src);
            setFailed(true);
          }}
          sx={{
            display: "block",
            width: "100%",
            height: "100%",
            objectFit: "cover",
            visibility: loaded ? "visible" : "hidden",
          }}
        />
      )}
    </Box>
  );
}

export default function HoverToolInfo({
  anchorEl,
  hoveredTool,
  handleMouseLeave,
}: HoverToolInfoProps) {
  const { t } = useTranslation(["common"]);

  return (
    <HoverCard anchorEl={anchorEl} onClose={handleMouseLeave}>
      {hoveredTool && (
        <>
          <ToolPreview key={hoveredTool.name} tool={hoveredTool} />
          <Box sx={{ px: 4, pt: 3, pb: 3.5 }}>
            <KindPill
              label={hoveredTool.metadata.category ?? t("common:other")}
              color={hoveredTool.metadata.color}
              selected
            />
            <Typography
              variant="subtitle1"
              component="h2"
              sx={{ mt: 2, fontWeight: 700, lineHeight: 1.35 }}
            >
              {hoveredTool.display_name ?? hoveredTool.name}
            </Typography>
            {hoveredTool.description && (
              <Typography
                variant="subtitle2"
                sx={{
                  mt: 1.5,
                  lineHeight: 1.5,
                  color: "text.secondary",
                }}
              >
                {hoveredTool.description}
              </Typography>
            )}
          </Box>
        </>
      )}
    </HoverCard>
  );
}
