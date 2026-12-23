import React, { useState } from "react";
import PropTypes from "prop-types";
import { Box, ButtonBase, Collapse, Stack, Typography } from "@mui/material";
import { ExpandMore } from "@mui/icons-material";
import { useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { roleColors } from "./SplitPreview";
import { SPLIT_ROLES } from "../../../utils/splitPreview";
import { STRATEGY_KINDS } from "../../../utils/splitsPayload";

const REASONS = [
  "compatibility",
  "cleaning",
  "honestMetrics",
  "performance",
  "consistency",
];

function PartitionChip({ color, label }) {
  return (
    <Box
      component="span"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        height: 20,
        bgcolor: color,
        color: "common.white",
        px: 1.75,
        borderRadius: "6px",
        fontSize: "body2.fontSize",
        fontWeight: 600,
        whiteSpace: "nowrap",
      }}
    >
      {label}
    </Box>
  );
}

PartitionChip.propTypes = {
  color: PropTypes.string.isRequired,
  label: PropTypes.string.isRequired,
};

/**
 * Why the session's preprocessing is worth turning on, folded under the
 * switch so the step stays short for whoever already knows.
 *
 * The honest-metrics reason carries a small diagram in the partition
 * colors of SplitPreview: the training rows fit the preprocessing and the
 * rest only receive it. Under cross-validation there is no fixed
 * validation or test partition, so it speaks of each fold instead.
 */
function PreprocessingPurpose({ strategyKind }) {
  const { t } = useTranslation(["models", "common"]);
  const theme = useTheme();
  const colors = roleColors(theme);
  const [open, setOpen] = useState(false);
  const isCv = strategyKind === STRATEGY_KINDS.CV;

  const diagram = (
    <Stack
      direction="row"
      spacing={1}
      alignItems="center"
      flexWrap="wrap"
      useFlexGap
      sx={{ my: 1.5, fontSize: "subtitle2.fontSize", color: "text.secondary" }}
    >
      <PartitionChip
        color={colors[SPLIT_ROLES.TRAIN]}
        label={t("common:train")}
      />
      <span>{t("models:preprocessingPurpose.diagramFits")}</span>
      {isCv ? (
        <PartitionChip
          color={colors[SPLIT_ROLES.VALIDATION]}
          label={t("models:preprocessingPurpose.diagramFoldEvaluation")}
        />
      ) : (
        <>
          <PartitionChip
            color={colors[SPLIT_ROLES.VALIDATION]}
            label={t("common:validation")}
          />
          <PartitionChip
            color={colors[SPLIT_ROLES.TEST]}
            label={t("common:test")}
          />
        </>
      )}
      <span>
        {t(
          isCv
            ? "models:preprocessingPurpose.diagramReceivesOne"
            : "models:preprocessingPurpose.diagramReceives",
        )}
      </span>
    </Stack>
  );

  return (
    <Box sx={{ mt: 2 }}>
      <ButtonBase
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        sx={{
          gap: 0.5,
          fontSize: "subtitle2.fontSize",
          fontWeight: 600,
          color: "primary.main",
          borderRadius: "6px",
          "&.Mui-focusVisible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 2,
          },
        }}
      >
        {t("models:preprocessingPurpose.toggle")}
        <ExpandMore
          sx={{
            fontSize: 18,
            transform: open ? "rotate(180deg)" : "none",
            transition: `transform ${theme.layout.motion.base} ${theme.layout.motion.easing}`,
          }}
        />
      </ButtonBase>
      <Collapse in={open}>
        <Stack
          spacing={2}
          sx={{
            mt: 2.5,
            pl: 3,
            borderLeft: `2px solid ${theme.palette.divider}`,
          }}
        >
          {REASONS.map((reason) => (
            <Box key={reason}>
              <Typography variant="subtitle2" sx={{ lineHeight: 1.5 }}>
                <Box component="span" sx={{ fontWeight: 700 }}>
                  {t(`models:preprocessingPurpose.${reason}Title`)}
                </Box>{" "}
                {t(`models:preprocessingPurpose.${reason}`)}
              </Typography>
              {reason === "honestMetrics" && (
                <>
                  <Box>{diagram}</Box>
                  <Typography variant="subtitle2" sx={{ lineHeight: 1.5 }}>
                    {t(
                      isCv
                        ? "models:preprocessingPurpose.honestMetricsCvOutcome"
                        : "models:preprocessingPurpose.honestMetricsOutcome",
                    )}
                  </Typography>
                </>
              )}
            </Box>
          ))}
        </Stack>
      </Collapse>
    </Box>
  );
}

PreprocessingPurpose.propTypes = {
  strategyKind: PropTypes.string,
};

export default PreprocessingPurpose;
