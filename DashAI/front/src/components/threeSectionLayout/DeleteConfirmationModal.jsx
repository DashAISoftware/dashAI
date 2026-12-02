import { useId } from "react";
import {
  Alert,
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  Typography,
} from "@mui/material";
import { DeleteOutline } from "@mui/icons-material";
import { useTranslation } from "react-i18next";
import DialogHeader from "../shared/DialogHeader";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";

/**
 * Confirmation dialog for a destructive action.
 *
 * The confirm button is never focused on open: a user who dismisses a stray
 * dialog with Enter/Space must not delete the item, so the safe action
 * (Cancel) takes the initial focus. Every action also carries a stable key, so
 * a re-render that reveals the secondary action cannot hand an already-focused
 * node a different meaning.
 *
 * @param {object}   props
 * @param {boolean}  props.open - Whether the dialog is visible.
 * @param {Function} props.onClose - Dismisses the dialog.
 * @param {Function} [props.onConfirm] - Runs the destructive action.
 * @param {string}   [props.content] - Body text for the dialog.
 * @param {string}   [props.warning] - Extra warning shown under the body.
 * @param {string}   [props.warningSeverity="error"] - Severity of the warning.
 * @param {Function} [props.onExited] - Called once the modal has closed.
 * @param {string}   [props.confirmLabel] - Label of the destructive action.
 * @param {Function} [props.onSecondary] - Runs an alternative action.
 * @param {string}   [props.secondaryLabel] - Label of the alternative action.
 * @param {string}   [props.confirmVariant="text"] - Emphasis of the confirm
 *   button; a caller with a riskier secondary action can demote it.
 * @param {string}   [props.secondaryVariant="outlined"] - Emphasis of the
 *   secondary button; the safer action can be promoted.
 * @param {boolean}  [props.deleting=false] - Disables every action while a
 *   request is in flight.
 * @returns {JSX.Element} The confirmation dialog.
 */
export default function DeleteConfirmationModal({
  open,
  onClose,
  onConfirm,
  content,
  warning,
  warningSeverity = "error",
  onExited,
  confirmLabel,
  onSecondary,
  secondaryLabel,
  confirmVariant = "text",
  secondaryVariant = "outlined",
  deleting = false,
}) {
  const { t } = useTranslation(["common"]);
  const titleId = useId();
  const actionSx = { flex: { xs: "1 1 100%", sm: "0 0 auto" } };

  return (
    <Dialog
      open={open}
      onClose={deleting ? undefined : onClose}
      onClick={(e) => e.stopPropagation()}
      maxWidth="xs"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{
        transition: { onExited },
        paper: { sx: dialogSurfaceSx },
        backdrop: {
          sx: (theme) => ({
            backgroundColor:
              theme.palette.mode === "dark"
                ? "rgba(10,10,9,0.62)"
                : "rgba(0,28,52,0.32)",
            backdropFilter: "blur(3px)",
          }),
        },
      }}
    >
      <DialogHeader
        id={titleId}
        title={t("common:confirmDeletion")}
        icon={
          <Box sx={(theme) => iconTileSx(theme, theme.palette.error.main, 36)}>
            <DeleteOutline sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
        closeDisabled={deleting}
      />
      <DialogContent
        sx={{ display: "flex", flexDirection: "column", gap: 3, px: 6, pb: 5 }}
      >
        <Typography
          variant="body1"
          sx={{ whiteSpace: "pre-line" }}
          color="text.secondary"
        >
          {content ||
            t(
              "common:confirmDeletionMessage",
              "Are you sure you want to delete this item? This action cannot be undone.",
            )}
        </Typography>
        {warning && <Alert severity={warningSeverity}>{warning}</Alert>}
      </DialogContent>
      <DialogActions
        sx={(theme) => ({
          flexWrap: "wrap",
          gap: 2,
          px: 6,
          py: 3.5,
          backgroundColor: theme.palette.background.box,
          borderTop: `1px solid ${theme.palette.ui.border}`,
          "& > :not(style) ~ :not(style)": { ml: 0 },
        })}
      >
        <Button
          key="cancel"
          onClick={onClose}
          disabled={deleting}
          autoFocus
          sx={[actionSx, { color: "text.secondary" }]}
        >
          {t("common:cancel")}
        </Button>
        {onSecondary && (
          <Button
            key="secondary"
            onClick={onSecondary}
            variant={secondaryVariant}
            disabled={deleting}
            sx={[
              actionSx,
              secondaryVariant === "contained"
                ? {}
                : { color: "text.secondary" },
            ]}
          >
            {secondaryLabel ?? t("common:cancel")}
          </Button>
        )}
        <Button
          key="confirm"
          onClick={onConfirm}
          color="error"
          variant={confirmVariant}
          disabled={deleting}
          sx={actionSx}
        >
          {confirmLabel ?? t("common:delete")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
