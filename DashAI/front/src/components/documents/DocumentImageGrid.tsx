import { memo } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { normalizeUrl } from "../../utils/urlUtils";
import type { ContentItem } from "./documentTypes";

interface DocumentImageGridProps {
  images: ContentItem[];
  onOpen: (position: number) => void;
}

function DocumentImageGrid({ images, onOpen }: DocumentImageGridProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  return (
    <Box
      sx={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))",
        gap: 3,
      }}
    >
      {images.map((image) => {
        const alt =
          typeof image.attrs?.alt === "string" && image.attrs.alt
            ? image.attrs.alt
            : t("datasets:document.imageAlt", {
                position: image.position + 1,
              });
        return (
          <ButtonBase
            key={image.position}
            onClick={() => onOpen(image.position)}
            focusRipple
            sx={{
              display: "flex",
              flexDirection: "column",
              alignItems: "stretch",
              textAlign: "left",
              border: `1px solid ${theme.palette.ui.borderMed}`,
              borderRadius: `${theme.layout.radius.surface}px`,
              overflow: "hidden",
              bgcolor: "background.paper",
              transition: `border-color ${theme.layout.motion.fast}`,
              "&:hover": { borderColor: "primary.main" },
              "&.Mui-focusVisible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: 2,
              },
            }}
          >
            <Box
              sx={{
                height: 150,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                bgcolor: "background.box",
              }}
            >
              <Box
                component="img"
                src={normalizeUrl(image.url ?? "")}
                alt={alt}
                loading="lazy"
                sx={{
                  maxWidth: "100%",
                  maxHeight: "100%",
                  objectFit: "contain",
                }}
              />
            </Box>
            <Typography
              sx={{
                px: 3,
                py: 2,
                fontSize: 12,
                color: "text.secondary",
                borderTop: `1px solid ${theme.palette.divider}`,
              }}
            >
              {image.page !== null && image.page !== undefined
                ? t("datasets:document.imagePlace", {
                    position: image.position + 1,
                    page: image.page,
                  })
                : t("datasets:document.itemPosition", {
                    position: image.position + 1,
                  })}
            </Typography>
          </ButtonBase>
        );
      })}
    </Box>
  );
}

export default memo(DocumentImageGrid);
