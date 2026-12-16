import type { ComponentType, ReactNode } from "react";
import { Box, Dialog, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import AutoStoriesOutlinedIcon from "@mui/icons-material/AutoStoriesOutlined";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "../../shared/DialogHeader";
import { InfoGrid, InfoHeading } from "../../models/session/InfoSheet";
import { dialogSurfaceSx, iconTileSx } from "../../../styles/surfaces";
import { formatDate as formatDateJs } from "../../../utils";
import type {
  DataDataset,
  DataDocument,
  DataNotebook,
} from "../dataTypes/dataModule";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;
const formatDate = formatDateJs as unknown as (value: unknown) => string;

interface InfoNotebookModalProps {
  notebookData: DataNotebook & { created?: string; last_modified?: string };
  datasets?: DataDataset[];
  documents?: DataDocument[];
  open: boolean;
  onClose: () => void;
}

export default function InfoNotebookModal({
  notebookData,
  datasets = [],
  documents = [],
  open,
  onClose,
}: InfoNotebookModalProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);

  if (!notebookData) return null;

  const isDocument = notebookData.data_kind === "document";
  const datasetName = () => {
    if (!notebookData.dataset_id || !datasets.length) {
      return t("common:unknown");
    }
    const dataset = datasets.find((d) => d.id === notebookData.dataset_id);
    return dataset ? dataset.name : t("common:datasetNotFound");
  };
  const documentName = () => {
    const source = documents.find(
      (item) => item.id === notebookData.document_id,
    );
    return source ? source.name : t("datasets:documentNotebook.noDocument");
  };
  const description = notebookData.description?.trim();

  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      slotProps={{ paper: { sx: [dialogSurfaceSx, { maxWidth: 520 }] } }}
    >
      <DialogHeader
        title={t("datasets:label.notebookInformation")}
        subtitle={notebookData.name}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.accent.brown, 32)}>
            <AutoStoriesOutlinedIcon sx={{ fontSize: 18 }} />
          </Box>
        }
        onClose={onClose}
      />
      <Box
        sx={{
          px: 6,
          pt: 2,
          pb: 6,
          overflowY: "auto",
          display: "flex",
          flexDirection: "column",
          gap: 5,
        }}
      >
        {description && (
          <Box>
            <InfoHeading>{t("common:description")}</InfoHeading>
            <Typography
              variant="subtitle2"
              sx={{
                lineHeight: 1.55,
                color: "text.secondary",
                whiteSpace: "pre-line",
                overflowWrap: "anywhere",
              }}
            >
              {description}
            </Typography>
          </Box>
        )}
        <Box>
          <InfoHeading>{t("common:metadata")}</InfoHeading>
          <InfoGrid
            minCellWidth={200}
            cells={[
              isDocument
                ? {
                    key: "source",
                    label: t("datasets:documentNotebook.associatedDocument"),
                    value: documentName(),
                    wide: true,
                  }
                : {
                    key: "source",
                    label: t("datasets:label.associatedDataset"),
                    value: datasetName(),
                    wide: true,
                  },
              {
                key: "created",
                label: t("common:created"),
                value: formatDate(notebookData.created),
                mono: true,
              },
              {
                key: "modified",
                label: t("common:lastModified"),
                value: formatDate(notebookData.last_modified),
                mono: true,
              },
            ]}
          />
        </Box>
      </Box>
    </Dialog>
  );
}
