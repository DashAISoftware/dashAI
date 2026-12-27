import { useEffect, useState } from "react";
import PropTypes from "prop-types";
import { Box, Slider, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import { TOP_K_MAX, TOP_K_MIN, isSliderTopK } from "./retrieverTopK";

const SLIDER_MARKS = [
  { value: TOP_K_MIN, label: String(TOP_K_MIN) },
  { value: TOP_K_MAX, label: String(TOP_K_MAX) },
];

/**
 * The retrieval Top K: how many chunks are retrieved to answer each question.
 *
 * A slider covers the range most sessions need. A value outside that range, or
 * one the slider cannot set because it belongs to an advanced configuration, is
 * shown as plain text instead of a slider that would misrepresent it. The
 * slider only reports its value when the user lets go, so dragging it does not
 * rebuild the retriever on every step.
 *
 * @param {object}   props
 * @param {number}   props.value - The Top K currently configured.
 * @param {boolean}  props.adjustable - Whether the slider can set it. When
 *   false the value is shown as text.
 * @param {Function} props.onCommit - Called with the new Top K once the user
 *   releases the slider.
 * @returns {JSX.Element} The control.
 */
export default function TopKControl({ value, adjustable, onCommit }) {
  const { t } = useTranslation(["generative"]);
  const [pending, setPending] = useState(value);

  useEffect(() => {
    setPending(value);
  }, [value]);

  const showSlider = adjustable && isSliderTopK(value);

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 0.5 }}>
      {showSlider ? (
        <>
          <Box
            sx={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "baseline",
              gap: 2,
            }}
          >
            <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
              {t("generative:rag.config.topK.label")}
            </Typography>
            <Typography
              component="p"
              variant="code"
              sx={{ fontWeight: 500, color: "text.secondary" }}
            >
              {pending}
            </Typography>
          </Box>
          <Slider
            size="small"
            min={TOP_K_MIN}
            max={TOP_K_MAX}
            step={1}
            marks={SLIDER_MARKS}
            value={pending}
            valueLabelDisplay="auto"
            onChange={(_event, next) => setPending(next)}
            onChangeCommitted={(_event, next) => onCommit(next)}
            aria-label={t("generative:rag.config.topK.label")}
            sx={{ mx: 1, width: "calc(100% - 16px)" }}
          />
        </>
      ) : (
        <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
          {t("generative:rag.config.topK.selected", { value })}
        </Typography>
      )}
      <Typography variant="body2" sx={{ color: "text.secondary" }}>
        {t("generative:rag.config.topK.description")}
      </Typography>
    </Box>
  );
}

TopKControl.propTypes = {
  value: PropTypes.number.isRequired,
  adjustable: PropTypes.bool.isRequired,
  onCommit: PropTypes.func.isRequired,
};
