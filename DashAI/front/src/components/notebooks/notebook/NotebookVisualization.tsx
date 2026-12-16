import { useEffect, useState } from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import BackCrumb from "../../shared/BackCrumb";
import LoadingText from "../../shared/LoadingText";
import DataNotFoundState from "../../shared/DataNotFoundState";
import DatasetNotebook from "./DatasetNotebook";
import DocumentNotebook from "../documentNotebook/DocumentNotebook";
import { getNotebook } from "../../../api/notebook";
import type { NotebookRecord } from "./notebookTypes";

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
          <DataNotFoundState message={t("datasets:notebook.notFound")} />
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
        <Typography variant="body1" color="text.secondary">
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      </Box>
    );
  }
  if (notebook.data_kind === "document") {
    return <DocumentNotebook notebook={notebook} />;
  }
  return (
    <DatasetNotebook notebook={notebook} existingDatasets={existingDatasets} />
  );
}
