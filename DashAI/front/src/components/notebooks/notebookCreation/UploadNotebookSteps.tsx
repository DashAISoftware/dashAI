import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
} from "react";
import { Box, ButtonBase, TextField, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import TableChartOutlinedIcon from "@mui/icons-material/TableChartOutlined";
import ArticleOutlinedIcon from "@mui/icons-material/ArticleOutlined";
import { useFormik } from "formik";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import DatasetAutocompleteView from "./DatasetAutocomplete";
import DocumentAutocompleteView from "./DocumentAutocomplete";
import NoteBox from "../NoteBox";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import StepperNavigationFooter from "../../shared/StepperNavigationFooter";
import { createNotebook } from "../../../api/notebook";
import { useTourContext } from "../../tour/TourProvider";
import { generateSequentialName as generateNameJs } from "../../../utils/nameGenerator";
import { safeSessionStorage } from "../../../utils/storage";

type SourceKind = "dataset" | "document";

interface SourceItem {
  id: number;
  name: string;
  [key: string]: unknown;
}

interface TourHandle {
  run?: boolean;
  completeTour?: () => void;
}

interface UploadNotebookStepsProps {
  backHome: () => void;
  datasets: SourceItem[];
  documents?: SourceItem[];
  handleNotebookCreated: (notebook: unknown) => void;
  existingNotebooks?: { name: string }[];
  preselectedDatasetId?: number | null;
  preselectedDocumentId?: number | null;
}

const DatasetAutocomplete =
  DatasetAutocompleteView as unknown as ComponentType<{
    datasets: SourceItem[];
    selectedDataset: SourceItem | null;
    setSelectedDataset: (dataset: SourceItem | null) => void;
    compact?: boolean;
  }>;

const DocumentAutocomplete =
  DocumentAutocompleteView as unknown as ComponentType<{
    documents: SourceItem[];
    selectedDocument: SourceItem | null;
    setSelectedDocument: (document: SourceItem | null) => void;
  }>;

const generateSequentialName = generateNameJs as unknown as (options: {
  base: string;
  items: { name: string }[];
  spaced?: boolean;
}) => { defaultName: string };

export default function UploadNotebookSteps({
  backHome,
  datasets,
  documents = [],
  handleNotebookCreated,
  existingNotebooks = [],
  preselectedDatasetId = null,
  preselectedDocumentId = null,
}: UploadNotebookStepsProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const tourContext = useTourContext() as unknown as TourHandle | null;
  const [sourceKind, setSourceKind] = useState<SourceKind>(
    preselectedDocumentId ? "document" : "dataset",
  );
  const [selectedDataset, setSelectedDataset] = useState<SourceItem | null>(
    preselectedDatasetId
      ? (datasets.find((dataset) => dataset.id === preselectedDatasetId) ??
          null)
      : null,
  );
  const [selectedDocument, setSelectedDocument] = useState<SourceItem | null>(
    preselectedDocumentId
      ? (documents.find((document) => document.id === preselectedDocumentId) ??
          null)
      : null,
  );
  const { defaultName } = useMemo(
    () =>
      generateSequentialName({
        base: t("common:defaultName.notebook"),
        items: existingNotebooks,
        spaced: true,
      }),
    [existingNotebooks, t],
  );
  const lastAutoFilledRef = useRef<string | null>(null);

  const formik = useFormik({
    initialValues: { name: "", description: "" },
    enableReinitialize: true,
    onSubmit: async (values) => {
      try {
        const name = values.name.trim();
        if (!name) return;
        const source =
          sourceKind === "document"
            ? { document_id: selectedDocument?.id }
            : { dataset_id: selectedDataset?.id };
        const created = await createNotebook({
          name,
          description: values.description,
          ...source,
        } as never);
        enqueueSnackbar(t("datasets:message.notebookCreated"), {
          variant: "success",
        });
        handleNotebookCreated(created);
        if (tourContext?.run) {
          tourContext.completeTour?.();
          safeSessionStorage.setItem("startNotebookTour", "true");
        }
      } catch (error) {
        console.error("Error creating notebook:", error);
        const response = (
          error as {
            response?: { status?: number; data?: { detail?: unknown } };
          }
        )?.response;
        const detail = response?.data?.detail;
        const message =
          response?.status === 422 && detail === "Dataset is not ready"
            ? t("datasets:error.datasetNotReadyForNotebook")
            : response?.status === 422 && detail === "Document is not ready"
              ? t("datasets:error.documentNotReadyForNotebook")
              : t("datasets:error.errorCreatingNotebook");
        enqueueSnackbar(message, { variant: "error" });
      }
    },
  });

  useEffect(() => {
    if (!defaultName) return;
    const current = formik.values.name.trim();
    if (!current || current === lastAutoFilledRef.current) {
      void formik.setFieldValue("name", defaultName);
      lastAutoFilledRef.current = defaultName;
    }
  }, [defaultName]);

  const nameError = formik.values.name.trim() ? null : t("common:nameRequired");
  const isDocument = sourceKind === "document";
  const selectedSource = isDocument ? selectedDocument : selectedDataset;
  const sourceStatus = selectedSource?.status;
  const sourceNotReady =
    Boolean(selectedSource) && sourceStatus != null && sourceStatus !== 3;
  const notReadyMessage = isDocument
    ? t("datasets:error.documentNotReadyForNotebook")
    : t("datasets:error.datasetNotReadyForNotebook");
  const isValid = Boolean(selectedSource) && !nameError && !sourceNotReady;

  const sourceOptions: {
    value: SourceKind;
    label: string;
    Icon: typeof TableChartOutlinedIcon;
  }[] = [
    {
      value: "dataset",
      label: t("datasets:documentNotebook.sourceDataset"),
      Icon: TableChartOutlinedIcon,
    },
    {
      value: "document",
      label: t("datasets:documentNotebook.sourceDocument"),
      Icon: ArticleOutlinedIcon,
    },
  ];

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
        minHeight: 0,
      }}
    >
      <Box sx={{ mb: 4 }}>
        <Typography
          component="h1"
          sx={{ fontSize: 20, fontWeight: 700, letterSpacing: "-0.01em" }}
        >
          {t("datasets:label.createNewNotebook")}
        </Typography>
        <Typography sx={{ fontSize: 13.5, color: "text.secondary", mt: 0.5 }}>
          {t("datasets:label.createNewNotebookDescription")}
        </Typography>
      </Box>

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: 3,
          pb: 2,
        }}
      >
        <NoteBox
          className="notebook-note-box"
          data-tour="notebook-note-box"
          message={
            isDocument
              ? t("datasets:documentNotebook.creationNote")
              : t("datasets:label.notebookCreationNote")
          }
        />
        <Box
          sx={{
            display: "grid",
            gap: 3,
            gridTemplateColumns: {
              xs: "minmax(0, 1fr)",
              md: "minmax(0, 1fr) minmax(0, 1fr)",
            },
          }}
        >
          <FormSchemaFieldCard label={t("datasets:label.notebookName")}>
            <TextField
              fullWidth
              size="small"
              name="name"
              value={formik.values.name}
              onChange={formik.handleChange}
              onBlur={formik.handleBlur}
              error={Boolean(formik.touched.name && nameError)}
              helperText={formik.touched.name ? nameError : ""}
              slotProps={{
                htmlInput: { "aria-label": t("datasets:label.notebookName") },
              }}
            />
          </FormSchemaFieldCard>
          <FormSchemaFieldCard
            label={t("datasets:documentNotebook.sourceKind")}
          >
            <Box
              role="radiogroup"
              aria-label={t("datasets:documentNotebook.sourceKind")}
              sx={{
                display: "grid",
                gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
                gap: 0.5,
                p: 0.5,
                borderRadius: `${theme.layout.radius.control}px`,
                bgcolor: "background.box",
                border: `1px solid ${theme.palette.ui.borderMed}`,
              }}
            >
              {sourceOptions.map(({ value, label, Icon }) => {
                const active = sourceKind === value;
                return (
                  <ButtonBase
                    key={value}
                    role="radio"
                    aria-checked={active}
                    onClick={() => setSourceKind(value)}
                    sx={{
                      height: 30,
                      gap: 1.25,
                      borderRadius: `${theme.layout.radius.control - 2}px`,
                      fontSize: 13,
                      fontWeight: 600,
                      color: active ? "primary.main" : "text.secondary",
                      bgcolor: active ? "background.paper" : "transparent",
                      boxShadow: active
                        ? `0 1px 2px ${alpha(theme.palette.common.black, 0.12)}`
                        : "none",
                      "&.Mui-focusVisible": {
                        outline: `2px solid ${theme.palette.primary.main}`,
                      },
                    }}
                  >
                    <Icon sx={{ fontSize: 17 }} />
                    {label}
                  </ButtonBase>
                );
              })}
            </Box>
          </FormSchemaFieldCard>
        </Box>
        <FormSchemaFieldCard
          label={
            isDocument
              ? t("datasets:documentNotebook.sourceDocument")
              : t("datasets:documentNotebook.sourceDataset")
          }
          errorMessage={sourceNotReady ? notReadyMessage : undefined}
        >
          {isDocument ? (
            <DocumentAutocomplete
              documents={documents}
              selectedDocument={selectedDocument}
              setSelectedDocument={setSelectedDocument}
            />
          ) : (
            <DatasetAutocomplete
              datasets={datasets}
              selectedDataset={selectedDataset}
              setSelectedDataset={setSelectedDataset}
              compact
            />
          )}
        </FormSchemaFieldCard>
        <FormSchemaFieldCard label={t("datasets:label.notebookDescription")}>
          <TextField
            fullWidth
            multiline
            minRows={3}
            size="small"
            name="description"
            placeholder={t("datasets:label.notebookDescriptionPlaceholder")}
            value={formik.values.description}
            onChange={formik.handleChange}
            onBlur={formik.handleBlur}
            slotProps={{
              htmlInput: {
                "aria-label": t("datasets:label.notebookDescription"),
              },
            }}
          />
        </FormSchemaFieldCard>
      </Box>

      <StepperNavigationFooter
        bottomGap
        onBack={backHome}
        onNext={() => formik.handleSubmit()}
        nextDisabled={!isValid}
        nextLabel={t("datasets:button.createNotebook")}
        nextDataTour={tourContext?.run ? "create-notebook-button" : undefined}
      />
    </Box>
  );
}
