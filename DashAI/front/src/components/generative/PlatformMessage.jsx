import PropTypes from "prop-types";
import { Box, CircularProgress, Paper } from "@mui/material";
import { alpha } from "@mui/material/styles";

/**
 * Left offset that lines a platform message up with the model's bubbles: the
 * width of the chat avatar (32px) plus its right margin (8px).
 */
const AVATAR_OFFSET_PX = 40;

/** Opacity of the main color used as the message background. */
const BACKGROUND_TINT = 0.08;

/** Diameter of the spinner, in px. */
const SPINNER_SIZE_PX = 16;

/**
 * A transient message from the platform itself, as opposed to the LLM.
 *
 * It wears the main color (border, text and a light tint) so it cannot be taken
 * for a model answer, and it has no avatar or sender label. It is meant to be
 * mounted only while its condition holds (indexing, retrieving sources...) and
 * to disappear as soon as that condition ends, so it carries no dismiss logic.
 *
 * @param {object}  props
 * @param {React.ReactNode} props.children - The message content.
 * @param {boolean} [props.showSpinner] - Shows a spinner before the content,
 *   for work that is still in progress.
 * @returns {JSX.Element} The message row.
 */
export default function PlatformMessage({ children, showSpinner = false }) {
  return (
    <Box
      sx={{
        display: "flex",
        justifyContent: "flex-start",
        mb: 4,
        pl: `${AVATAR_OFFSET_PX}px`,
        width: "100%",
      }}
    >
      {/* role="status" + aria-live: the message appears and changes without
          the user acting, so assistive tech should announce it. */}
      <Paper
        role="status"
        aria-live="polite"
        aria-atomic="true"
        elevation={0}
        sx={{
          maxWidth: "80%",
          px: 3,
          py: 1.5,
          borderRadius: 2,
          border: 1,
          borderColor: "primary.main",
          color: "primary.main",
          bgcolor: (theme) =>
            alpha(theme.palette.primary.main, BACKGROUND_TINT),
          display: "flex",
          alignItems: "flex-start",
          gap: 1.5,
        }}
      >
        {showSpinner && (
          <CircularProgress
            size={SPINNER_SIZE_PX}
            color="inherit"
            aria-hidden={true}
            sx={{ mt: 0.25, flexShrink: 0 }}
          />
        )}
        <Box sx={{ minWidth: 0 }}>{children}</Box>
      </Paper>
    </Box>
  );
}

PlatformMessage.propTypes = {
  children: PropTypes.node.isRequired,
  showSpinner: PropTypes.bool,
};
