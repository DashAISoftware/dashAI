import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import { getDocumentSourceViewAbsoluteUrl } from "../../../api/documents";
import FilePreviewDialog from "../../documents/FilePreviewDialog";

/**
 * Shows the original uploaded file (the PDF source) of a Data document.
 *
 * The parsed document has its own reader; this dialog is for the file the user
 * actually uploaded, so the upload progress list can open the PDF it just sent.
 *
 * @param {object}   props
 * @param {boolean}  props.open - Whether the dialog is open.
 * @param {Function} props.onClose - Called when the dialog asks to close.
 * @param {object}   props.document - The Data document whose source is shown.
 * @returns {JSX.Element}
 */
export default function DocumentSourcePreviewDialog({
  open,
  onClose,
  document,
}) {
  const { t } = useTranslation(["generative"]);

  return (
    <FilePreviewDialog
      open={open}
      onClose={onClose}
      title={document?.name ?? t("generative:documentsBar.preview")}
      src={document ? getDocumentSourceViewAbsoluteUrl(document.id) : null}
    />
  );
}

DocumentSourcePreviewDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  document: PropTypes.object,
};
