import PropTypes from "prop-types";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Typography,
} from "@mui/material";
import { useTranslation } from "react-i18next";

/**
 * The texts of a preset's info dialog, in reading order: the preset field that
 * holds each one and the translation key of its heading.
 */
const INFO_SECTIONS = [
  { field: "what_it_does", headingKey: "whatItDoes" },
  { field: "recommended_for", headingKey: "recommendedFor" },
];

/**
 * Small dialog that explains a preset: what it does and when to use it.
 *
 * A text the preset does not carry is reported with an error alert naming the
 * field, instead of being left out: a missing text is a malformed preset, and
 * hiding it would make the card look as if it had nothing to say.
 *
 * @param {object}   props
 * @param {boolean}  props.open - Whether the dialog is shown.
 * @param {Function} props.onClose - Called when the dialog is dismissed.
 * @param {object|null} props.preset - The preset being explained, with
 *   `display_name`, `what_it_does` and `recommended_for`.
 * @returns {JSX.Element} The dialog.
 */
export default function PresetInfoDialog({ open, onClose, preset }) {
  const { t } = useTranslation(["generative", "common"]);
  const titleId = "preset-info-dialog-title";

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="xs"
      fullWidth
      aria-labelledby={titleId}
    >
      <DialogTitle id={titleId}>{preset?.display_name}</DialogTitle>
      <DialogContent>
        <Stack spacing={2}>
          {INFO_SECTIONS.map(({ field, headingKey }) => {
            const text = preset?.[field];
            return (
              <Stack key={field} spacing={0.5}>
                <Typography variant="subtitle2">
                  {t(`generative:rag.config.presetInfo.${headingKey}`)}
                </Typography>
                {text ? (
                  <Typography variant="body2" color="text.secondary">
                    {text}
                  </Typography>
                ) : (
                  <Alert severity="error" sx={{ py: 0.5 }}>
                    {t("generative:rag.config.presetInfo.missing", { field })}
                  </Alert>
                )}
              </Stack>
            );
          })}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t("common:close")}</Button>
      </DialogActions>
    </Dialog>
  );
}

PresetInfoDialog.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  preset: PropTypes.shape({
    display_name: PropTypes.string,
    what_it_does: PropTypes.string,
    recommended_for: PropTypes.string,
  }),
};
