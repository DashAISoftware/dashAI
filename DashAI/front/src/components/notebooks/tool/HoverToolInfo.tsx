import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import api from "../../../api/api";
import KindPill from "../../documents/KindPill";
import HoverCard from "../../shared/HoverCard";
import type { NotebookTool } from "./ToolRow";

interface HoverToolInfoProps {
  anchorEl: HTMLElement | null;
  hoveredTool: NotebookTool | null;
  handleMouseLeave: () => void;
}

export default function HoverToolInfo({
  anchorEl,
  hoveredTool,
  handleMouseLeave,
}: HoverToolInfoProps) {
  const { t } = useTranslation(["common"]);
  const theme = useTheme();

  return (
    <HoverCard anchorEl={anchorEl} onClose={handleMouseLeave}>
      {hoveredTool && (
        <>
          <Box
            sx={{
              height: 160,
              bgcolor: "background.box",
              borderBottom: `1px solid ${theme.palette.divider}`,
            }}
          >
            <Box
              component="img"
              src={`${api.defaults.baseURL}/v1/component/image/${hoveredTool.name}/`}
              alt={hoveredTool.display_name ?? hoveredTool.name}
              sx={{
                display: "block",
                width: "100%",
                height: "100%",
                objectFit: "cover",
              }}
            />
          </Box>
          <Box sx={{ px: 4, pt: 3, pb: 3.5 }}>
            <KindPill
              label={hoveredTool.metadata.category ?? t("common:other")}
              color={hoveredTool.metadata.color}
              selected
            />
            <Typography
              component="h2"
              sx={{ mt: 2, fontSize: 14.5, fontWeight: 700, lineHeight: 1.35 }}
            >
              {hoveredTool.display_name ?? hoveredTool.name}
            </Typography>
            {hoveredTool.description && (
              <Typography
                sx={{
                  mt: 1.5,
                  fontSize: 13,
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
