import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { Typography } from "@mui/material";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import RAGAdvancedDialog from "../../shared/RAGAdvancedDialog";
import DashButton from "../../shared/DashButton";
import { getDocumentTitle, resolveChunkLabel } from "../RAG/traceUtils";

const DOCUMENT_ROUTE_PREFIX = "/app/data/documents/";

/**
 * Shows the single chunk a citation points to, with its document and page.
 *
 * @param {object} props
 * @param {boolean} props.open - Whether the dialog is visible.
 * @param {Function} props.onClose - Closes the dialog.
 * @param {object|null} props.chunk - The cited chunk, or null when closed.
 * @returns {JSX.Element|null} The dialog, or nothing without a chunk.
 */
export function CitedChunkDialog({ open, onClose, chunk }) {
  const { t } = useTranslation(["generative", "common"]);
  const navigate = useNavigate();
  if (!chunk) return null;

  const hasDocument = chunk.document_id != null;
  const openDocument = () => {
    onClose();
    navigate(`${DOCUMENT_ROUTE_PREFIX}${chunk.document_id}`);
  };

  return (
    <RAGAdvancedDialog
      open={open}
      onClose={onClose}
      title={getDocumentTitle(chunk, chunk.document_id, t)}
      subtitle={resolveChunkLabel(chunk, t)}
      minHeight={0}
      actions={
        <>
          {hasDocument && (
            <DashButton
              tone="text"
              startIcon={<OpenInNewIcon />}
              onClick={openDocument}
            >
              {t("generative:traceChunks.openDocument")}
            </DashButton>
          )}
          <DashButton tone="primary" onClick={onClose}>
            {t("common:close")}
          </DashButton>
        </>
      }
    >
      <Typography
        variant="subtitle1"
        sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
      >
        {chunk.text.replace(/\\n/g, "\n")}
      </Typography>
    </RAGAdvancedDialog>
  );
}

CitedChunkDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  chunk: PropTypes.shape({
    document_id: PropTypes.number,
    text: PropTypes.string.isRequired,
  }),
};
