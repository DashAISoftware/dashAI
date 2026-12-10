import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import useMetricLabel from "./useMetricLabel";
import { formatStatistic as formatStatisticJs } from "../../utils/statisticalTests";
import { formatDate as formatDateJs } from "../../pages/results/constants/formatDate";
import type {
  TechnicalDetailRow,
  TechnicalDetailSection,
} from "./TechnicalDetails";

export interface StatisticalTestRecord {
  metric_name?: string | null;
  metric_split?: string | null;
  run_ids?: (number | string)[] | null;
  run_names?: Record<string, string> | null;
  params?: Record<string, unknown> | null;
  statistic?: number | string | null;
  p_value?: number | null;
  details?: Record<string, unknown> | null;
  created?: string | null;
}

export interface PerRunRecord {
  id: number | string;
  name: string;
  resp?: StatisticalTestRecord | null;
  error?: string | null;
}

const formatStatistic = formatStatisticJs as unknown as (
  value: unknown,
) => string;
const formatDate = formatDateJs as unknown as (value: unknown) => string;

const ALTERNATIVE_LABELS: Record<string, string> = {
  "two-sided": "models:label.twoSided",
  greater: "models:label.greater",
  less: "models:label.less",
};

const CORRECTION_LABELS: Record<string, string> = {
  holm: "Holm",
  bonferroni: "Bonferroni",
};

const DETAIL_LABELS: Record<string, string> = {
  degrees_of_freedom: "models:label.degreesOfFreedom",
  mean_difference: "models:label.meanDifference",
  correction_factor: "models:label.correctionFactor",
  corrected_variance: "models:label.correctedVariance",
  differences: "models:label.scoreDifferences",
  score_differences: "models:label.scoreDifferences",
  data: "models:label.foldScores",
};

const HANDLED_DETAILS = new Set(["run", "alternative", "correction_method"]);

const humanize = (key: string) => {
  const words = key.replace(/_/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
};

export default function useStatisticalTestDetails() {
  const { t } = useTranslation(["models", "common"]);
  const metricLabel = useMetricLabel();

  const formatValue = useCallback(
    (value: unknown): string => {
      if (value === null || value === undefined) return "";
      if (typeof value === "number") {
        return Number.isFinite(value) ? String(value) : formatStatistic(value);
      }
      if (typeof value === "boolean") {
        return value ? t("common:yes") : t("common:no");
      }
      if (Array.isArray(value)) {
        return value
          .map((item) => formatValue(item))
          .filter(Boolean)
          .join(", ");
      }
      if (typeof value === "object") {
        return Object.entries(value as Record<string, unknown>)
          .map(([key, item]) => `${humanize(key)} ${formatValue(item)}`)
          .join(", ");
      }
      return String(value);
    },
    [t],
  );

  const contextRows = useCallback(
    (record: StatisticalTestRecord | null | undefined) => {
      if (!record) return [] as TechnicalDetailRow[];
      const params = record.params ?? {};
      const details = record.details ?? {};
      const alternative = (params.alternative ?? details.alternative) as
        string | undefined;
      const correction = (params.correction_method ??
        details.correction_method) as string | undefined;
      const rows: TechnicalDetailRow[] = [
        {
          key: "metric",
          label: t("models:label.metric"),
          value: record.metric_name ? metricLabel(record.metric_name) : null,
        },
        {
          key: "split",
          label: t("models:label.metricSplit"),
          value: record.metric_split
            ? t(`models:label.${record.metric_split}`, {
                defaultValue: record.metric_split,
              })
            : null,
        },
        {
          key: "alternative",
          label: t("models:label.alternativeHypothesis"),
          value: alternative
            ? ALTERNATIVE_LABELS[alternative]
              ? t(ALTERNATIVE_LABELS[alternative])
              : alternative
            : null,
        },
        {
          key: "correction",
          label: t("models:label.correctionMethod"),
          value: correction
            ? (CORRECTION_LABELS[correction] ?? correction)
            : null,
        },
      ];
      Object.entries(params)
        .filter(([key]) => !HANDLED_DETAILS.has(key))
        .forEach(([key, value]) => {
          rows.push({
            key: `param-${key}`,
            label: humanize(key),
            value: formatValue(value),
          });
        });
      return rows;
    },
    [formatValue, metricLabel, t],
  );

  const resultRows = useCallback(
    (record: StatisticalTestRecord | null | undefined) => {
      if (!record) return [] as TechnicalDetailRow[];
      const rows: TechnicalDetailRow[] = [
        {
          key: "statistic",
          label: t("models:label.statistic"),
          value:
            record.statistic === null || record.statistic === undefined
              ? null
              : formatValue(
                  typeof record.statistic === "string"
                    ? Number(record.statistic)
                    : record.statistic,
                ),
          mono: true,
        },
        {
          key: "pValue",
          label: t("models:label.pValue"),
          value: formatValue(record.p_value),
          mono: true,
        },
      ];
      Object.entries(record.details ?? {})
        .filter(([key]) => !HANDLED_DETAILS.has(key))
        .forEach(([key, value]) => {
          rows.push({
            key: `detail-${key}`,
            label: DETAIL_LABELS[key] ? t(DETAIL_LABELS[key]) : humanize(key),
            value: formatValue(value),
            mono: typeof value === "number" || Array.isArray(value),
          });
        });
      return rows;
    },
    [formatValue, t],
  );

  const savedRow = useCallback(
    (record: StatisticalTestRecord | null | undefined): TechnicalDetailRow => ({
      key: "saved",
      label: t("models:label.savedOn"),
      value: record?.created ? formatDate(record.created) : null,
    }),
    [t],
  );

  const singleTestSections = useCallback(
    (record: StatisticalTestRecord): TechnicalDetailSection[] => {
      const ids = record.run_ids ?? [];
      const names = record.run_names ?? {};
      const runNames = ids.length
        ? ids.map((id) => names[String(id)] || t("models:untitledRun"))
        : Object.values(names);
      return [
        {
          key: "test",
          rows: [
            ...contextRows(record),
            {
              key: "runs",
              label: t("models:label.comparedRuns"),
              value: runNames.join(", "),
            },
            ...resultRows(record),
            savedRow(record),
          ],
        },
      ];
    },
    [contextRows, resultRows, savedRow, t],
  );

  const perRunSections = useCallback(
    (entries: PerRunRecord[]): TechnicalDetailSection[] => {
      const head = entries.find((entry) => entry.resp)?.resp;
      return [
        {
          key: "test",
          rows: [...contextRows(head), savedRow(head)],
        },
        ...entries.map((entry, index) => ({
          key: `run-${index}`,
          title: entry.name,
          rows: entry.resp
            ? resultRows(entry.resp)
            : [
                {
                  key: "error",
                  label: t("models:label.notEvaluable"),
                  value: entry.error ?? "",
                },
              ],
        })),
      ];
    },
    [contextRows, resultRows, savedRow, t],
  );

  return { singleTestSections, perRunSections };
}
