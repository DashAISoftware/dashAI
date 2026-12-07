import { useState } from "react";
import PropTypes from "prop-types";
import { Box, ButtonBase, IconButton, Stack, Typography } from "@mui/material";
import CheckIcon from "@mui/icons-material/Check";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";
import PresetInfoDialog from "./PresetInfoDialog";

/**
 * Space kept free at the right of a card for its info button: the button's
 * size plus the gap to the card edge, in spacing units.
 */
const INFO_BUTTON_GUTTER = 5;

/**
 * A vertical list of selectable preset cards.
 *
 * Wears the same card treatment as `ComponentSelector` -- a border that turns
 * primary when active, a tick in the corner -- so a preset reads like the
 * component choices elsewhere in the module. It is a `ButtonBase`, not a
 * `Paper` with a click handler: a preset is a choice, and a choice has to be
 * reachable and operable from the keyboard.
 *
 * Each card carries a circled info button that opens a dialog explaining what
 * the preset does and when to use it. The button is a sibling of the selection
 * button, not a child: a button inside a button is invalid and would make the
 * card select itself when the user only wanted to read.
 *
 * @param {object}   props
 * @param {Array}    props.presets - Presets, each `{key, display_name,
 *   description, what_it_does, recommended_for, component, params}`.
 * @param {string}   [props.activeKey] - The preset the draft currently matches,
 *   or null when the configuration is custom.
 * @param {Function} props.onSelect - Called with the chosen preset.
 * @param {boolean}  [props.disabled] - Renders every card inert.
 * @returns {JSX.Element} The card list.
 */
export default function PresetCardList({
  presets,
  activeKey,
  onSelect,
  disabled = false,
}) {
  const { t } = useTranslation(["generative"]);
  const [infoPreset, setInfoPreset] = useState(null);

  return (
    <Stack spacing={1}>
      {presets.map((preset) => {
        const isSelected = activeKey === preset.key;
        return (
          <Box key={preset.key} sx={{ position: "relative" }}>
            <ButtonBase
              onClick={() => onSelect(preset)}
              disabled={disabled}
              aria-pressed={isSelected}
              sx={{
                display: "block",
                width: "100%",
                p: 2,
                pr: INFO_BUTTON_GUTTER,
                textAlign: "left",
                cursor: "pointer",
                border: 1,
                borderColor: isSelected ? "primary.main" : "divider",
                borderRadius: 1,
                bgcolor: isSelected ? "action.selected" : "background.paper",
                transition:
                  "background-color 150ms ease-out, border-color 150ms ease-out",
                "&:focus-visible": {
                  outline: "2px solid",
                  outlineColor: "primary.main",
                  outlineOffset: 2,
                },
                "@media (hover: hover)": {
                  "&:hover": {
                    borderColor: isSelected ? "primary.main" : "secondary.main",
                  },
                },
              }}
            >
              <Stack direction="row" alignItems="flex-start" spacing={1}>
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography variant="subtitle2">
                    {preset.display_name}
                  </Typography>
                  {preset.description && (
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{
                        display: "-webkit-box",
                        WebkitLineClamp: 2,
                        WebkitBoxOrient: "vertical",
                        overflow: "hidden",
                        mt: 0.5,
                      }}
                    >
                      {preset.description}
                    </Typography>
                  )}
                </Box>
                {isSelected && (
                  <CheckIcon
                    fontSize="small"
                    color="primary"
                    sx={{ mt: 0.25, flexShrink: 0 }}
                  />
                )}
              </Stack>
            </ButtonBase>
            <IconButton
              size="small"
              onClick={() => setInfoPreset(preset)}
              aria-label={t("generative:rag.config.presetInfo.open", {
                name: preset.display_name,
              })}
              sx={{
                position: "absolute",
                top: 8,
                right: 8,
                color: isSelected ? "primary.main" : "text.secondary",
              }}
            >
              <InfoOutlinedIcon fontSize="small" />
            </IconButton>
          </Box>
        );
      })}
      <PresetInfoDialog
        open={infoPreset !== null}
        onClose={() => setInfoPreset(null)}
        preset={infoPreset}
      />
    </Stack>
  );
}

PresetCardList.propTypes = {
  presets: PropTypes.array.isRequired,
  activeKey: PropTypes.string,
  onSelect: PropTypes.func.isRequired,
  disabled: PropTypes.bool,
};
