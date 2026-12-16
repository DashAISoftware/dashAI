import { useRef, useState, type ChangeEvent } from "react";
import {
  Box,
  CircularProgress,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import DescriptionOutlinedIcon from "@mui/icons-material/DescriptionOutlined";
import CloseIcon from "@mui/icons-material/Close";
import { useTranslation } from "react-i18next";
import DropZone from "./DropZone";
import { iconTileSx } from "../../styles/surfaces";

type UploadState = "empty" | "loading" | "loaded";

interface UploadProps {
  onFileUpload: (files: File[] | null, url: string) => unknown;
  title?: string;
  emptyUploadText?: string;
  extensions?: string[];
  multiple?: boolean;
}

export default function Upload({
  onFileUpload,
  title,
  emptyUploadText,
  extensions = [],
  multiple = false,
}: UploadProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const [state, setState] = useState<UploadState>("empty");
  const [fileNames, setFileNames] = useState<string[]>([]);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const take = async (files: File[]) => {
    const chosen = multiple ? files : files.slice(0, 1);
    if (chosen.length === 0) return;
    setState("loading");
    await onFileUpload(chosen, "");
    setState("loaded");
    setFileNames(chosen.map((file) => file.name));
  };

  const handleSelect = (event: ChangeEvent<HTMLInputElement>) => {
    if (state !== "empty") return;
    void take(Array.from(event.target.files ?? []));
  };

  const clear = () => {
    onFileUpload(null, "");
    setState("empty");
    setFileNames([]);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <Box sx={{ width: "100%" }}>
      <input
        type="file"
        ref={inputRef}
        style={{ display: "none" }}
        onChange={handleSelect}
        multiple={multiple}
        {...(extensions.length ? { accept: extensions.join(",") } : {})}
      />
      {state === "empty" && (
        <DropZone
          title={title ?? t("datasets:upload.documentTitle")}
          hint={emptyUploadText}
          prompt={t("datasets:label.dragAndDropFileHere")}
          buttonLabel={t("datasets:button.uploadFile")}
          extensions={extensions}
          onDropFiles={(files) => void take(files)}
          onBrowse={() => inputRef.current?.click()}
        />
      )}
      {state === "loading" && (
        <Box
          role="status"
          sx={{
            minHeight: 300,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 3,
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
            border: `1px solid ${theme.palette.ui.borderMed}`,
          }}
        >
          <CircularProgress size={24} />
          <Typography variant="body1" color="text.secondary">
            {t("datasets:upload.readingFile")}
          </Typography>
        </Box>
      )}
      {state === "loaded" && (
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 3,
            p: 4,
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
            border: `1px solid ${theme.palette.ui.borderMed}`,
            bgcolor: "background.paper",
          }}
        >
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 44)}>
            <DescriptionOutlinedIcon sx={{ fontSize: 24 }} />
          </Box>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography variant="body2" sx={{ color: "text.secondary" }}>
              {t("datasets:upload.fileReady")}
            </Typography>
            {fileNames.map((name) => (
              <Typography
                variant="subtitle1"
                key={name}
                noWrap
                sx={{ fontWeight: 600 }}
              >
                {name}
              </Typography>
            ))}
          </Box>
          <Tooltip title={t("datasets:upload.removeFile")}>
            <IconButton
              aria-label={t("datasets:upload.removeFile")}
              onClick={clear}
            >
              <CloseIcon />
            </IconButton>
          </Tooltip>
        </Box>
      )}
    </Box>
  );
}
