import { useMemo, useState } from "react";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import { Box, Typography } from "@mui/material";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";
import { DOCUMENT_STATUS } from "../../../hooks/datasets/useDocuments";
import { formatDate } from "../../../pages/results/constants/formatDate";
import useComponentDisplayName from "../../../hooks/useComponentDisplayName";
import useDocumentFolderSelection from "./useDocumentFolderSelection";
import DocumentFolderPicker from "./DocumentFolderPicker";
import DocumentPickerDialog from "./DocumentPickerDialog";
import { documentStatusChip } from "./documentStatusChip";
import DocumentStatusTag from "./DocumentStatusTag";
import RightBarHeader from "../../threeSectionLayout/panelContainers/RightBarHeader";
import { InfoGrid } from "../../models/session/InfoSheet";

function DocumentDetails({ doc, attached }) {
  const { t } = useTranslation(["generative", "datasets", "common"]);
  const loaderName = useComponentDisplayName(doc?.dataloader);

  if (!doc) {
    return (
      <Box
        sx={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          p: 6,
        }}
      >
        <Typography
          sx={{ fontSize: 13, color: "text.secondary", textAlign: "center" }}
        >
          {t("generative:documentsBar.selectToSeeDetails")}
        </Typography>
      </Box>
    );
  }

  const counts = doc.content_counts || {};
  const finished = doc.status === DOCUMENT_STATUS.FINISHED;
  const chip = documentStatusChip(doc, attached, t);
  const cells = [
    {
      key: "fileName",
      label: t("datasets:document.fileName"),
      value: doc.file_name,
      mono: true,
      wide: true,
      truncate: true,
    },
    {
      key: "loader",
      label: t("datasets:document.loader"),
      value: loaderName,
      wide: true,
      truncate: true,
    },
    {
      key: "pages",
      label: t("datasets:document.pages"),
      value: finished ? doc.total_pages : null,
    },
    {
      key: "text",
      label: t("datasets:document.textCount"),
      value: finished ? (counts.Text ?? 0) : null,
    },
    {
      key: "images",
      label: t("datasets:document.imageCount"),
      value: finished ? (counts.Image ?? 0) : null,
    },
    {
      key: "created",
      label: t("common:created"),
      value: doc.created ? formatDate(doc.created) : null,
      wide: true,
    },
  ];

  return (
    <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: 3, py: 4 }}>
      <Box sx={{ display: "flex", flexDirection: "column", gap: 4 }}>
        <Box sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          <Typography
            component="h3"
            sx={{
              fontSize: 16,
              fontWeight: 700,
              lineHeight: 1.35,
              overflowWrap: "anywhere",
            }}
          >
            {doc.name}
          </Typography>
          <Box>
            <DocumentStatusTag status={chip} />
          </Box>
        </Box>
        <InfoGrid cells={cells} minCellWidth={120} />
      </Box>
    </Box>
  );
}

export default function AddFromDataDialog({
  open,
  onClose,
  attachedIds,
  onConfirm,
}) {
  const { t } = useTranslation(["generative", "datasets", "common"]);
  const context = useDatasetsAndNotebooks();
  if (!context) {
    throw new Error(
      "AddFromDataDialog must be used within DatasetsAndNotebooksProvider",
    );
  }
  const { documents = [], folders = [] } = context;
  const [submitting, setSubmitting] = useState(false);
  const selection = useDocumentFolderSelection({
    documents,
    folders,
    attachedIds,
  });

  const focusedDoc = useMemo(() => {
    const byId = new Map(documents.map((doc) => [doc.id, doc]));
    if (selection.focusedId != null) {
      const focused = byId.get(selection.focusedId);
      if (focused) return focused;
    }
    return byId.get(selection.selectedIdsArray[0]) ?? null;
  }, [documents, selection.focusedId, selection.selectedIdsArray]);

  /**
   * Closes the dialog without discarding the selection while an attach runs.
   */
  const handleClose = () => {
    if (submitting) return;
    selection.clear();
    onClose();
  };

  /**
   * Sends the selected ids and closes only when the attach succeeds.
   *
   * `onConfirm` returns false when the attach failed; the dialog then stays
   * open with the selection intact so the user can retry or adjust it.
   */
  const handleConfirm = async () => {
    if (submitting) return;
    const ids = [...selection.selectedIdsArray];
    setSubmitting(true);
    try {
      const accepted = await onConfirm(ids);
      if (accepted === false) return;
      selection.clear();
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <DocumentPickerDialog
      open={open}
      onClose={handleClose}
      title={t("generative:documentsBar.addFromDataTitle")}
      confirmLabel={
        selection.selectedCount === 0
          ? t("generative:documentPicker.selectDocuments")
          : t("generative:documentPicker.addSelected", {
              count: selection.selectedCount,
            })
      }
      confirmDisabled={selection.selectedCount === 0 || submitting}
      confirming={submitting}
      onConfirm={handleConfirm}
    >
      <Box
        sx={{
          flex: { xs: 1, md: 3 },
          minWidth: 0,
          minHeight: 0,
          display: "flex",
          flexDirection: "column",
          p: 4,
        }}
      >
        <DocumentFolderPicker
          selection={selection}
          onFocusDocument={(doc) => selection.setFocusedId(doc.id)}
        />
      </Box>
      <Box
        sx={(theme) => ({
          flex: { xs: "0 0 38%", md: 1 },
          minWidth: 0,
          minHeight: 0,
          borderTop: {
            xs: `1px solid ${theme.palette.divider}`,
            md: "none",
          },
          borderLeft: {
            xs: "none",
            md: `1px solid ${theme.palette.divider}`,
          },
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          overscrollBehavior: "contain",
        })}
      >
        <RightBarHeader
          title={t("datasets:document.details")}
          Icon={InfoOutlinedIcon}
        />
        <DocumentDetails
          doc={focusedDoc}
          attached={focusedDoc ? attachedIds.has(focusedDoc.id) : false}
        />
      </Box>
    </DocumentPickerDialog>
  );
}

DocumentDetails.propTypes = {
  doc: PropTypes.object,
  attached: PropTypes.bool.isRequired,
};

AddFromDataDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  attachedIds: PropTypes.instanceOf(Set).isRequired,
  onConfirm: PropTypes.func.isRequired,
};
