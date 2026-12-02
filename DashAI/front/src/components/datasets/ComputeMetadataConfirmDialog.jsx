import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
} from "@mui/material";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import DialogHeader from "../shared/DialogHeader";

function formatRows(n) {
  if (!n) return "?";
  if (n >= 1_000_000) return `~${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `~${Math.round(n / 1_000)}k`;
  return `${n}`;
}

export default function ComputeMetadataConfirmDialog({
  open,
  colCount,
  estRows,
  onConfirm,
  onCancel,
}) {
  const { t } = useTranslation(["datasets", "common"]);

  return (
    <Dialog open={open} onClose={onCancel}>
      <DialogHeader
        title={t("datasets:computeMetadata.confirmTitle")}
        onClose={onCancel}
      />
      <DialogContent>
        <DialogContentText>
          {t("datasets:computeMetadata.confirmBody", {
            colCount,
            estRows: formatRows(estRows),
          })}
        </DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel} color="inherit">
          {t("common:cancel")}
        </Button>
        <Button onClick={onConfirm} variant="contained">
          {t("common:upload")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

ComputeMetadataConfirmDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  colCount: PropTypes.number,
  estRows: PropTypes.number,
  onConfirm: PropTypes.func.isRequired,
  onCancel: PropTypes.func.isRequired,
};
