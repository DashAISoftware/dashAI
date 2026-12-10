import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
  type MutableRefObject,
} from "react";
import { Box, TextField } from "@mui/material";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import Upload from "./Upload";
import { enqueueDatasetJob } from "../../../api/job";
import { createDataset, updateDataset } from "../../../api/datasets";
import { forceRefreshNow } from "../../../utils/jobPoller";
import { useTourContext } from "../../tour/TourProvider";
import {
  generateSequentialName,
  getNextAvailableName,
} from "../../../utils/naming";
import StepperNavigationFooter from "../../shared/StepperNavigationFooter";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import FolderSelect from "../../shared/FolderSelect";
import ComputeMetadataConfirmDialogView from "../../datasets/ComputeMetadataConfirmDialog";
import { shouldRecommendDisableMetadata } from "../../../utils/metadataRecommendation";
import type { PickableComponent } from "../../custom/componentTypes";

interface FormikLike {
  values?: Record<string, unknown>;
  errors?: Record<string, unknown>;
}

interface PreviewMetrics {
  colCount: number;
  estRows: number;
}

interface CreatedDataset {
  id: number;
  name: string;
}

interface ConfigureAndUploadDatasetStepProps {
  selectedDataloader: PickableComponent | string;
  goToPrevStep: () => void;
  backHome: () => void;
  handleDatasetCreated: (dataset: CreatedDataset, job: object) => void;
  formSubmitRef: MutableRefObject<FormikLike | null>;
  formValues?: Record<string, unknown>;
  onPreviewError?: (error: boolean) => void;
  formHasErrors?: boolean;
  existingDatasets?: { name: string }[];
  computeMetadata?: boolean;
  onPreviewMetrics?: (metrics: PreviewMetrics) => void;
  folders?: { id: number; name: string }[];
}

const ComputeMetadataConfirmDialog =
  ComputeMetadataConfirmDialogView as unknown as ComponentType<{
    open: boolean;
    colCount: number;
    estRows: number;
    onConfirm: () => void;
    onCancel: () => void;
  }>;

export default function ConfigureAndUploadDatasetStep({
  selectedDataloader,
  goToPrevStep,
  backHome,
  handleDatasetCreated,
  formSubmitRef,
  formValues,
  onPreviewError,
  formHasErrors = false,
  existingDatasets = [],
  computeMetadata = true,
  onPreviewMetrics,
  folders = [],
}: ConfigureAndUploadDatasetStepProps) {
  const { t } = useTranslation(["common", "datasets"]);
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext() as unknown as {
    run?: boolean;
    nextStep?: () => void;
  } | null;
  const { defaultName } = useMemo(
    () =>
      generateSequentialName({
        base: t("common:defaultName.dataset"),
        items: existingDatasets,
        spaced: true,
      }),
    [existingDatasets, t],
  );
  const [datasetName, setDatasetName] = useState("");
  const [folderId, setFolderId] = useState<number | null>(null);
  const lastAutoFilledRef = useRef<string | null>(null);
  const [uploadEnabled, setUploadEnabled] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [previewError, setPreviewError] = useState(false);
  const [previewLoaded, setPreviewLoaded] = useState(false);
  const [fileToUpload, setFileToUpload] = useState<{
    file: File | null;
    url: string;
  } | null>(null);
  const [columnTypes, setColumnTypes] = useState<unknown>(null);
  const [columnRenames, setColumnRenames] = useState<Record<string, string>>(
    {},
  );
  const [previewMetrics, setPreviewMetrics] = useState<PreviewMetrics>({
    colCount: 0,
    estRows: 0,
  });
  const [confirmOpen, setConfirmOpen] = useState(false);

  useEffect(() => {
    if (!defaultName) return;
    if (!datasetName || datasetName === lastAutoFilledRef.current) {
      setDatasetName(defaultName);
      lastAutoFilledRef.current = defaultName;
    }
  }, [defaultName]);

  useEffect(() => {
    onPreviewError?.(previewError);
  }, [previewError, onPreviewError]);

  useEffect(() => {
    if (previewError) {
      enqueueSnackbar(t("datasets:error.loadingDatasetPreview"), {
        variant: "error",
      });
    }
  }, [previewError, enqueueSnackbar]);

  const doSubmit = useCallback(
    async (effectiveComputeMetadata: boolean) => {
      if (!fileToUpload || !fileToUpload.file) {
        enqueueSnackbar(t("datasets:error.noDatasetFileAvailable"), {
          variant: "error",
        });
        return;
      }
      setUploading(true);
      try {
        const refValues = formSubmitRef?.current?.values || {};
        const params: Record<string, unknown> = {
          ...refValues,
          ...(formValues || {}),
        };
        const name = datasetName.trim() || fileToUpload.file.name;
        params.name = name;
        params.dataloader =
          typeof selectedDataloader === "object"
            ? selectedDataloader.name || selectedDataloader.display_name || null
            : selectedDataloader;
        if (columnTypes) params.inferred_types = columnTypes;
        if (Object.keys(columnRenames).length > 0)
          params.column_renames = columnRenames;
        params.compute_metadata = effectiveComputeMetadata;

        const { file, url } = fileToUpload;
        let effectiveName = name;
        let data: CreatedDataset;
        try {
          data = (await createDataset(
            effectiveName,
          )) as unknown as CreatedDataset;
        } catch (createError) {
          const status = (createError as { response?: { status?: number } })
            ?.response?.status;
          if (status !== 409) throw createError;
          effectiveName = getNextAvailableName(effectiveName, existingDatasets);
          setDatasetName(effectiveName);
          params.name = effectiveName;
          data = (await createDataset(
            effectiveName,
          )) as unknown as CreatedDataset;
        }
        if (folderId != null) {
          try {
            data = {
              ...data,
              ...((await updateDataset(data.id, {
                folder_id: folderId,
              })) as unknown as CreatedDataset),
            };
          } catch {
            enqueueSnackbar(t("datasets:upload.folderError"), {
              variant: "warning",
            });
          }
        }
        try {
          const job = await enqueueDatasetJob(data.id, file, url, params);
          forceRefreshNow();
          handleDatasetCreated(data, job);
          if (tourContext?.run) tourContext.nextStep?.();
        } catch (error) {
          console.error("Error enqueuing dataset job:", error);
          enqueueSnackbar(t("datasets:error.enqueueDatasetJob"), {
            variant: "error",
          });
          backHome();
        }
      } catch (error) {
        console.error("Error creating dataset:", error);
        enqueueSnackbar(t("datasets:error.createDatasetError"), {
          variant: "error",
        });
        backHome();
      } finally {
        setUploading(false);
      }
    },
    [
      selectedDataloader,
      fileToUpload,
      datasetName,
      folderId,
      columnTypes,
      columnRenames,
      formSubmitRef,
      formValues,
      handleDatasetCreated,
      backHome,
      enqueueSnackbar,
      tourContext,
      t,
      existingDatasets,
    ],
  );

  const submitNewDataset = useCallback(async () => {
    if (computeMetadata && shouldRecommendDisableMetadata(previewMetrics)) {
      setConfirmOpen(true);
      return;
    }
    await doSubmit(computeMetadata);
  }, [computeMetadata, previewMetrics, doSubmit]);

  const handlePreviewMetrics = useCallback(
    (metrics: PreviewMetrics) => {
      setPreviewMetrics(metrics);
      onPreviewMetrics?.(metrics);
    },
    [onPreviewMetrics],
  );

  const handleColumnRename = useCallback((oldName: string, newName: string) => {
    setColumnRenames((prev) => ({ ...prev, [oldName]: newName }));
  }, []);

  const isFormValid = () => {
    const formik = formSubmitRef.current;
    if (!formik) return false;
    const hasErrors = Boolean(
      formik.errors && Object.keys(formik.errors).length > 0,
    );
    return !hasErrors && !formHasErrors;
  };

  useEffect(() => {
    setUploadEnabled(
      Boolean(
        fileToUpload &&
        fileToUpload.file !== null &&
        !previewError &&
        previewLoaded &&
        isFormValid(),
      ),
    );
  }, [fileToUpload, previewError, previewLoaded, formHasErrors, formValues]);

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        flex: 1,
        minHeight: 0,
        gap: 4,
      }}
    >
      <Box
        sx={{
          display: "grid",
          gap: 3,
          gridTemplateColumns: {
            xs: "minmax(0, 1fr)",
            md: "minmax(0, 2fr) minmax(0, 1fr)",
          },
        }}
      >
        <FormSchemaFieldCard label={t("datasets:label.datasetName")}>
          <TextField
            value={datasetName}
            onChange={(event) => setDatasetName(event.target.value)}
            fullWidth
            size="small"
            slotProps={{
              htmlInput: { "aria-label": t("datasets:label.datasetName") },
            }}
          />
        </FormSchemaFieldCard>
        <FormSchemaFieldCard label={t("datasets:spec.folder")}>
          <FolderSelect
            value={folderId}
            onChange={setFolderId}
            folders={folders}
            label={t("datasets:spec.folder")}
            disabled={uploading}
          />
        </FormSchemaFieldCard>
      </Box>
      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
        <Upload
          onFileUpload={(file, url) => {
            setFileToUpload({ file, url });
            setPreviewLoaded(false);
          }}
          formSubmitRef={formSubmitRef}
          onColumnRename={handleColumnRename}
          formValues={formValues}
          selectedDataloader={selectedDataloader}
          onPreviewError={setPreviewError}
          onTypesChanged={setColumnTypes}
          onPreviewLoaded={() => setPreviewLoaded(true)}
          onPreviewMetrics={handlePreviewMetrics}
        />
      </Box>
      <StepperNavigationFooter
        bottomGap
        onBack={goToPrevStep}
        onNext={submitNewDataset}
        nextDisabled={!uploadEnabled}
        nextLabel={t("common:upload")}
        loading={uploading}
        nextDataTour={
          tourContext?.run ? "dataset-step-upload-button" : undefined
        }
      />
      <ComputeMetadataConfirmDialog
        open={confirmOpen}
        colCount={previewMetrics.colCount}
        estRows={previewMetrics.estRows}
        onConfirm={async () => {
          setConfirmOpen(false);
          await doSubmit(true);
        }}
        onCancel={() => setConfirmOpen(false)}
      />
    </Box>
  );
}
