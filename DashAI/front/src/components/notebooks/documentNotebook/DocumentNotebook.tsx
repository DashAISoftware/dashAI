import { useEffect, useMemo, useState, type ComponentType } from "react";
import { Box, Link, Tooltip, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import AddIcon from "@mui/icons-material/Add";
import AutoStoriesOutlinedIcon from "@mui/icons-material/AutoStoriesOutlined";
import HistoryIcon from "@mui/icons-material/History";
import { useNavigate } from "react-router-dom";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import BackCrumb from "../../shared/BackCrumb";
import SpecSheet from "../../shared/SpecSheet";
import NotebookSteps from "../notebook/NotebookSteps";
import DocumentItemsPanel, { type ItemSelection } from "./DocumentItemsPanel";
import SaveDocumentModal from "./SaveDocumentModal";
import { NotebookHistoryModal as NotebookHistoryModalView } from "../notebook/NotebookHistoryModal";
import { createDocumentFromNotebook } from "../../../api/documents";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import { dashButtonSx } from "../../../styles/dashButton";
import {
  isActiveStatus,
  useStepsContext,
  type NotebookRecord,
  type NotebookStep,
} from "../notebook/notebookTypes";

const NotebookHistoryModal =
  NotebookHistoryModalView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    notebook: NotebookRecord;
    converters: NotebookStep[];
    documentMode?: boolean;
  }>;

interface TypeInfo {
  count?: number;
  kinds?: Record<string, number>;
}

interface DocumentRef {
  id: number;
  name: string;
}

export default function DocumentNotebook({
  notebook,
}: {
  notebook: NotebookRecord;
}) {
  const theme = useTheme();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation(["datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const { documents, fetchDocuments } =
    useDatasetsAndNotebooks() as unknown as {
      documents: DocumentRef[];
      fetchDocuments: () => Promise<unknown>;
    };
  const { setItemSelection } = useExplorersAndConverters() as unknown as {
    setItemSelection: (selection: ItemSelection | null) => void;
  };
  const { explorersAndConverters, columnTypes } = useStepsContext();
  const [saveOpen, setSaveOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const numbers = new Intl.NumberFormat(i18n.language);

  const converters = useMemo(
    () => explorersAndConverters.filter((item) => item.type === "converter"),
    [explorersAndConverters],
  );
  const applied = useMemo(
    () => converters.filter((item) => item.status === 3),
    [converters],
  );
  const explorations = explorersAndConverters.filter(
    (item) => item.type === "explorer",
  ).length;
  const running = converters.some((item) => isActiveStatus(item.status));

  const documentColumns = useMemo(
    () =>
      Object.fromEntries(
        Object.entries((columnTypes ?? {}) as Record<string, TypeInfo>).filter(
          ([, info]) => info?.kinds,
        ),
      ) as Record<string, TypeInfo>,
    [columnTypes],
  );
  const totalItems = Object.values(documentColumns).reduce(
    (sum, info) => sum + (info.count || 0),
    0,
  );
  const textItems = documentColumns.Text?.count;
  const imageItems = documentColumns.Image?.count;
  const source = documents.find(
    (document) => document.id === notebook.document_id,
  );

  useEffect(() => () => setItemSelection(null), [setItemSelection]);

  const handleSave = async (name: string) => {
    setSaving(true);
    try {
      const created = await createDocumentFromNotebook(name, notebook.id);
      setSaveOpen(false);
      enqueueSnackbar(
        t("datasets:documentNotebook.saveDocumentSuccess", { name }),
        {
          variant: "success",
        },
      );
      await fetchDocuments();
      navigate(`/app/data/documents/${created.id}`);
    } catch (error) {
      console.error("Failed to save the notebook document:", error);
      const detail = (error as { response?: { data?: { detail?: unknown } } })
        .response?.data?.detail;
      enqueueSnackbar(
        typeof detail === "string"
          ? detail
          : t("datasets:documentNotebook.saveDocumentError"),
        { variant: "error" },
      );
    } finally {
      setSaving(false);
    }
  };

  const actions = (
    <>
      <Box
        component="button"
        type="button"
        onClick={() => setHistoryOpen(true)}
        sx={dashButtonSx(theme, "secondary")}
      >
        <HistoryIcon />
        {t("datasets:notebook.appliedSteps")}
      </Box>
      <Tooltip
        title={running ? t("datasets:documentNotebook.saveDocumentWait") : ""}
      >
        <span>
          <Box
            component="button"
            type="button"
            disabled={running || saving}
            onClick={() => setSaveOpen(true)}
            sx={dashButtonSx(theme, "primary")}
          >
            <AddIcon />
            {t("datasets:documentNotebook.saveAsNewDocument")}
          </Box>
        </span>
      </Tooltip>
    </>
  );

  const status = source ? (
    <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
      {t("datasets:notebook.fromDocument")}{" "}
      <Link
        component="button"
        type="button"
        underline="hover"
        onClick={() => navigate(`/app/data/documents/${source.id}`)}
        sx={{ fontSize: "subtitle2.fontSize", verticalAlign: "baseline" }}
      >
        {source.name}
      </Link>
    </Typography>
  ) : null;

  return (
    <Box
      data-notebook-container
      sx={{
        display: "flex",
        flexDirection: "column",
        gap: 3,
        px: 5,
        pt: 3,
        pb: 4,
        minHeight: 0,
      }}
    >
      <Box sx={{ flexShrink: 0 }}>
        <BackCrumb
          onBack={() => navigate("/app/data")}
          items={[
            { label: t("common:data"), onClick: () => navigate("/app/data") },
            { label: notebook.name },
          ]}
        />
        <SpecSheet
          title={notebook.name}
          Icon={AutoStoriesOutlinedIcon}
          iconColor={theme.palette.accent.brown}
          status={status}
          actions={actions}
          minCellWidth={140}
          cells={[
            {
              key: "items",
              label: t("datasets:documentNotebook.items"),
              value: numbers.format(totalItems),
              mono: true,
            },
            {
              key: "text",
              label: t("datasets:document.textCount"),
              value: textItems != null ? numbers.format(textItems) : null,
              mono: true,
            },
            {
              key: "images",
              label: t("datasets:document.imageCount"),
              value: imageItems != null ? numbers.format(imageItems) : null,
              mono: true,
            },
            {
              key: "explorations",
              label: t("datasets:notebook.explorations"),
              value: numbers.format(explorations),
              mono: true,
            },
            {
              key: "transformations",
              label: t("datasets:notebook.appliedTransformations"),
              value: numbers.format(applied.length),
              mono: true,
            },
          ]}
        />
      </Box>
      <DocumentItemsPanel
        notebookId={Number(notebook.id)}
        columnTypes={documentColumns}
        version={documentColumns}
        onFilterChange={setItemSelection}
        applying={running}
      />
      <NotebookSteps notebook={notebook} />
      <SaveDocumentModal
        open={saveOpen}
        onClose={() => setSaveOpen(false)}
        onSave={(name) => void handleSave(name)}
        appliedConverters={applied as never}
        existingDocuments={documents}
        saving={saving}
      />
      <NotebookHistoryModal
        open={historyOpen}
        onClose={() => setHistoryOpen(false)}
        notebook={notebook}
        converters={applied}
        documentMode
      />
    </Box>
  );
}
