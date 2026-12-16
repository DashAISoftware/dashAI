import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type MouseEvent,
} from "react";
import { Box, Button, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import UploadFileOutlinedIcon from "@mui/icons-material/UploadFileOutlined";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import { previewWithTypes } from "../../../api/datasets";
import PreviewDatasetTable, {
  type ColumnTypeInfo,
  type TypeChange,
} from "./PreviewDatasetTable";
import { estimateTotalRows } from "../../../utils/metadataRecommendation";
import { iconTileSx } from "../../../styles/surfaces";
import LoadingText from "../../shared/LoadingText";

type ColumnTypes = Record<string, ColumnTypeInfo>;

interface PreviewData {
  sample: Record<string, unknown>[];
  inferred_types: ColumnTypes;
  schema?: Record<string, unknown>;
  preview_row_count?: number;
  previewed_bytes?: number;
  types_inferred?: boolean;
}

interface PreviewMetrics {
  colCount: number;
  estRows: number;
}

interface PreviewDatasetProps {
  datasetData?: {
    file: File | null;
    params: Record<string, unknown>;
  } | null;
  onChangeDataset?: (event: MouseEvent<HTMLElement>) => void;
  onPreviewError?: (error: boolean) => void;
  onTypesChanged?: (types: ColumnTypes) => void;
  onColumnRename?: (oldName: string, newName: string) => void;
  onPreviewLoaded?: () => void;
  initialData?: PreviewData | null;
  onPreviewMetrics?: (metrics: PreviewMetrics) => void;
}

const estimateRows = estimateTotalRows as unknown as (input: {
  previewRowCount?: number;
  previewedBytes?: number;
  fileSize: number;
}) => number;

export default function PreviewDataset({
  datasetData,
  onChangeDataset,
  onPreviewError,
  onTypesChanged,
  onColumnRename,
  onPreviewLoaded,
  initialData = null,
  onPreviewMetrics,
}: PreviewDatasetProps) {
  const theme = useTheme();
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["common", "datasets"]);
  const [previewData, setPreviewData] = useState<PreviewData | null>(null);
  const [columnTypes, setColumnTypes] = useState<ColumnTypes>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const onTypesChangedRef = useRef(onTypesChanged);

  useEffect(() => {
    onTypesChangedRef.current = onTypesChanged;
  }, [onTypesChanged]);

  useEffect(() => {
    onPreviewError?.(Boolean(error));
  }, [error, onPreviewError]);

  useEffect(() => {
    if (onPreviewLoaded && !loading && !error) onPreviewLoaded();
  }, [loading, error, onPreviewLoaded]);

  const paramsKey = JSON.stringify(datasetData?.params || {});

  useEffect(() => {
    if (initialData) {
      setPreviewData(initialData);
      setColumnTypes(initialData.inferred_types);
      onTypesChangedRef.current?.(initialData.inferred_types);
      setError(null);
      setLoading(false);
      return;
    }
    if (!datasetData) {
      setError(t("datasets:error.noDatasetDataAvailable"));
      setLoading(false);
      return;
    }
    let cancelled = false;
    const loadPreview = async () => {
      try {
        setLoading(true);
        const formData = new FormData();
        if (datasetData.file) formData.append("file", datasetData.file);
        formData.append(
          "params",
          JSON.stringify({ inference_rows: 1000, ...datasetData.params }),
        );
        const result = (await previewWithTypes(
          formData,
        )) as unknown as PreviewData;
        if (cancelled) return;
        setPreviewData(result);
        setColumnTypes(result.inferred_types);
        onTypesChangedRef.current?.(result.inferred_types);
        setError(null);
      } catch (loadError) {
        if (cancelled) return;
        console.error("Error loading preview:", loadError);
        setError(t("datasets:error.loadingDatasetPreview"));
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void loadPreview();
    return () => {
      cancelled = true;
    };
  }, [initialData, datasetData?.file, paramsKey]);

  const handleTypeChange = useCallback(
    (typeChanges: Record<string, TypeChange>) => {
      setColumnTypes((previous) => {
        const updated = { ...previous };
        Object.entries(typeChanges).forEach(([column, change]) => {
          const next: ColumnTypeInfo = {
            ...(updated[column] || {}),
            type: change.new_type,
            dtype: change.new_dtype,
          };
          if (change.new_type === "Categorical" && !next.encoder) {
            next.encoder =
              change.new_dtype === "int64" || change.new_dtype === "float64"
                ? "label"
                : "one_hot";
          }
          if (change.new_type !== "Categorical") delete next.encoder;
          updated[column] = next;
        });
        onTypesChangedRef.current?.(updated);
        return updated;
      });
      enqueueSnackbar(t("datasets:message.columnTypesUpdated"), {
        variant: "success",
      });
    },
    [enqueueSnackbar, t],
  );

  const handleEncoderChange = useCallback((column: string, encoder: string) => {
    setColumnTypes((previous) => {
      const updated = {
        ...previous,
        [column]: { ...previous[column], encoder },
      };
      onTypesChangedRef.current?.(updated);
      return updated;
    });
  }, []);

  const colCount = previewData
    ? Object.keys(previewData.inferred_types || previewData.schema || {}).length
    : 0;
  const estRows = previewData
    ? estimateRows({
        previewRowCount: previewData.preview_row_count,
        previewedBytes: previewData.previewed_bytes,
        fileSize: datasetData?.file?.size ?? 0,
      })
    : 0;

  useEffect(() => {
    if (previewData && onPreviewMetrics)
      onPreviewMetrics({ colCount, estRows });
  }, [previewData, colCount, estRows, onPreviewMetrics]);

  const changeFileButton = onChangeDataset ? (
    <Button
      size="small"
      variant="outlined"
      startIcon={<UploadFileOutlinedIcon />}
      onClick={(event) => {
        event.stopPropagation();
        onChangeDataset(event);
      }}
      sx={{ flexShrink: 0, borderRadius: `${theme.layout.radius.control}px` }}
    >
      {t("datasets:button.reUploadDataset")}
    </Button>
  ) : null;

  if (loading) {
    return (
      <Box
        role="status"
        sx={{
          minHeight: 260,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 3,
        }}
      >
        <CircularProgress size={24} />
        <Typography variant="subtitle1" sx={{ color: "text.secondary" }}>
          <LoadingText>{t("datasets:label.previewLoading")}</LoadingText>
        </Typography>
      </Box>
    );
  }

  if (error || !previewData) {
    return (
      <Box sx={{ p: 4 }}>
        <Box
          role="alert"
          sx={{
            minHeight: 220,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 3,
            p: 6,
            textAlign: "center",
            border: `1px dashed ${theme.palette.error.main}`,
            borderRadius: `${theme.layout.radius.surface}px`,
          }}
        >
          <Box sx={iconTileSx(theme, theme.palette.error.main, 36)}>
            <ErrorOutlineIcon sx={{ fontSize: 20 }} />
          </Box>
          <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
            {error ?? t("datasets:error.loadingDatasetPreview")}
          </Typography>
          {changeFileButton}
        </Box>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 4 }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          gap: 3,
          mb: 3,
          flexWrap: "wrap",
        }}
      >
        <InfoOutlinedIcon
          sx={{ fontSize: 18, color: "text.secondary", mt: 0.25 }}
        />
        <Box sx={{ flex: 1, minWidth: 200 }}>
          <Typography variant="subtitle2" sx={{ fontWeight: 500 }}>
            {t(
              previewData.types_inferred === false
                ? "datasets:label.showingRowsPreview"
                : "datasets:label.showingRowsInference",
              {
                sampleLength: previewData.sample.length,
                previewRowCount: previewData.preview_row_count,
              },
            )}
          </Typography>
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {t("datasets:label.changeColumnTypesInfo")}
          </Typography>
        </Box>
        {changeFileButton}
      </Box>
      <PreviewDatasetTable
        rows={previewData.sample}
        columnTypes={columnTypes}
        file={datasetData?.file ?? null}
        params={datasetData?.params ?? {}}
        onTypeChange={handleTypeChange}
        onColumnRename={onColumnRename}
        onEncoderChange={handleEncoderChange}
      />
    </Box>
  );
}
