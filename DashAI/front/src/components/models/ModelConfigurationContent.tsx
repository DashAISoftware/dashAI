import { Box, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import useMetricLabel from "./useMetricLabel";
import useComponentInfo from "../../hooks/useComponentInfo";
import { formatParamValue } from "../../utils/paramDisplay";
import { InfoGrid, InfoHeading, ParamGrid } from "./session/InfoSheet";
import type { SessionModel, SessionRun } from "./session/runTypes";

interface ResolvedEntry {
  value: number | string;
  reason?: { key?: string; values?: Record<string, unknown> };
}

interface ExogenousInfo {
  used?: boolean;
  columns?: { name: string }[];
  reason?: { key?: string; values?: Record<string, unknown> };
}

interface ModelConfigurationContentProps {
  run: SessionRun;
  model?: SessionModel | null;
  minCellWidth?: number;
}

export default function ModelConfigurationContent({
  run,
  model,
  minCellWidth = 108,
}: ModelConfigurationContentProps) {
  const { t } = useTranslation(["models", "common", "configurableObject"]);
  const metricLabel = useMetricLabel() as (name?: string | null) => string;
  const optimizer = useComponentInfo(run.optimizer_name);
  const properties = model?.schema?.properties ?? {};

  const resolved = (run.resolved_parameters ?? {}) as Record<
    string,
    ResolvedEntry
  >;
  const parameters: Record<string, unknown> = { ...(run.parameters ?? {}) };
  Object.keys(resolved).forEach((key) => {
    if (!(key in parameters)) parameters[key] = null;
  });
  const shown = (key: string, value: unknown) => {
    const entry = resolved[key];
    if (!entry) return formatParamValue(value, properties[key], t);
    const values = entry.reason?.values ?? {};
    const reason = t(`models:resolved.${entry.reason?.key}`, {
      ...values,
      frequency: values.step
        ? t(`models:frequencyStep.${String(values.step)}`)
        : undefined,
    });
    return `${formatParamValue(entry.value, properties[key], t)} (${reason})`;
  };

  const hasParams = Object.keys(parameters).length > 0;
  const hasOptimizer = Boolean(run.optimizer_name && run.goal_metric);
  const exogenous = (run.exogenous ?? null) as ExogenousInfo | null;
  const optimizerParameters = (run.optimizer_parameters ?? {}) as Record<
    string,
    unknown
  >;

  if (!hasParams && !hasOptimizer && !exogenous) {
    return (
      <Box component="section">
        <InfoHeading>{t("models:label.modelConfiguration")}</InfoHeading>
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          {t("models:label.noConfigurationAvailable")}
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 5 }}>
      {hasParams && (
        <Box component="section">
          <InfoHeading>{t("models:label.modelConfiguration")}</InfoHeading>
          <ParamGrid
            params={parameters}
            properties={properties}
            shown={shown}
            minCellWidth={minCellWidth}
          />
        </Box>
      )}

      {exogenous && (
        <Box component="section">
          <InfoHeading>{t("models:exogenous.title")}</InfoHeading>
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {exogenous.used
              ? t("models:exogenous.used", {
                  columns: (exogenous.columns ?? [])
                    .map((column) => column.name)
                    .join(", "),
                })
              : t(
                  `models:exogenous.reason.${exogenous.reason?.key}`,
                  exogenous.reason?.values ?? {},
                )}
          </Typography>
        </Box>
      )}

      {hasOptimizer && (
        <Box component="section">
          <InfoHeading>{t("models:label.optimizerConfiguration")}</InfoHeading>
          <InfoGrid
            minCellWidth={minCellWidth}
            cells={[
              {
                key: "optimizer",
                label: t("common:optimizer"),
                value: optimizer.displayName,
              },
              {
                key: "goal",
                label: t("models:label.goalMetric"),
                value: metricLabel(run.goal_metric),
              },
            ]}
          />
          {Object.keys(optimizerParameters).length > 0 && (
            <Box sx={{ mt: 2 }}>
              <ParamGrid
                params={optimizerParameters}
                properties={optimizer.properties}
                minCellWidth={minCellWidth}
              />
            </Box>
          )}
        </Box>
      )}
    </Box>
  );
}
