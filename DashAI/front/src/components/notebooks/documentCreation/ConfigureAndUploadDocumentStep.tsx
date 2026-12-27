import { useMemo, useState, type MutableRefObject } from "react";
import { Box, TextField } from "@mui/material";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import Upload from "../../shared/Upload";
import StepperNavigationFooter from "../../shared/StepperNavigationFooter";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import FolderSelect from "../../shared/FolderSelect";
import { useModelDownloadGate } from "../../models/model/ComponentDownloadControl";
import {
  createDocument,
  deleteDocument,
  enqueueDocumentJob,
} from "../../../api/documents";
import { forceRefreshNow } from "../../../utils/jobPoller";
import {
  generateSequentialName,
  getNextAvailableName,
} from "../../../utils/naming";
import type { PickableComponent } from "../../custom/componentTypes";

interface CreatedDocument {
  id: number;
  name: string;
}

interface ConfigureAndUploadDocumentStepProps {
  selectedLoader: PickableComponent;
  goToPrevStep: () => void;
  backHome: () => void;
  formSubmitRef: MutableRefObject<{ values?: Record<string, unknown> } | null>;
  formHasErrors?: boolean;
  existingDocuments?: { name: string }[];
  onDocumentCreated: (document: CreatedDocument, job: { id: string }) => void;
  folders?: { id: number; name: string }[];
}

const useDownloadGate = useModelDownloadGate as unknown as (
  model: PickableComponent,
  name: string,
) => { modelNotDownloaded: boolean };

const hasSupportedExtension = (fileName: string, extensions: string[]) =>
  extensions.length === 0 ||
  extensions.some((extension) => fileName.toLowerCase().endsWith(extension));

const stripExtension = (fileName: string) => {
  const dot = fileName.lastIndexOf(".");
  return dot > 0 ? fileName.slice(0, dot) : fileName;
};

export default function ConfigureAndUploadDocumentStep({
  selectedLoader,
  goToPrevStep,
  backHome,
  formSubmitRef,
  formHasErrors = false,
  existingDocuments = [],
  onDocumentCreated,
  folders = [],
}: ConfigureAndUploadDocumentStepProps) {
  const { t } = useTranslation(["datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const { defaultName } = useMemo(
    () =>
      generateSequentialName({
        base: t("common:defaultName.document"),
        items: existingDocuments,
        spaced: true,
      }),
    [existingDocuments, t],
  );
  const [documentName, setDocumentName] = useState("");
  const [folderId, setFolderId] = useState<number | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const { modelNotDownloaded } = useDownloadGate(
    selectedLoader,
    selectedLoader.name,
  );
  const extensions = selectedLoader?.metadata?.supported_extensions || [];
  const effectiveName = documentName.trim() || defaultName;

  const handleFileUpload = (files: File[] | null) => {
    const selected = Array.isArray(files) ? (files[0] ?? null) : null;
    if (selected && !hasSupportedExtension(selected.name, extensions)) {
      enqueueSnackbar(
        t("datasets:document.unsupportedExtension", {
          extensions: extensions.join(", "),
        }),
        { variant: "error" },
      );
      setFile(null);
      return;
    }
    setFile(selected);
    if (selected && !documentName.trim())
      setDocumentName(stripExtension(selected.name));
  };

  const createWithFreeName = async (payload: {
    name: string;
    file_name: string;
    dataloader: string;
    dataloader_params: Record<string, unknown>;
    folder_id: number | null;
  }): Promise<CreatedDocument> => {
    try {
      return (await createDocument(
        payload as never,
      )) as unknown as CreatedDocument;
    } catch (error) {
      if (
        (error as { response?: { status?: number } }).response?.status !== 409
      )
        throw error;
      const nextName = getNextAvailableName(payload.name, existingDocuments);
      setDocumentName(nextName);
      return (await createDocument({
        ...payload,
        name: nextName,
      } as never)) as unknown as CreatedDocument;
    }
  };

  const handleSubmit = async () => {
    if (!file) return;
    setUploading(true);
    let created: CreatedDocument;
    try {
      created = await createWithFreeName({
        name: effectiveName,
        file_name: file.name,
        dataloader: selectedLoader.name,
        dataloader_params: formSubmitRef.current?.values || {},
        folder_id: folderId,
      });
    } catch (error) {
      const detail = (error as { response?: { data?: { detail?: unknown } } })
        .response?.data?.detail;
      enqueueSnackbar(
        typeof detail === "string"
          ? detail
          : t("datasets:document.createError"),
        {
          variant: "error",
        },
      );
      setUploading(false);
      return;
    }
    try {
      const job = await enqueueDocumentJob(created.id, created.name, file);
      forceRefreshNow();
      onDocumentCreated(created, job);
    } catch {
      await deleteDocument(created.id).catch(() => {});
      enqueueSnackbar(t("datasets:document.enqueueError"), {
        variant: "error",
      });
      backHome();
    } finally {
      setUploading(false);
    }
  };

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
        <FormSchemaFieldCard label={t("datasets:document.documentName")}>
          <TextField
            value={documentName}
            placeholder={defaultName}
            onChange={(event) => setDocumentName(event.target.value)}
            fullWidth
            size="small"
            slotProps={{
              htmlInput: { "aria-label": t("datasets:document.documentName") },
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
        <Upload onFileUpload={handleFileUpload} extensions={extensions} />
      </Box>
      <StepperNavigationFooter
        bottomGap
        onBack={goToPrevStep}
        onNext={handleSubmit}
        nextDisabled={!file || formHasErrors || uploading || modelNotDownloaded}
        nextLabel={t("common:upload")}
        loading={uploading}
      />
    </Box>
  );
}
