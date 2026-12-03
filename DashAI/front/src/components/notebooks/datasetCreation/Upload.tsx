import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type ComponentType,
  type MouseEvent,
} from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InsertDriveFileOutlinedIcon from "@mui/icons-material/InsertDriveFileOutlined";
import JSZip from "jszip";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import PreviewDatasetView from "./PreviewDataset";
import DropZone from "../../shared/DropZone";
import { useTourContext } from "../../tour/TourProvider";

type UploadState = "empty" | "loading" | "loaded";

interface LoaderRef {
  name?: string;
  display_name?: string;
  metadata?: { supported_extensions?: string[] };
}

interface PreviewMetrics {
  colCount: number;
  estRows: number;
}

interface UploadProps {
  onFileUpload: (file: File | null, url: string) => void;
  initialFile?: File | null;
  formValues?: Record<string, unknown>;
  selectedDataloader?: LoaderRef | string | null;
  formSubmitRef?: unknown;
  onPreviewError?: (error: boolean) => void;
  onTypesChanged?: (types: unknown) => void;
  onColumnRename?: (oldName: string, newName: string) => void;
  onPreviewLoaded?: () => void;
  onPreviewMetrics?: (metrics: PreviewMetrics) => void;
}

const PreviewDataset = PreviewDatasetView as unknown as ComponentType<{
  datasetData: { file: File | null; params: Record<string, unknown> };
  onChangeDataset: (event: MouseEvent<HTMLElement>) => void;
  onPreviewError?: (error: boolean) => void;
  onTypesChanged?: (types: unknown) => void;
  onColumnRename?: (oldName: string, newName: string) => void;
  onPreviewLoaded?: () => void;
  onPreviewMetrics?: (metrics: PreviewMetrics) => void;
}>;

const IMAGE_EXTENSIONS = [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"];

const allowedExtensions = (accept?: string) => {
  if (!accept) return [];
  return accept
    .split(",")
    .map((part) => part.trim().toLowerCase())
    .flatMap((part) => {
      if (part.startsWith(".")) return [part];
      if (part === "image/*") return IMAGE_EXTENSIONS;
      return [];
    });
};

export default function Upload({
  onFileUpload,
  initialFile = null,
  formValues = {},
  selectedDataloader = null,
  onPreviewError,
  onTypesChanged,
  onColumnRename,
  onPreviewLoaded,
  onPreviewMetrics,
}: UploadProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext() as unknown as { run?: boolean } | null;
  const [state, setState] = useState<UploadState>(
    initialFile ? "loaded" : "empty",
  );
  const [file, setFile] = useState<File | null>(initialFile);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const wrapperRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!wrapperRef.current || !tourContext?.run) return;
    const observer = new ResizeObserver(() =>
      window.dispatchEvent(new Event("resize")),
    );
    observer.observe(wrapperRef.current);
    return () => observer.disconnect();
  }, [tourContext?.run]);

  const loaderObject =
    typeof selectedDataloader === "object" ? selectedDataloader : null;
  const extensions = loaderObject?.metadata?.supported_extensions ?? [];
  const acceptAttr = extensions.length ? extensions.join(",") : undefined;

  const isAccepted = (candidate: File) => {
    if (!acceptAttr) return true;
    const parts = acceptAttr
      .split(",")
      .map((part) => part.trim().toLowerCase());
    const name = candidate.name.toLowerCase();
    const type = (candidate.type || "").toLowerCase();
    return parts.some((part) => {
      if (part.startsWith(".")) return name.endsWith(part);
      if (part.endsWith("/*")) return type.startsWith(`${part.split("/")[0]}/`);
      return type === part;
    });
  };

  const zipHasCompatibleFiles = async (candidate: File) => {
    const allowed = allowedExtensions(acceptAttr);
    if (allowed.length === 0) return true;
    try {
      const zip = await JSZip.loadAsync(await candidate.arrayBuffer());
      let found = false;
      zip.forEach((relativePath, entry) => {
        if (found || entry.dir) return;
        const lower = relativePath.toLowerCase();
        if (allowed.some((extension) => lower.endsWith(extension)))
          found = true;
      });
      return found;
    } catch (error) {
      enqueueSnackbar(t("datasets:error.loadingDatasetPreview"), {
        variant: "error",
      });
      console.error("Error reading zip for validation:", error);
      return false;
    }
  };

  const accept = async (candidate?: File | null) => {
    if (!candidate) return;
    if (!isAccepted(candidate)) {
      enqueueSnackbar(t("datasets:error.fileTypeNotAllowed"), {
        variant: "error",
      });
      if (inputRef.current) inputRef.current.value = "";
      return;
    }
    if (
      candidate.name.toLowerCase().endsWith(".zip") &&
      !(await zipHasCompatibleFiles(candidate))
    ) {
      enqueueSnackbar(t("datasets:error.zipContentsNotCompatible"), {
        variant: "error",
      });
      if (inputRef.current) inputRef.current.value = "";
      return;
    }
    setState("loading");
    onFileUpload(candidate, "");
    setFile(candidate);
    setState("loaded");
  };

  const handleSelect = (event: ChangeEvent<HTMLInputElement>) => {
    if (state === "loading") return;
    void accept(event.target.files?.[0]);
  };

  const datasetData = useMemo(() => {
    const dataloaderName = loaderObject
      ? loaderObject.name || loaderObject.display_name || null
      : selectedDataloader;
    const previewValues = { ...(formValues || {}) };
    delete previewValues.compute_metadata;
    return {
      file,
      params: {
        ...previewValues,
        inference_rows:
          previewValues.inference_rows != null
            ? previewValues.inference_rows
            : 1000,
        ...(dataloaderName ? { dataloader_name: dataloaderName } : {}),
      },
    };
  }, [file, formValues, selectedDataloader]);

  return (
    <Box ref={wrapperRef} data-tour="upload-area" sx={{ width: "100%" }}>
      <input
        type="file"
        ref={inputRef}
        style={{ display: "none" }}
        onChange={handleSelect}
        {...(acceptAttr ? { accept: acceptAttr } : {})}
      />
      {state === "empty" && (
        <DropZone
          title={t("datasets:label.uploadYourDataset")}
          hint={t("datasets:label.ifYourDatasetHaveSplits")}
          prompt={t("datasets:label.dragAndDropFileHere")}
          buttonLabel={t("datasets:button.uploadFile")}
          extensions={extensions}
          onDropFiles={(files) => void accept(files[0])}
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
          <Typography color="text.secondary">
            {t("datasets:label.datasetLoading")}
          </Typography>
        </Box>
      )}
      {state === "loaded" && (
        <Box
          sx={{
            borderRadius: `${theme.layout.radius.sheet - 2}px`,
            border: `1px solid ${theme.palette.ui.borderMed}`,
            bgcolor: "background.paper",
            overflow: "hidden",
          }}
        >
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 3,
              flexWrap: "wrap",
              px: 4,
              py: 3,
              borderBottom: `1px solid ${theme.palette.divider}`,
            }}
          >
            <Typography
              component="h2"
              sx={{ fontSize: 15, fontWeight: 700, flex: 1 }}
            >
              {t("datasets:label.datasetPreview")}
            </Typography>
            {file && (
              <Box
                sx={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 1,
                  height: 26,
                  px: 2.5,
                  borderRadius: 999,
                  bgcolor: "background.box",
                  border: `1px solid ${theme.palette.ui.borderMed}`,
                  fontSize: 12.5,
                  maxWidth: "100%",
                }}
              >
                <InsertDriveFileOutlinedIcon
                  sx={{ fontSize: 15, color: "text.secondary" }}
                />
                <Box
                  component="span"
                  sx={{
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                  }}
                >
                  {file.name}
                </Box>
              </Box>
            )}
          </Box>
          <PreviewDataset
            datasetData={datasetData}
            onChangeDataset={(event) => {
              event.stopPropagation();
              inputRef.current?.click();
            }}
            onPreviewError={onPreviewError}
            onTypesChanged={onTypesChanged}
            onColumnRename={onColumnRename}
            onPreviewLoaded={onPreviewLoaded}
            onPreviewMetrics={onPreviewMetrics}
          />
        </Box>
      )}
    </Box>
  );
}
