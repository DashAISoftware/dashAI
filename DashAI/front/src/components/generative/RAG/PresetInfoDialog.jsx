import PropTypes from "prop-types";
import { Box, Stack, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import { useTranslation } from "react-i18next";
import RAGAdvancedDialog from "../../shared/RAGAdvancedDialog";
import DashButton from "../../shared/DashButton";
import Callout from "../../shared/Callout";

const INFO_SECTIONS = [
  { field: "what_it_does", headingKey: "whatItDoes" },
  { field: "recommended_for", headingKey: "recommendedFor" },
];

/**
 * Small dialog that explains a preset: what it does and when to use it.
 *
 * A text the preset does not carry is reported with an error callout naming
 * the missing section, instead of being left out: a missing text is a
 * malformed preset, and hiding it would make the card look as if it had
 * nothing to say.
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
  const theme = useTheme();

  return (
    <RAGAdvancedDialog
      open={open}
      onClose={onClose}
      title={preset?.display_name ?? ""}
      maxWidth="xs"
      minHeight={0}
      actions={
        <DashButton tone="primary" onClick={onClose}>
          {t("common:close")}
        </DashButton>
      }
    >
      <Stack spacing={3}>
        {INFO_SECTIONS.map(({ field, headingKey }) => {
          const text = preset?.[field];
          const heading = t(`generative:rag.config.presetInfo.${headingKey}`);
          return (
            <Box key={field}>
              <Typography
                component="h3"
                variant="body1"
                sx={{ fontWeight: 600, mb: 1 }}
              >
                {heading}
              </Typography>
              {text ? (
                <Typography variant="body2" color="text.secondary">
                  {text}
                </Typography>
              ) : (
                <Callout
                  tone={theme.palette.error.main}
                  Icon={ErrorOutlineIcon}
                  title={t("generative:rag.config.presetInfo.missing", {
                    field: heading,
                  })}
                />
              )}
            </Box>
          );
        })}
      </Stack>
    </RAGAdvancedDialog>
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
