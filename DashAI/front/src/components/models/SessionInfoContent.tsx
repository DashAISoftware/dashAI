import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ScienceOutlinedIcon from "@mui/icons-material/ScienceOutlined";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { getComponents } from "../../api/component";
import SpecSheet, { type SpecCellData } from "../shared/SpecSheet";
import { formatDate as formatDateJs } from "../../pages/results/constants/formatDate";
import {
  buildStepDisplayNames as buildStepDisplayNamesJs,
  labelForRef as labelForRefJs,
} from "./modelSession/sessionColumnRefs";
import { useSessionRoleColumns as useSessionRoleColumnsJs } from "../../hooks/useTaskMetadata";
import useComponentDisplayName from "../../hooks/useComponentDisplayName";
import { InfoGrid, InfoHeading } from "./session/InfoSheet";
import type { SessionShape } from "./session/runTypes";
import {
  formatParamValue,
  paramLabel,
  type ParamSchemas,
} from "../../utils/paramDisplay";
import type { ModelTask, ModelsDataset } from "./modelsTypes";

interface ConverterMeta {
  name: string;
  display_name?: string | null;
}

interface PreprocessingStep {
  converter: string;
  scope?: unknown[];
}

const formatDate = formatDateJs as unknown as (value: unknown) => string;
const buildStepDisplayNames = buildStepDisplayNamesJs as unknown as (
  steps: PreprocessingStep[],
  meta: Record<string, ConverterMeta>,
) => string[];
const labelForRef = labelForRefJs as unknown as (
  ref: unknown,
  names: string[],
  t: TFunction,
) => string;
const useSessionRoleColumns = useSessionRoleColumnsJs as unknown as (
  session: SessionShape | null,
) => { name: string; label: string; columns: string[] }[];

const SPLITS_META_KEYS = ["splitter_name", "splitType", "splitted_indexes"];

const SPLIT_TYPE_LABEL_KEYS: Record<string, string> = {
  random: "experiments:label.random",
  manual: "experiments:label.manual",
  predefined: "experiments:label.predefined",
  cv: "experiments:label.crossValidation",
};

type Splits = Record<string, unknown> & {
  splitter_name?: string;
  splitType?: string;
  splitted_indexes?: Record<string, unknown[]>;
};

interface SessionInfoContentProps {
  session: SessionShape | null;
  datasets?: ModelsDataset[];
  tasks?: ModelTask[];
  variant?: "dialog" | "bar";
}

const parseSplits = (raw: SessionShape["splits"]): Splits | null => {
  try {
    return typeof raw === "string"
      ? (JSON.parse(raw) as Splits)
      : ((raw ?? null) as Splits | null);
  } catch {
    return null;
  }
};

function ConverterRows({
  rows,
}: {
  rows: { key: string; name: string; scope: string }[];
}) {
  const theme = useTheme();
  return (
    <Box
      component="ol"
      sx={{
        listStyle: "none",
        m: 0,
        p: 0,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        borderRadius: `${theme.layout.radius.surface}px`,
        overflow: "hidden",
        bgcolor: "background.paper",
      }}
    >
      {rows.map((row, index) => (
        <Box
          component="li"
          key={row.key}
          sx={{
            display: "flex",
            alignItems: "flex-start",
            gap: 3,
            px: 4,
            py: 2.5,
            borderTop:
              index > 0 ? `1px solid ${theme.palette.divider}` : "none",
          }}
        >
          <Typography
            component="p"
            variant="code"
            sx={{
              color: "text.secondary",
              pt: 0.25,
              minWidth: 16,
            }}
          >
            {index + 1}
          </Typography>
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
              {row.name}
            </Typography>
            {row.scope && (
              <Typography
                variant="body2"
                sx={{
                  mt: 0.25,
                  color: "text.secondary",
                  overflowWrap: "anywhere",
                }}
              >
                {row.scope}
              </Typography>
            )}
          </Box>
        </Box>
      ))}
    </Box>
  );
}

function Block({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Box component="section">
      <InfoHeading>{label}</InfoHeading>
      {children}
    </Box>
  );
}

export default function SessionInfoContent({
  session,
  datasets = [],
  tasks = [],
  variant = "dialog",
}: SessionInfoContentProps) {
  const theme = useTheme();
  const { t, i18n } = useTranslation([
    "common",
    "experiments",
    "models",
    "configurableObject",
  ]);
  const roleColumns = useSessionRoleColumns(session);
  const strategyLabel = useComponentDisplayName(session?.evaluation_strategy);
  const [convertersMeta, setConvertersMeta] = useState<
    Record<string, ConverterMeta>
  >({});
  const [splitterComponent, setSplitterComponent] = useState<{
    display_name?: string | null;
    schema?: { properties?: ParamSchemas };
  } | null>(null);

  const splits = useMemo(() => parseSplits(session?.splits), [session?.splits]);
  const genericSplitter =
    splits && !splits.splitType ? (splits.splitter_name ?? null) : null;

  useEffect(() => {
    let cancelled = false;
    (getComponents({ selectTypes: ["Converter"] } as never) as Promise<unknown>)
      .then((data) => {
        if (cancelled) return;
        const list = Array.isArray(data) ? (data as ConverterMeta[]) : [];
        setConvertersMeta(Object.fromEntries(list.map((c) => [c.name, c])));
      })
      .catch((error: unknown) =>
        console.error("Failed to fetch converter metadata:", error),
      );
    return () => {
      cancelled = true;
    };
  }, [i18n.language]);

  useEffect(() => {
    if (!genericSplitter) return undefined;
    let cancelled = false;
    (getComponents({ model: genericSplitter } as never) as Promise<unknown>)
      .then((component) => {
        if (!cancelled) setSplitterComponent(component as never);
      })
      .catch((error: unknown) =>
        console.error("Failed to fetch the splitter metadata:", error),
      );
    return () => {
      cancelled = true;
    };
  }, [genericSplitter, i18n.language]);

  if (!session) return null;

  const steps = (session.preprocessing?.steps ?? []) as PreprocessingStep[];
  const stepNames = buildStepDisplayNames(steps, convertersMeta);

  const datasetName = !session.dataset_id
    ? t("common:unknown")
    : (datasets.find((dataset) => dataset.id === session.dataset_id)?.name ??
      (datasets.length ? t("common:datasetNotFound") : t("common:unknown")));
  const task = tasks.find((item) => item.name === session.task_name);
  const taskName = session.task_name
    ? task?.display_name || session.task_name
    : t("common:unknown");

  const yesNo = (value: unknown) => t(value ? "common:yes" : "common:no");
  const mono = (key: string, label: string, value: unknown): SpecCellData => ({
    key,
    label,
    value: value == null ? "" : String(value),
    mono: true,
  });

  const configCells: SpecCellData[] = roleColumns.map((role) => ({
    key: `role-${role.name}`,
    label: role.label,
    value: (
      <Box
        component="span"
        sx={{ wordBreak: "normal", overflowWrap: "anywhere" }}
      >
        {role.columns.join(", ")}
      </Box>
    ),
    wide: variant === "dialog" && role.columns.join(", ").length > 40,
  }));

  if (genericSplitter && splits) {
    const properties = splitterComponent?.schema?.properties ?? {};
    configCells.push({
      key: "splitter",
      label: t("experiments:label.splitter"),
      value: splitterComponent?.display_name ?? genericSplitter,
    });
    Object.entries(splits)
      .filter(([key]) => !SPLITS_META_KEYS.includes(key))
      .forEach(([key, value]) => {
        const label = paramLabel(key, properties[key]);
        const shown = formatParamValue(value, properties[key], t);
        configCells.push(
          typeof value === "boolean"
            ? { key, label, value: shown }
            : mono(key, label, shown),
        );
      });
  } else if (splits?.splitType) {
    configCells.push({
      key: "splitType",
      label: t("experiments:label.splitType"),
      value: t(SPLIT_TYPE_LABEL_KEYS[splits.splitType] || splits.splitType),
    });
    const seed = splits.random_state ?? splits.seed;
    if (splits.splitType === "random") {
      configCells.push(
        mono("train", t("common:train"), splits.train),
        mono("validation", t("common:validation"), splits.validation),
        mono("test", t("common:test"), splits.test),
        {
          key: "shuffle",
          label: t("experiments:label.shuffle"),
          value: yesNo(splits.shuffle),
        },
        {
          key: "stratify",
          label: t("experiments:label.stratify"),
          value: yesNo(splits.stratify),
        },
        mono("seed", t("experiments:label.seed"), seed),
      );
    } else if (splits.splitType === "cv") {
      if (splits.n_splits !== undefined) {
        configCells.push(
          mono("folds", t("experiments:label.numFolds"), splits.n_splits),
        );
      }
      if (splits.n_repeats !== undefined) {
        configCells.push(
          mono("repeats", t("experiments:label.numRepeats"), splits.n_repeats),
        );
      }
      if (splits.group_column) {
        configCells.push({
          key: "group",
          label: t("experiments:label.groupColumn"),
          value: String(splits.group_column),
        });
      }
      configCells.push(mono("seed", t("experiments:label.seed"), seed));
    } else {
      const indexes = splits.splitted_indexes ?? {};
      const count = (primary?: unknown[], legacy?: unknown) =>
        (primary ?? (Array.isArray(legacy) ? legacy : [])).length;
      configCells.push(
        mono(
          "train",
          t("common:train"),
          count(indexes.train_indexes, splits.train),
        ),
        mono(
          "validation",
          t("common:validation"),
          count(indexes.val_indexes, splits.validation),
        ),
        mono(
          "test",
          t("common:test"),
          count(indexes.test_indexes, splits.test),
        ),
      );
    }
  }

  const description = session.description?.trim() ?? "";
  const factCells: SpecCellData[] = [
    ...(variant === "bar"
      ? [{ key: "name", label: t("common:name"), value: session.name }]
      : []),
    { key: "task", label: t("common:task"), value: taskName },
    {
      key: "dataset",
      label: t("common:associatedDataset"),
      value: datasetName,
      truncate: true,
    },
    {
      key: "strategy",
      label: t("models:info.evaluation"),
      value: strategyLabel ?? "",
    },
    {
      key: "created",
      label: t("common:createdAt"),
      value: session.created ? formatDate(session.created) : "",
    },
    {
      key: "modified",
      label: t("common:lastModified"),
      value: session.last_modified ? formatDate(session.last_modified) : "",
    },
    {
      key: "description",
      label: t("common:description"),
      value: description,
      wide: true,
    },
  ];

  const converterRows = steps.map((step, index) => ({
    key: `${step.converter}-${index}`,
    name: stepNames[index],
    scope: (step.scope ?? [])
      .map((ref) => labelForRef(ref, stepNames, t))
      .join(", "),
  }));

  const minCellWidth = variant === "bar" ? 108 : 150;

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 5 }}>
      {variant === "dialog" ? (
        <SpecSheet
          title={session.name}
          Icon={ScienceOutlinedIcon}
          iconColor={theme.palette.accent.blue}
          status={
            <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
              {taskName}
            </Typography>
          }
          cells={factCells.filter((cell) => cell.key !== "task")}
        />
      ) : (
        <Block label={t("common:session")}>
          <InfoGrid cells={factCells} minCellWidth={minCellWidth} />
        </Block>
      )}
      {configCells.length > 0 && (
        <Block label={t("models:label.sessionConfiguration")}>
          <InfoGrid cells={configCells} minCellWidth={minCellWidth} />
        </Block>
      )}
      {converterRows.length > 0 && (
        <Block label={t("models:label.appliedConverters")}>
          <ConverterRows rows={converterRows} />
        </Block>
      )}
    </Box>
  );
}
