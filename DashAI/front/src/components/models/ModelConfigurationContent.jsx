import React from "react";
import PropTypes from "prop-types";
import { Box, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import ParamInfoList from "./ParamInfoBox";
import { formatParamValue, paramLabel } from "../../utils/paramDisplay";

/**
 * Shared body for a run's "Configuración" view — the parameters it was
 * trained with, plus its optimizer setup if it was tuned via HPO. Used both
 * as a tab inside RunResults and as a standalone dialog opened from the
 * compact model card.
 */
function ModelConfigurationContent({ run, model }) {
  const { t } = useTranslation(["models", "common", "configurableObject"]);
  const paramProperties = model?.schema?.properties ?? {};
  const getParamLabel = (key) => paramLabel(key, paramProperties[key]);

  // What the parameters left empty resolved to when the run trained, and
  // where from, as the backend recorded it (Run.resolved_parameters). The
  // parameters keep the empty value, so a retrain resolves it again.
  const resolved = run.resolved_parameters ?? {};
  const parameters = { ...(run.parameters ?? {}) };
  Object.keys(resolved).forEach((key) => {
    if (!(key in parameters)) parameters[key] = null;
  });
  const shown = (key, value) => {
    const entry = resolved[key];
    if (!entry) return value;
    const values = entry.reason?.values ?? {};
    const reason = t(`models:resolved.${entry.reason?.key}`, {
      ...values,
      frequency: values.step
        ? t(`models:frequencyStep.${values.step}`)
        : undefined,
    });
    return `${formatParamValue(
      entry.value,
      paramProperties[key],
      t,
    )} (${reason})`;
  };

  const hasParams = Object.keys(parameters).length > 0;
  const hasOptimizer = run.optimizer_name && run.goal_metric;
  // What a forecasting run did with its session's exogenous variables, as
  // its training recorded it (Run.exogenous); null for any other run.
  const exogenous = run.exogenous;

  if (!hasParams && !hasOptimizer && !exogenous) {
    return (
      <Typography variant="body2" color="text.secondary">
        {t("models:label.noConfigurationAvailable")}
      </Typography>
    );
  }

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 4 }}>
      {hasParams && (
        <Box>
          <Typography
            variant="sectionLabel"
            component="div"
            color="text.secondary"
            sx={{ mb: 2 }}
          >
            {t("models:label.modelConfiguration")}
          </Typography>
          <ParamInfoList
            rows={Object.entries(parameters).map(([key, value]) => [
              getParamLabel(key),
              shown(key, value),
              paramProperties[key],
            ])}
          />
        </Box>
      )}

      {exogenous && (
        <Box>
          <Typography
            variant="sectionLabel"
            component="div"
            color="text.secondary"
            sx={{ mb: 2 }}
          >
            {t("models:exogenous.title")}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {exogenous.used
              ? t("models:exogenous.used", {
                  columns: (exogenous.columns ?? [])
                    .map((column) => column.name)
                    .join(", "),
                })
              : t(
                  `models:exogenous.reason.${exogenous.reason?.key}`,
                  exogenous.reason?.values,
                )}
          </Typography>
        </Box>
      )}

      {hasOptimizer && (
        <Box>
          <Typography
            variant="sectionLabel"
            component="div"
            color="text.secondary"
            sx={{ mb: 2 }}
          >
            {t("common:optimizer")}: {run.optimizer_name}
          </Typography>
          {run.optimizer_parameters &&
            Object.keys(run.optimizer_parameters).length > 0 && (
              <ParamInfoList
                rows={Object.entries(run.optimizer_parameters).map(
                  ([key, value]) => [key, value],
                )}
              />
            )}
          <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
            {t("models:label.goalMetric")}: <strong>{run.goal_metric}</strong>
          </Typography>
        </Box>
      )}
    </Box>
  );
}

ModelConfigurationContent.propTypes = {
  run: PropTypes.shape({
    parameters: PropTypes.object,
    optimizer_name: PropTypes.string,
    optimizer_parameters: PropTypes.object,
    goal_metric: PropTypes.string,
    resolved_parameters: PropTypes.objectOf(
      PropTypes.shape({
        value: PropTypes.number,
        reason: PropTypes.shape({
          key: PropTypes.string,
          values: PropTypes.object,
        }),
      }),
    ),
    exogenous: PropTypes.shape({
      used: PropTypes.bool,
      columns: PropTypes.arrayOf(PropTypes.shape({ name: PropTypes.string })),
      reason: PropTypes.shape({
        key: PropTypes.string,
        values: PropTypes.object,
      }),
    }),
  }).isRequired,
  model: PropTypes.shape({
    schema: PropTypes.object,
  }),
};

export default ModelConfigurationContent;
