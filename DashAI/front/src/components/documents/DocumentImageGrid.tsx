import { memo, useState } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { normalizeUrl } from "../../utils/urlUtils";
import DashButton from "../shared/DashButton";
import ImagePreviewDialog from "../shared/ImagePreviewDialog";
import type { ContentItem } from "./documentTypes";

interface DocumentImageGridProps {
  images: ContentItem[];
  onOpen: (position: number) => void;
}

function DocumentImageGrid({ images, onOpen }: DocumentImageGridProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const [preview, setPreview] = useState<ContentItem | null>(null);
  const altOf = (image: ContentItem) =>
    typeof image.attrs?.alt === "string" && image.attrs.alt
      ? image.attrs.alt
      : t("datasets:document.imageAlt", { position: image.position + 1 });
  return (
    <>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))",
          gap: 3,
        }}
      >
        {images.map((image) => {
          const alt = altOf(image);
          return (
            <ButtonBase
              key={image.position}
              onClick={() => setPreview(image)}
              focusRipple
              aria-label={t("datasets:document.enlargeImage", { name: alt })}
              aria-haspopup="dialog"
              sx={{
                display: "flex",
                flexDirection: "column",
                alignItems: "stretch",
                textAlign: "left",
                border: `1px solid ${theme.palette.ui.borderMed}`,
                borderRadius: `${theme.layout.radius.surface}px`,
                overflow: "hidden",
                bgcolor: "background.paper",
                cursor: "zoom-in",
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
                variant="body2"
                sx={{
                  px: 3,
                  py: 2,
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
      {preview && (
        <ImagePreviewDialog
          open
          onClose={() => setPreview(null)}
          src={normalizeUrl(preview.url ?? "")}
          alt={altOf(preview)}
          title={altOf(preview)}
          subtitle={
            preview.page !== null && preview.page !== undefined
              ? t("datasets:document.pageLabel", { page: preview.page })
              : null
          }
          secondaryAction={
            <DashButton
              tone="secondary"
              onClick={() => {
                setPreview(null);
                onOpen(preview.position);
              }}
            >
              {t("datasets:document.showInDocument")}
            </DashButton>
          }
        />
      )}
    </>
  );
}

export default memo(DocumentImageGrid);
