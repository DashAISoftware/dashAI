import React, { useState } from "react";
import PropTypes from "prop-types";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";

/**
 * Asks before an action that changes someone's access. `onConfirm` may be
 * async; the dialog closes when it ends, whatever the result, since the
 * caller shows its own errors.
 */
export default function ConfirmDialog({
  open,
  title = "",
  message = "",
  confirmLabel = "Confirmar",
  color = "primary",
  onConfirm = () => {},
  onClose,
}) {
  const [running, setRunning] = useState(false);

  const handleConfirm = async () => {
    setRunning(true);
    try {
      await onConfirm();
    } finally {
      setRunning(false);
      onClose();
    }
  };

  return (
    <Dialog
      open={open}
      onClose={running ? undefined : onClose}
      fullWidth
      maxWidth="xs"
    >
      <DialogTitle>{title}</DialogTitle>
      <DialogContent>
        <DialogContentText>{message}</DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={running}>
          Cancelar
        </Button>
        <Button
          variant="contained"
          color={color}
          disableElevation
          onClick={handleConfirm}
          disabled={running}
        >
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

ConfirmDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  title: PropTypes.node,
  message: PropTypes.node,
  confirmLabel: PropTypes.node,
  color: PropTypes.oneOf(["primary", "success", "error"]),
  onConfirm: PropTypes.func,
  onClose: PropTypes.func.isRequired,
};
