import { useState, type MouseEvent, type SyntheticEvent } from "react";
import { Box, ButtonBase } from "@mui/material";
import {
  alpha,
  useTheme,
  type SxProps,
  type Theme,
} from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import ImagePreviewDialog from "./ImagePreviewDialog";

interface ZoomableImageProps {
  src: string;
  alt: string;
  subtitle?: string | null;
  iconColor?: string;
  sx?: SxProps<Theme>;
  imgSx?: SxProps<Theme>;
}

const stop = (event: SyntheticEvent) => event.stopPropagation();

export default function ZoomableImage({
  src,
  alt,
  subtitle = null,
  iconColor,
  sx = [],
  imgSx = [],
}: ZoomableImageProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const [open, setOpen] = useState(false);

  const handleOpen = (event: MouseEvent<HTMLButtonElement>) => {
    event.stopPropagation();
    setOpen(true);
  };

  return (
    <>
      <ButtonBase
        disableRipple
        onClick={handleOpen}
        aria-label={t("datasets:document.enlargeImage", { name: alt })}
        aria-haspopup="dialog"
        sx={[
          {
            display: "inline-flex",
            maxWidth: "100%",
            borderRadius: `${theme.layout.radius.control}px`,
            cursor: "zoom-in",
            transition: `outline-color ${theme.layout.motion.fast}`,
            outline: "1px solid transparent",
            outlineOffset: 2,
            "&:hover": {
              outlineColor: alpha(theme.palette.primary.main, 0.5),
            },
            "&.Mui-focusVisible": {
              outline: `2px solid ${theme.palette.primary.main}`,
            },
          },
          ...(Array.isArray(sx) ? sx : [sx]),
        ]}
      >
        <Box
          component="img"
          src={src}
          alt={alt}
          loading="lazy"
          sx={[
            { display: "block", maxWidth: "100%" },
            ...(Array.isArray(imgSx) ? imgSx : [imgSx]),
          ]}
        />
      </ButtonBase>
      <Box
        component="span"
        onClick={stop}
        onKeyDown={stop}
        sx={{ display: "contents" }}
      >
        <ImagePreviewDialog
          open={open}
          onClose={() => setOpen(false)}
          src={src}
          alt={alt}
          title={alt}
          subtitle={subtitle}
          iconColor={iconColor}
        />
      </Box>
    </>
  );
}
