import { useState } from "react";
import PropTypes from "prop-types";
import { Box, ButtonBase, Stack, Typography } from "@mui/material";
import CheckIcon from "@mui/icons-material/Check";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";
import PresetInfoDialog from "./PresetInfoDialog";

/** Width of the info button that closes a card on the right, in px. */
const INFO_BUTTON_WIDTH_PX = 48;

/**
 * Focus ring drawn inside each of a card's two buttons. The card clips its
 * content, so an outer ring would be cut off at the card edge.
 */
const INSET_FOCUS_RING = {
  "&:focus-visible": {
    outline: "2px solid",
    outlineColor: "primary.main",
    outlineOffset: -2,
  },
};

/**
 * A vertical list of selectable preset cards.
 *
 * Wears the same card treatment as `ComponentSelector` -- a border that turns
 * primary when active, a tick in the corner -- so a preset reads like the
 * component choices elsewhere in the module. It is a `ButtonBase`, not a
 * `Paper` with a click handler: a preset is a choice, and a choice has to be
 * reachable and operable from the keyboard.
 *
 * Each card is two buttons side by side: the preset itself, and a narrow info
 * button at its right that opens a dialog explaining what the preset does and
 * when to use it. They are siblings, not parent and child: a button inside a
 * button is invalid, and would make the card select itself when the user only
 * wanted to read.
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
          <Box
            key={preset.key}
            sx={{
              display: "flex",
              alignItems: "stretch",
              border: 1,
              borderColor: isSelected ? "primary.main" : "divider",
              borderRadius: 1,
              overflow: "hidden",
              bgcolor: isSelected ? "action.selected" : "background.paper",
              transition:
                "background-color 150ms ease-out, border-color 150ms ease-out",
              "@media (hover: hover)": {
                "&:hover": {
                  borderColor: isSelected ? "primary.main" : "secondary.main",
                },
              },
            }}
          >
            <ButtonBase
              onClick={() => onSelect(preset)}
              disabled={disabled}
              aria-pressed={isSelected}
              sx={{
                display: "block",
                flex: 1,
                minWidth: 0,
                p: 2,
                textAlign: "left",
                cursor: "pointer",
                ...INSET_FOCUS_RING,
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
                    sx={{ alignSelf: "center", flexShrink: 0 }}
                  />
                )}
              </Stack>
            </ButtonBase>
            <ButtonBase
              onClick={() => setInfoPreset(preset)}
              aria-label={t("generative:rag.config.presetInfo.open", {
                name: preset.display_name,
              })}
              sx={{
                width: INFO_BUTTON_WIDTH_PX,
                flexShrink: 0,
                borderLeft: 1,
                borderColor: isSelected ? "primary.main" : "divider",
                color: isSelected ? "primary.main" : "text.secondary",
                transition: "background-color 150ms ease-out",
                ...INSET_FOCUS_RING,
                "@media (hover: hover)": {
                  "&:hover": { bgcolor: "action.hover" },
                },
              }}
            >
              <InfoOutlinedIcon fontSize="small" />
            </ButtonBase>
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
