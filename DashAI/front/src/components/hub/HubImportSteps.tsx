import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentProps,
  type KeyboardEvent,
  type MutableRefObject,
} from "react";
import { Box, CircularProgress, TextField, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import InsertDriveFileOutlinedIcon from "@mui/icons-material/InsertDriveFileOutlined";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import { useSnackbar, type SnackbarKey } from "notistack";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { createDataset, updateDataset } from "../../api/datasets";
import {
  createDocument,
  deleteDocument,
  enqueueHubDocumentJob,
  type IDocumentCreateParams,
} from "../../api/documents";
import { forceRefreshNow } from "../../utils/jobPoller";
import { getApiDetail, getApiErrorMessage } from "../../utils/apiError";
import {
  importHubDataset,
  listDatafileFiles,
  previewHubDataset,
  type Datafile,
} from "../../api/hub";
import { useDatasetsAndNotebooks } from "../custom/contexts/DatasetsAndNotebooksContext";
import { getNextAvailableName } from "../../utils/nameGenerator";
import ComponentSelector from "../custom/ComponentSelector";
import type { PickableComponent } from "../custom/componentTypes";
import PreviewDataset from "../notebooks/datasetCreation/PreviewDataset";
import ComputeMetadataConfirmDialog from "../datasets/ComputeMetadataConfirmDialog";
import {
  estimateTotalRows,
  shouldRecommendDisableMetadata,
} from "../../utils/metadataRecommendation";
import { loadsDataKind } from "../../utils/dataKinds";
import { useTourContext } from "../tour/TourProvider";
import { isTourAtTarget, useTourStageSync } from "../tour/tourUtils";
import LoadingText from "../shared/LoadingText";
import ExpandableDetail from "../shared/ExpandableDetail";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import FolderSelect from "../shared/FolderSelect";
import StepperNavigationFooter from "../shared/StepperNavigationFooter";
import OperationState from "../models/runResults/OperationState";
import type { FormikHandle } from "../notebooks/datasetCreation/formParts";
import HubCrumb from "./HubCrumb";
import { hubSourcePath } from "./hubUtils";

const TOUR_FILE = "Iris.csv";
const TOUR_DATALOADER = "CSVDataLoader";
const MONO = '"Geist Mono", monospace';
const fileBaseName = (file: string) => file.split(/[\\/]/).pop() ?? file;
const isTourFile = (file: string) => fileBaseName(file) === TOUR_FILE;

export const FILE_STEP = 0;
export const LOADER_STEP = 1;
export const CONFIGURE_STEP = 2;

type PreviewData = ComponentProps<typeof PreviewDataset>["initialData"];
type ColumnTypes = Record<string, unknown>;

interface CreatedItem {
  id: number;
  name: string;
}

interface TourHandle {
  run?: boolean;
  nextStep: () => void;
  markTourAsCompleted: () => void;
  stopTour: () => void;
}

interface ImportContext {
  datasets: { name: string }[];
  documents: { name: string }[];
  folders?: { id: number; name: string }[];
}

interface HubImportStepsProps {
  datafile: Datafile;
  sourceLabel: string;
  step: number;
  onStepChange: (step: number) => void;
  dataloaders: PickableComponent[];
  loadingDataloaders: boolean;
  dataloadersError: string | null;
  onRetryDataloaders: () => void;
  selectedLoader: PickableComponent | null;
  onSelectedLoaderChange: (loader: PickableComponent | null) => void;
  formValues: Record<string, unknown>;
  formSubmitRef: MutableRefObject<FormikHandle | null>;
  formHasErrors: boolean;
  onCancel: () => void;
  onImported: (
    dataset: CreatedItem,
    result: { job_id?: string },
    noticeKey?: SnackbarKey,
  ) => void;
  onDocumentImported: (
    document: CreatedItem,
    job: { id: string },
    noticeKey?: SnackbarKey,
  ) => void;
  computeMetadata: boolean;
}

function documentLoaderSupportsFile(
  loader: PickableComponent | null,
  file: string,
) {
  const extensions = loader?.metadata?.supported_extensions || [];
  if (extensions.length === 0) return true;
  const lower = file.toLowerCase();
  return extensions.some((extension) => lower.endsWith(extension));
}

function withoutComputeMetadata(values: Record<string, unknown>) {
  const rest = { ...values };
  delete rest.compute_metadata;
  return rest;
}

function FilePill({ file }: { file: string }) {
  const theme = useTheme();
  return (
    <Box
      title={file}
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
        fontFamily: MONO,
        maxWidth: "100%",
        minWidth: 0,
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
        {file}
      </Box>
    </Box>
  );
}

function FileRows({
  files,
  selected,
  onSelect,
  tourRunning,
}: {
  files: string[];
  selected: string | null;
  onSelect: (file: string) => void;
  tourRunning: boolean;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["hub"]);
  const rowsRef = useRef<Array<HTMLLIElement | null>>([]);

  const move = (index: number) => {
    const file = files[index];
    if (!file) return;
    rowsRef.current[index]?.focus();
    onSelect(file);
  };

  return (
    <Box
      component="ul"
      aria-label={t("hub:stepFileTitle")}
      sx={{
        listStyle: "none",
        m: 0,
        p: 0,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        bgcolor: "background.paper",
      }}
    >
      {files.map((file, index) => {
        const isSelected = selected === file;
        const base = fileBaseName(file);
        const folder = file
          .slice(0, file.length - base.length)
          .replace(/[\\/]$/, "");
        return (
          <Box
            key={file}
            component="li"
            ref={(node: HTMLLIElement | null) => {
              rowsRef.current[index] = node;
            }}
            role="button"
            tabIndex={0}
            aria-pressed={isSelected}
            data-tour={
              tourRunning && isTourFile(file) ? "hub-example-file" : undefined
            }
            onClick={() => onSelect(file)}
            onKeyDown={(event: KeyboardEvent<HTMLLIElement>) => {
              if (event.target !== event.currentTarget) return;
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                onSelect(file);
              } else if (event.key === "ArrowDown") {
                event.preventDefault();
                move(index + 1);
              } else if (event.key === "ArrowUp") {
                event.preventDefault();
                move(index - 1);
              }
            }}
            sx={{
              position: "relative",
              display: "flex",
              alignItems: "center",
              gap: 3,
              minHeight: 48,
              pl: 4,
              pr: 3,
              py: 1.5,
              cursor: "pointer",
              borderTop:
                index === 0 ? "none" : `1px solid ${theme.palette.divider}`,
              bgcolor: isSelected
                ? alpha(theme.palette.primary.main, 0.07)
                : "background.paper",
              boxShadow: isSelected
                ? `inset 3px 0 0 ${theme.palette.primary.main}`
                : "none",
              transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
              "&:hover": {
                bgcolor: isSelected
                  ? alpha(theme.palette.primary.main, 0.1)
                  : theme.palette.action.hover,
              },
              "&:focus-visible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: -2,
              },
            }}
          >
            <InsertDriveFileOutlinedIcon
              sx={{
                fontSize: 18,
                color: isSelected ? "primary.main" : "text.secondary",
              }}
            />
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography
                noWrap
                title={file}
                sx={{
                  fontSize: 13.5,
                  fontWeight: 600,
                  fontFamily: MONO,
                  color: isSelected ? "primary.main" : "text.primary",
                }}
              >
                {base}
              </Typography>
              {folder && (
                <Typography
                  noWrap
                  sx={{
                    fontSize: 12,
                    color: "text.secondary",
                    fontFamily: MONO,
                  }}
                >
                  {folder}
                </Typography>
              )}
            </Box>
            {isSelected && (
              <CheckCircleIcon sx={{ fontSize: 18, color: "primary.main" }} />
            )}
          </Box>
        );
      })}
    </Box>
  );
}

export default function HubImportSteps({
  datafile,
  sourceLabel,
  step,
  onStepChange,
  dataloaders,
  loadingDataloaders,
  dataloadersError,
  onRetryDataloaders,
  selectedLoader,
  onSelectedLoaderChange,
  formValues,
  formSubmitRef,
  formHasErrors,
  onCancel,
  onImported,
  onDocumentImported,
  computeMetadata,
}: HubImportStepsProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common", "datasets"]);
  const { enqueueSnackbar } = useSnackbar();
  const navigate = useNavigate();
  const { datasets, documents, folders } =
    useDatasetsAndNotebooks() as unknown as ImportContext;
  const tourContext = useTourContext() as unknown as TourHandle | null;
  useTourStageSync(tourContext, step);
  const isDocument = loadsDataKind(selectedLoader, "document");

  const [files, setFiles] = useState<string[]>([]);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const [name, setName] = useState(datafile.name || "");
  const [folderId, setFolderId] = useState<number | null>(null);
  const [previewData, setPreviewData] = useState<PreviewData>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewAttempt, setPreviewAttempt] = useState(0);
  const [columnTypes, setColumnTypes] = useState<ColumnTypes>({});
  const [columnRenames, setColumnRenames] = useState<Record<string, string>>(
    {},
  );
  const [importing, setImporting] = useState(false);
  const [confirmMetadataOpen, setConfirmMetadataOpen] = useState(false);

  const datafileId = datafile.id;
  const needFiles = step === FILE_STEP || selectedFile === null;

  useEffect(() => {
    if (!needFiles) return undefined;
    let active = true;
    setLoadingFiles(true);
    listDatafileFiles(datafileId)
      .then((list) => {
        if (!active) return;
        setFiles(list);
        if (list.length === 1) setSelectedFile(list[0]);
      })
      .catch(() => {
        if (active) setFiles([]);
      })
      .finally(() => {
        if (active) setLoadingFiles(false);
      });
    return () => {
      active = false;
    };
  }, [needFiles, datafileId]);

  const availableLoaders = useMemo(
    () =>
      dataloaders
        .filter(
          (component) =>
            loadsDataKind(component, "document") ||
            loadsDataKind(component, "dataset"),
        )
        .map((component) => ({
          ...component,
          category: component.metadata?.category,
        })),
    [dataloaders],
  );

  const documentExtensions =
    selectedLoader?.metadata?.supported_extensions || [];
  const selectedFileSupported =
    !isDocument ||
    !selectedFile ||
    documentLoaderSupportsFile(selectedLoader, selectedFile);

  const previewValues = JSON.stringify(
    withoutComputeMetadata(formValues || {}),
  );
  const loaderName = selectedLoader?.name ?? null;
  const sourceName = datafile.source_name;
  const datasetId = datafile.dataset_id;
  const previewing =
    step === CONFIGURE_STEP && !isDocument && loaderName !== null;

  useEffect(() => {
    if (!previewing || loaderName === null) return undefined;
    let active = true;
    setPreviewData(null);
    setPreviewLoading(true);
    setPreviewError(null);

    const params = JSON.parse(previewValues) as Record<string, unknown>;
    const rows = Number(params.inference_rows);
    const effectiveRows = Number.isFinite(rows)
      ? Math.min(Math.max(2, rows), 500)
      : 100;

    const timer = setTimeout(() => {
      previewHubDataset(
        sourceName,
        datasetId,
        effectiveRows,
        loaderName,
        params,
        datafileId,
        selectedFile ?? undefined,
      )
        .then((data) => {
          if (!active) return;
          setPreviewData(data as unknown as PreviewData);
          setColumnTypes((data.inferred_types || {}) as ColumnTypes);
        })
        .catch((err: unknown) => {
          if (active) setPreviewError(getApiDetail(err, "") as string);
        })
        .finally(() => {
          if (active) setPreviewLoading(false);
        });
    }, 350);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [
    previewing,
    sourceName,
    datasetId,
    datafileId,
    loaderName,
    selectedFile,
    previewValues,
    previewAttempt,
  ]);

  const handleColumnRename = useCallback((oldName: string, newName: string) => {
    setColumnRenames((prev) => ({ ...prev, [oldName]: newName }));
  }, []);

  const createDocumentWithFreeName = async (payload: IDocumentCreateParams) => {
    try {
      return await createDocument(payload);
    } catch (error) {
      const status = (error as { response?: { status?: number } })?.response
        ?.status;
      if (status !== 409) throw error;
      const nextName = getNextAvailableName(payload.name, documents);
      setName(nextName);
      return createDocument({ ...payload, name: nextName });
    }
  };

  const handleDocumentImport = async () => {
    if (!name.trim() || !selectedFile || !selectedLoader || formHasErrors)
      return;
    setImporting(true);
    try {
      const created = (await createDocumentWithFreeName({
        name: name.trim(),
        file_name: fileBaseName(selectedFile),
        dataloader: selectedLoader.name,
        dataloader_params: formSubmitRef?.current?.values || {},
        folder_id: folderId,
      })) as unknown as CreatedItem;
      let job: { id: string };
      try {
        job = await enqueueHubDocumentJob(
          created.id,
          created.name,
          datafile.id,
          selectedFile,
        );
      } catch (enqueueError) {
        await deleteDocument(created.id).catch(() => undefined);
        throw enqueueError;
      }
      forceRefreshNow();
      const noticeKey = enqueueSnackbar(t("hub:importSuccess"), {
        variant: "success",
      });
      onDocumentImported(created, job, noticeKey);
    } catch (error) {
      enqueueSnackbar(getApiDetail(error, t("hub:importError")) as string, {
        variant: "error",
      });
    } finally {
      setImporting(false);
    }
  };

  const previewMetrics = useMemo(() => {
    if (!previewData) return { colCount: 0, estRows: 0 };
    const colCount = Object.keys(
      previewData.inferred_types || previewData.schema || {},
    ).length;
    const previewedBytes = previewData.previewed_bytes ?? 0;
    const fileSize = files.length === 1 ? (datafile.size_bytes ?? 0) : 0;
    const estRows =
      previewedBytes && fileSize
        ? estimateTotalRows({
            previewRowCount: previewData.preview_row_count ?? 0,
            previewedBytes,
            fileSize,
          })
        : 0;
    return { colCount, estRows };
  }, [previewData, files.length, datafile.size_bytes]);

  const handleImport = async () => {
    if (isDocument) {
      await handleDocumentImport();
      return;
    }
    if (!name.trim() || !selectedLoader || formHasErrors) return;
    if (computeMetadata && shouldRecommendDisableMetadata(previewMetrics)) {
      setConfirmMetadataOpen(true);
      return;
    }
    await handleDatasetImport();
  };

  const handleDatasetImport = async () => {
    if (!name.trim() || !selectedLoader || formHasErrors) return;
    setImporting(true);
    try {
      let effectiveName = name.trim();
      let created: CreatedItem;
      try {
        created = (await createDataset(
          effectiveName,
        )) as unknown as CreatedItem;
      } catch (createError) {
        const status = (createError as { response?: { status?: number } })
          ?.response?.status;
        if (status !== 409) throw createError;
        effectiveName = getNextAvailableName(effectiveName, datasets);
        setName(effectiveName);
        created = (await createDataset(
          effectiveName,
        )) as unknown as CreatedItem;
      }
      let folderFailed = false;
      if (folderId != null) {
        try {
          created = {
            ...created,
            ...((await updateDataset(created.id, {
              folder_id: folderId,
            })) as unknown as CreatedItem),
          };
        } catch {
          folderFailed = true;
        }
      }

      const importParams: Record<string, unknown> = {
        dataloader: selectedLoader.name,
        dataloader_params: withoutComputeMetadata(formValues || {}),
        inferred_types: columnTypes,
        column_renames: columnRenames,
        compute_metadata: computeMetadata,
        datafile_id: datafile.id,
      };
      if (selectedFile) importParams.selected_file = selectedFile;
      const importResult = await importHubDataset(
        datafile.source_name,
        datafile.dataset_id,
        created.id,
        importParams,
      );
      const noticeKey = folderFailed
        ? undefined
        : enqueueSnackbar(t("hub:importSuccess"), { variant: "success" });
      if (folderFailed)
        enqueueSnackbar(t("hub:folderError"), { variant: "warning" });
      if (isTourAtTarget(tourContext, "hub-import-button")) {
        tourContext?.markTourAsCompleted();
        tourContext?.stopTour();
      }
      onImported(created, importResult, noticeKey);
    } catch (error) {
      enqueueSnackbar(
        getApiErrorMessage(error, t("hub:importError")) as string,
        { variant: "error" },
      );
    } finally {
      setImporting(false);
    }
  };

  const canProceed =
    step === FILE_STEP
      ? Boolean(selectedFile)
      : step === LOADER_STEP
        ? Boolean(selectedLoader?.name)
        : true;
  const canImport =
    Boolean(selectedLoader?.name) &&
    Boolean(name.trim()) &&
    !formHasErrors &&
    !importing &&
    (isDocument
      ? Boolean(selectedFile) && selectedFileSupported
      : !previewLoading && !previewError && Boolean(previewData));

  const crumbs = [
    {
      label: datafile.name,
      onClick: step > FILE_STEP ? () => onStepChange(FILE_STEP) : undefined,
    },
    ...(step >= LOADER_STEP
      ? [
          {
            label: t("hub:stepDataloaderTitle"),
            onClick:
              step > LOADER_STEP ? () => onStepChange(LOADER_STEP) : undefined,
          },
        ]
      : []),
    ...(step >= CONFIGURE_STEP && selectedLoader
      ? [{ label: selectedLoader.display_name || selectedLoader.name }]
      : []),
  ];

  const [title, subtitle] =
    step === FILE_STEP
      ? [t("hub:stepFileTitle"), t("hub:stepFileSubtitle")]
      : step === LOADER_STEP
        ? [t("hub:stepDataloaderTitle"), t("hub:stepDataloaderSubtitle")]
        : isDocument
          ? [t("hub:stepDocumentTitle"), t("hub:stepDocumentSubtitle")]
          : [t("hub:stepPreviewTitle"), t("hub:stepPreviewSubtitle")];

  const renderFileStep = () => {
    if (loadingFiles) {
      return (
        <OperationState kind="loading" minHeight={200} loadingMark>
          <LoadingText>{t("hub:loadingFiles")}</LoadingText>
        </OperationState>
      );
    }
    if (files.length === 0) {
      return (
        <OperationState kind="empty" minHeight={200} emptyMark>
          {t("hub:noFilesFound")}
        </OperationState>
      );
    }
    return (
      <FileRows
        files={files}
        selected={selectedFile}
        tourRunning={Boolean(tourContext?.run)}
        onSelect={(file) => {
          setSelectedFile(file);
          if (
            isTourFile(file) &&
            isTourAtTarget(tourContext, "hub-example-file")
          ) {
            tourContext?.nextStep();
          }
        }}
      />
    );
  };

  const renderLoaderStep = () => {
    if (loadingDataloaders) {
      return (
        <OperationState kind="loading" minHeight={200} loadingMark>
          <LoadingText>{t("hub:loadingLoaders")}</LoadingText>
        </OperationState>
      );
    }
    if (dataloadersError !== null) {
      return (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
          <OperationState
            kind="failed"
            minHeight={200}
            detail={dataloadersError || undefined}
          >
            {t("hub:loadersError")}
          </OperationState>
          <Box sx={{ display: "flex", justifyContent: "center" }}>
            <DashButton
              startIcon={<ReplayRoundedIcon />}
              onClick={onRetryDataloaders}
            >
              {t("hub:retry")}
            </DashButton>
          </Box>
        </Box>
      );
    }
    if (availableLoaders.length === 0) {
      return (
        <OperationState kind="empty" minHeight={200} emptyMark>
          {t("hub:noCompatibleDataloaders")}
        </OperationState>
      );
    }
    return (
      <ComponentSelector
        components={availableLoaders}
        categoryKey="category"
        selected={selectedLoader}
        onSelect={(item) => {
          onSelectedLoaderChange(item);
          if (
            item?.name === TOUR_DATALOADER &&
            isTourAtTarget(tourContext, "hub-example-dataloader-option")
          ) {
            tourContext?.nextStep();
          }
        }}
        tourDataFor={tourContext?.run ? "hub-example-dataloader-option" : null}
        tourDataMatchFn={(component) => component.name === TOUR_DATALOADER}
        searchPlaceholder={t("datasets:searchDataloaders")}
      />
    );
  };

  const nameCard = (label: string, tour?: string) => (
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
      <FormSchemaFieldCard label={label}>
        <TextField
          value={name}
          onChange={(event) => setName(event.target.value)}
          fullWidth
          size="small"
          data-tour={tour}
          slotProps={{ htmlInput: { "aria-label": label } }}
        />
      </FormSchemaFieldCard>
      <FormSchemaFieldCard label={t("datasets:spec.folder")}>
        <FolderSelect
          value={folderId}
          onChange={setFolderId}
          folders={folders ?? []}
          label={t("datasets:spec.folder")}
          disabled={importing}
        />
      </FormSchemaFieldCard>
    </Box>
  );

  const previewCard = () => (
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
        {selectedFile && <FilePill file={selectedFile} />}
      </Box>
      {previewLoading ? (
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
          <CircularProgress size={22} />
          <Typography color="text.secondary">
            <LoadingText>{t("datasets:label.datasetLoading")}</LoadingText>
          </Typography>
        </Box>
      ) : previewError !== null ? (
        <Box sx={{ p: 4 }}>
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineRoundedIcon}
            title={t("hub:previewError")}
            action={
              <DashButton
                startIcon={<ReplayRoundedIcon />}
                onClick={() => setPreviewAttempt((value) => value + 1)}
              >
                {t("hub:retry")}
              </DashButton>
            }
          >
            {previewError && (
              <Box sx={{ mt: 1 }}>
                <ExpandableDetail text={previewError} />
              </Box>
            )}
          </Callout>
        </Box>
      ) : previewData ? (
        <Box data-tour="hub-preview-table">
          <PreviewDataset
            initialData={previewData}
            onTypesChanged={(types) => setColumnTypes(types as ColumnTypes)}
            onColumnRename={handleColumnRename}
          />
        </Box>
      ) : null}
    </Box>
  );

  const renderConfigureStep = () => {
    if (isDocument) {
      return (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 4 }}>
          {nameCard(t("hub:documentName"))}
          {selectedFile ? (
            <FormSchemaFieldCard label={t("hub:selectedFile")}>
              <Box>
                <FilePill file={selectedFile} />
              </Box>
            </FormSchemaFieldCard>
          ) : (
            <Callout
              tone={theme.palette.warning.main}
              Icon={WarningAmberRoundedIcon}
              title={t("hub:stepFileSubtitle")}
            />
          )}
          {!selectedFileSupported && (
            <Callout
              tone={theme.palette.error.main}
              Icon={ErrorOutlineRoundedIcon}
              title={t("datasets:document.unsupportedExtension", {
                extensions: documentExtensions.join(", "),
              })}
            />
          )}
        </Box>
      );
    }
    return (
      <Box sx={{ display: "flex", flexDirection: "column", gap: 4 }}>
        {nameCard(t("hub:datasetName"), "hub-dataset-name")}
        {previewCard()}
      </Box>
    );
  };

  const onLastStep = step >= CONFIGURE_STEP;

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        minHeight: 0,
        px: 5,
        pt: 3,
      }}
    >
      <HubCrumb
        sourceName={datafile.source_name}
        sourceLabel={sourceLabel}
        items={crumbs}
        onBack={() => navigate(hubSourcePath(datafile.source_name))}
      />
      <Box sx={{ mb: 4 }}>
        <Typography
          component="h1"
          sx={{ fontSize: 20, fontWeight: 700, letterSpacing: "-0.01em" }}
        >
          {title}
        </Typography>
        <Typography sx={{ fontSize: 13.5, color: "text.secondary", mt: 0.5 }}>
          {subtitle}
        </Typography>
      </Box>

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          pb: 4,
        }}
      >
        {step === FILE_STEP && renderFileStep()}
        {step === LOADER_STEP && renderLoaderStep()}
        {onLastStep && renderConfigureStep()}
      </Box>

      <StepperNavigationFooter
        bottomGap
        onBack={step === FILE_STEP ? onCancel : () => onStepChange(step - 1)}
        backLabel={step === FILE_STEP ? t("common:cancel") : undefined}
        onNext={onLastStep ? handleImport : () => onStepChange(step + 1)}
        nextDisabled={onLastStep ? !canImport : !canProceed}
        nextLabel={
          onLastStep
            ? isDocument
              ? t("hub:importDocument")
              : t("hub:importDataset")
            : undefined
        }
        loading={importing}
        leftContent={
          importing ? (
            <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
              <LoadingText live>{t("hub:importing")}</LoadingText>
            </Typography>
          ) : null
        }
        nextDataTour={
          onLastStep ? "hub-import-button" : "hub-import-next-button"
        }
      />
      <ComputeMetadataConfirmDialog
        open={confirmMetadataOpen}
        colCount={previewMetrics.colCount}
        estRows={previewMetrics.estRows}
        confirmLabel={t("hub:importDataset")}
        onConfirm={async () => {
          setConfirmMetadataOpen(false);
          await handleDatasetImport();
        }}
        onCancel={() => setConfirmMetadataOpen(false)}
      />
    </Box>
  );
}
