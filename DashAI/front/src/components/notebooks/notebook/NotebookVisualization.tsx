import { useEffect, useState, type ComponentType } from "react";
import { Alert, Box, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import BackCrumb from "../../shared/BackCrumb";
import LoadingText from "../../shared/LoadingText";
import DatasetNotebook from "./DatasetNotebook";
import DocumentNotebookViewJs from "../documentNotebook/DocumentNotebookView";
import { getNotebook } from "../../../api/notebook";
import type { NotebookRecord } from "./notebookTypes";

const DocumentNotebookView =
  DocumentNotebookViewJs as unknown as ComponentType<{
    notebook: NotebookRecord;
  }>;

interface NotebookVisualizationProps {
  notebook?: NotebookRecord | null;
  notebookId?: number | null;
  existingDatasets?: { id: number; name: string }[];
}

export default function NotebookVisualization({
  notebook,
  notebookId,
  existingDatasets = [],
}: NotebookVisualizationProps) {
  const theme = useTheme();
  const navigate = useNavigate();
  const { t } = useTranslation(["datasets", "common"]);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    if (notebook || notebookId == null) return undefined;
    let cancelled = false;
    getNotebook(String(notebookId)).catch(
      (error: { response?: { status?: number } }) => {
        if (!cancelled && error.response?.status === 404) setMissing(true);
      },
    );
    return () => {
      cancelled = true;
    };
  }, [notebook, notebookId]);

  if (!notebook) {
    if (missing) {
      return (
        <Box sx={{ px: 5, pt: 3 }}>
          <BackCrumb
            onBack={() => navigate("/app/data")}
            items={[
              { label: t("common:data"), onClick: () => navigate("/app/data") },
            ]}
          />
          <Alert
            severity="warning"
            sx={{ borderRadius: `${theme.layout.radius.surface}px` }}
          >
            {t("datasets:notebook.notFound")}
          </Alert>
        </Box>
      );
    }
    return (
      <Box
        role="status"
        sx={{
          height: "100%",
          minHeight: 240,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 3,
        }}
      >
        <CircularProgress size={24} />
        <Typography color="text.secondary">
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      </Box>
    );
  }
  if (notebook.data_kind === "document") {
    return <DocumentNotebookView notebook={notebook} />;
  }
  return (
    <DatasetNotebook notebook={notebook} existingDatasets={existingDatasets} />
  );
}
