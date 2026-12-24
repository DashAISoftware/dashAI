import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  Link,
  Collapse,
  Switch,
  Typography,
  MenuItem,
  TextField,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import { useTranslation } from "react-i18next";
import { getComponentById } from "../../../api/component";
import { useSnackbar } from "notistack";

/**
 * Component for selecting nested cross-validation option with informational messages.
 * When nested CV is enabled, allows configuring the inner loop splitter and folds.
 *
 * @param {boolean} useNestedCV - Whether nested cross-validation is enabled
 * @param {function} onChange - Callback when checkbox state changes
 * @param {object} innerConfig - Inner loop configuration { splitterType, nSplits }
 * @param {function} onInnerConfigChange - Callback when inner config changes
 * @param {object} outerSplit - session.splits object from the parent session
 * @param {number} maxInnerFolds - The maximum number of inner folds allowed
 */
function NestedCVSelector({
  useNestedCV,
  onChange,
  innerConfig,
  onInnerConfigChange,
  outerSplit,
  maxInnerFolds,
}) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const [outerSplitterComponent, setOuterSplitterComponent] = useState(null);
  const [innerSplitterOptions, setInnerSplitterOptions] = useState([]);

  useEffect(() => {
    const getInnerSplitters = async () => {
      try {
        const outerSplitterComponent = await getComponentById(
          outerSplit.splitter_name,
        );
        setOuterSplitterComponent(outerSplitterComponent);

        const innerSplittersArray =
          outerSplitterComponent?.metadata?.compatibleInnerSplitters || [];

        const innerSplitterComponents = await Promise.all(
          innerSplittersArray.map((element) => getComponentById(element)),
        );

        setInnerSplitterOptions(innerSplitterComponents);
      } catch (error) {
        console.error("Error fetching splitters:", error);
        enqueueSnackbar(t("models:error.fetchingInnerSplitters"), {
          variant: "error",
        });
      }
    };

    getInnerSplitters();
  }, [outerSplit, enqueueSnackbar, t]);

  const learnMoreLink = (
    <Link
      href="https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html"
      target="_blank"
      rel="noopener noreferrer"
      sx={{ color: "info.main", fontWeight: 600 }}
    >
      {t("common:learnMore")}
    </Link>
  );

  const handleInnerSplitterChange = (e) => {
    onInnerConfigChange({ ...innerConfig, splitterType: e.target.value });
  };

  const handleInnerFoldsChange = (e) => {
    const raw = e.target.value;
    onInnerConfigChange({
      ...innerConfig,
      nSplits: raw === "" ? "" : Number(raw),
    });
  };

  const foldsValue = innerConfig?.nSplits;
  const currentFolds = Number(foldsValue);
  const showFoldsWarning =
    foldsValue === "" ||
    !Number.isFinite(currentFolds) ||
    currentFolds < 2 ||
    currentFolds > maxInnerFolds;

  const caption = (text) => (
    <Typography
      variant="body2"
      component="span"
      sx={{
        display: "block",
        mb: 1,
        fontWeight: 600,
        color: "text.secondary",
      }}
    >
      {text}
    </Typography>
  );

  return (
    <FormSchemaFieldCard
      label={t("models:label.nestedCrossValidation")}
      headerRight={
        <Switch
          size="small"
          checked={useNestedCV}
          onChange={(e) => onChange(e.target.checked)}
          slotProps={{
            input: { "aria-label": t("models:label.nestedCrossValidation") },
          }}
        />
      }
    >
      <Box
        sx={{
          px: 3,
          py: 2.5,
          borderRadius: `${theme.layout.radius.control}px`,
          bgcolor: alpha(
            theme.palette.info.main,
            theme.palette.mode === "dark" ? 0.12 : 0.06,
          ),
          border: `1px solid ${alpha(theme.palette.info.main, 0.25)}`,
        }}
      >
        <Typography variant="subtitle2" sx={{ lineHeight: 1.5 }}>
          {useNestedCV ? (
            <>
              {t("models:message.processChosenNestedCV") + " "}
              {learnMoreLink}
            </>
          ) : (
            t("models:message.processChosenNormalHPO")
          )}
        </Typography>
        <Typography variant="body2" sx={{ mt: 1, color: "text.secondary" }}>
          {useNestedCV
            ? t("models:message.computationalCostNestedCV")
            : t("models:message.computationalCostNormalHPO")}
        </Typography>
      </Box>

      <Collapse in={useNestedCV} unmountOnExit>
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3, mt: 3.5 }}>
          <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
            {t("models:label.innerLoopConfiguration")}
          </Typography>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: "minmax(0, 1fr) 120px",
              gap: 3,
            }}
          >
            <Box>
              {caption(t("models:label.outerSplitter"))}
              <TextField
                value={outerSplitterComponent?.display_name || ""}
                size="small"
                disabled
                fullWidth
                helperText={t("models:label.outerSplitterInherited")}
              />
            </Box>
            <Box>
              {caption(t("models:label.outerFolds"))}
              <TextField
                value={outerSplit?.n_splits ?? ""}
                size="small"
                disabled
                fullWidth
              />
            </Box>
            <Box>
              {caption(t("models:label.innerSplitter"))}
              <TextField
                select
                value={innerConfig?.splitterType ?? ""}
                onChange={handleInnerSplitterChange}
                size="small"
                fullWidth
              >
                {innerSplitterOptions?.map((splitter) => (
                  <MenuItem key={splitter.name} value={splitter.name}>
                    {splitter.display_name}
                  </MenuItem>
                ))}
              </TextField>
            </Box>
            <Box>
              {caption(t("models:label.innerFolds"))}
              <TextField
                type="number"
                value={foldsValue}
                onChange={handleInnerFoldsChange}
                size="small"
                fullWidth
                inputProps={{ min: 2, max: maxInnerFolds }}
              />
            </Box>
          </Box>
          {showFoldsWarning && (
            <Typography variant="body2" sx={{ color: "warning.main" }}>
              {t("models:message.innerFoldsOutOfRange", {
                min: 2,
                max: maxInnerFolds,
              })}
            </Typography>
          )}
        </Box>
      </Collapse>
    </FormSchemaFieldCard>
  );
}

NestedCVSelector.propTypes = {
  useNestedCV: PropTypes.bool.isRequired,
  onChange: PropTypes.func.isRequired,
  innerConfig: PropTypes.shape({
    splitterType: PropTypes.string,
    nSplits: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
  }).isRequired,
  onInnerConfigChange: PropTypes.func.isRequired,
  outerSplit: PropTypes.object,
  disabled: PropTypes.bool,
  maxInnerFolds: PropTypes.number,
};

export default NestedCVSelector;
