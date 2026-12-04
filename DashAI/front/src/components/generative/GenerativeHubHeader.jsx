import PropTypes from "prop-types";
import { Box, Typography } from "@mui/material";
import ViewModuleIcon from "@mui/icons-material/ViewModule";
import { useTranslation } from "react-i18next";
import NewItemButton from "../threeSectionLayout/NewItemButton";

/**
 * The header at the top of the generative module's left panel: the 64px
 * title row, then the way back to the hub on its own row below it.
 *
 * Every view in the module starts with these rows, so the way back to the hub
 * sits in the same place on all of them. It is extracted from `SessionBar`
 * because the RAG session view splits its left panel between documents and
 * sessions, and the header has to stay above that split rather than travel
 * with the session list.
 *
 * The title row holds nothing but the module name: a control beside it read
 * as an action on the title rather than on the view below.
 *
 * @param {object}   props
 * @param {boolean}  [props.showHubButton=false] - Whether to offer the way
 *   back to the hub under the title. The hub itself has nowhere to go.
 * @param {Function} [props.onHubClick] - Navigates to the hub.
 * @returns {JSX.Element} The header rows.
 */
export default function GenerativeHubHeader({
  showHubButton = false,
  onHubClick,
}) {
  const { t } = useTranslation(["generative"]);

  return (
    <>
      <Box
        p={4}
        sx={{
          height: "64px",
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
        }}
      >
        <Typography variant="body1" color="textSecondary">
          {t("generative:label.generativeModule")}
        </Typography>
      </Box>

      {showHubButton && (
        <Box px={4} pb={4} sx={{ height: "48px", flexShrink: 0 }}>
          <NewItemButton
            onClick={onHubClick}
            title={t("generative:button.generativeHub")}
            EndIcon={ViewModuleIcon}
          />
        </Box>
      )}
    </>
  );
}

GenerativeHubHeader.propTypes = {
  showHubButton: PropTypes.bool,
  onHubClick: PropTypes.func,
};
