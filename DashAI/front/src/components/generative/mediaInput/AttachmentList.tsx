import type { ComponentType } from "react";
import { Box, IconButton, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import { useTranslation } from "react-i18next";
import { iconTileSx } from "../../../styles/surfaces";
import { MEDIA_KINDS as MEDIA_KINDS_JS } from "./constants";

const MEDIA_KINDS = MEDIA_KINDS_JS as unknown as Record<
  string,
  { icon: ComponentType<SvgIconProps> }
>;

interface AttachmentListProps {
  activeKinds: string[];
  filesByKind: Record<string, File[] | undefined>;
  previewsByKind: Record<string, string[] | undefined>;
  onRemove: (kind: string, index: number) => void;
}

export default function AttachmentList({
  activeKinds,
  filesByKind,
  previewsByKind,
  onRemove,
}: AttachmentListProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);
  const items = activeKinds.flatMap((kind) =>
    (filesByKind[kind] ?? []).map((file, index) => ({
      kind,
      index,
      file,
      preview: previewsByKind[kind]?.[index],
    })),
  );
  if (items.length === 0) return null;

  return (
    <Box
      component="ul"
      sx={{
        listStyle: "none",
        m: 0,
        px: 3,
        pt: 3,
        display: "flex",
        flexWrap: "wrap",
        gap: 2,
      }}
    >
      {items.map(({ kind, index, file, preview }) => {
        const Icon = MEDIA_KINDS[kind]?.icon;
        const isImage = kind === "Image" && preview;
        return (
          <Box
            component="li"
            key={`${kind}-${index}-${file.name}`}
            sx={{
              display: "inline-flex",
              alignItems: "center",
              gap: 1.5,
              height: 44,
              maxWidth: 260,
              pl: 1,
              pr: 0.75,
              borderRadius: `${theme.layout.radius.control}px`,
              border: `1px solid ${theme.palette.ui.borderMed}`,
              bgcolor: "background.box",
            }}
          >
            {isImage ? (
              <Box
                component="img"
                src={preview}
                alt={file.name}
                sx={{
                  width: 34,
                  height: 34,
                  flexShrink: 0,
                  objectFit: "cover",
                  borderRadius: `${theme.layout.radius.control - 2}px`,
                }}
              />
            ) : (
              <Box sx={iconTileSx(theme, theme.palette.primary.main, 32)}>
                {Icon && <Icon sx={{ fontSize: 17 }} />}
              </Box>
            )}
            <Typography
              variant="subtitle2"
              noWrap
              title={file.name}
              sx={{ minWidth: 0, flex: 1 }}
            >
              {file.name}
            </Typography>
            <IconButton
              size="small"
              aria-label={t("generative:attach.remove", { name: file.name })}
              onClick={() => onRemove(kind, index)}
              sx={{
                width: 26,
                height: 26,
                flexShrink: 0,
                color: "text.secondary",
                "&:hover": { color: "error.main" },
              }}
            >
              <CloseRoundedIcon sx={{ fontSize: 16 }} />
            </IconButton>
          </Box>
        );
      })}
    </Box>
  );
}
