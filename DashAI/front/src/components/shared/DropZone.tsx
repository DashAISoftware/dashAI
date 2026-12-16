import {
  useState,
  type DragEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import UploadFileOutlinedIcon from "@mui/icons-material/UploadFileOutlined";
import { useTranslation } from "react-i18next";
import { dashButtonSx } from "../../styles/dashButton";
import { iconTileSx } from "../../styles/surfaces";

interface DropZoneProps {
  title: string;
  hint?: ReactNode;
  prompt: string;
  buttonLabel: string;
  extensions?: string[];
  onDropFiles: (files: File[]) => void;
  onBrowse: () => void;
  dataTour?: string;
}

export default function DropZone({
  title,
  hint,
  prompt,
  buttonLabel,
  extensions = [],
  onDropFiles,
  onBrowse,
  dataTour,
}: DropZoneProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const [dragActive, setDragActive] = useState(false);
  const { radius, motion } = theme.layout;

  const handleDrag = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (event.type === "dragenter" || event.type === "dragover")
      setDragActive(true);
    else if (event.type === "dragleave") setDragActive(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setDragActive(false);
    const files = Array.from(event.dataTransfer.files ?? []);
    if (files.length > 0) onDropFiles(files);
  };

  return (
    <Box
      role="button"
      tabIndex={0}
      aria-label={`${title}. ${prompt}`}
      data-tour={dataTour}
      onClick={onBrowse}
      onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onBrowse();
        }
      }}
      onDragEnter={handleDrag}
      onDragOver={handleDrag}
      onDragLeave={handleDrag}
      onDrop={handleDrop}
      sx={{
        minHeight: 300,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 3,
        px: 6,
        py: 8,
        textAlign: "center",
        cursor: "pointer",
        borderRadius: `${radius.sheet - 2}px`,
        border: `1.5px dashed ${
          dragActive ? theme.palette.primary.main : theme.palette.ui.borderDark
        }`,
        bgcolor: dragActive
          ? alpha(theme.palette.primary.main, 0.06)
          : "background.box",
        transition: `border-color ${motion.base} ${motion.easing}, background-color ${motion.base} ${motion.easing}`,
        "&:hover": { borderColor: theme.palette.primary.main },
        "&:focus-visible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: 2,
        },
      }}
    >
      <Box sx={iconTileSx(theme, theme.palette.primary.main, 48)}>
        <UploadFileOutlinedIcon sx={{ fontSize: 26 }} />
      </Box>
      <Box>
        <Typography variant="h5" component="p">
          {title}
        </Typography>
        {hint && (
          <Typography
            variant="subtitle2"
            sx={{ color: "text.secondary", mt: 0.5 }}
          >
            {hint}
          </Typography>
        )}
      </Box>
      <Typography variant="subtitle1" sx={{ color: "text.secondary" }}>
        {dragActive ? t("datasets:upload.dropToAdd") : prompt}
      </Typography>
      {!dragActive && (
        <Box component="span" aria-hidden sx={dashButtonSx(theme, "primary")}>
          <UploadFileOutlinedIcon />
          {buttonLabel}
        </Box>
      )}
      {extensions.length > 0 && (
        <Box
          sx={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "center",
            gap: 1.5,
          }}
        >
          <Typography variant="caption" color="text.secondary">
            {t("datasets:upload.accepted")}
          </Typography>
          {extensions.map((extension) => (
            <Box
              key={extension}
              component="span"
              sx={{
                height: 22,
                px: 2,
                display: "inline-flex",
                alignItems: "center",
                borderRadius: 999,
                border: `1px solid ${theme.palette.ui.borderMed}`,
                bgcolor: "background.paper",
                fontFamily: "fontFamilyMono",
                fontSize: "code.fontSize",
                color: "text.secondary",
              }}
            >
              {extension}
            </Box>
          ))}
        </Box>
      )}
    </Box>
  );
}
