import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import FactCheckOutlinedIcon from "@mui/icons-material/FactCheckOutlined";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { getComponents } from "../../../api/component";
import { TagChip } from "../../shared/TagChip";
import LoadingText from "../../shared/LoadingText";
import SessionConfigBar, { ConfigSection } from "./SessionConfigBar";
import {
  protectedRolesFirst as protectedRolesFirstJs,
  shownRoles as shownRolesJs,
} from "../modelSession/columnRoles";
import {
  buildStepDisplayNames as buildStepDisplayNamesJs,
  labelForRef as labelForRefJs,
} from "../modelSession/sessionColumnRefs";

interface Component {
  name: string;
  display_name?: string;
}

interface Role {
  name: string;
  label?: string;
  transformable?: boolean;
  max?: number | string;
}

interface SummaryStep {
  converter: string;
}

interface SessionDraftSummary {
  evaluation_strategy?: string;
  splits?: Record<string, unknown>;
  splitPartitions?: string[] | null;
  applyPreprocessing?: boolean;
  preprocessing?: SummaryStep[];
  column_roles_stage1?: Record<string, string[]>;
  column_roles?: Record<string, unknown[]>;
}

interface SessionSummaryProps {
  name: string;
  task: {
    name: string;
    display_name?: string;
    metadata?: { column_roles?: Role[] };
  } | null;
  datasetName?: string;
  newExp: SessionDraftSummary;
}

const shownRoles = shownRolesJs as unknown as (metadata: unknown) => Role[];
const protectedRolesFirst = protectedRolesFirstJs as unknown as (
  roles: Role[],
) => Role[];
const buildStepDisplayNames = buildStepDisplayNamesJs as unknown as (
  steps: SummaryStep[],
  meta: Record<string, Component>,
) => string[];
const labelForRef = labelForRefJs as unknown as (
  ref: unknown,
  names: string[],
  t: TFunction,
) => string;

const PARTITIONS = ["train", "validation", "test"] as const;

const fetchList = async (query: Record<string, unknown>) => {
  try {
    const data = (await getComponents(query as never)) as unknown;
    return Array.isArray(data) ? (data as Component[]) : [];
  } catch (error) {
    console.error("Failed to load the session summary data:", error);
    return [];
  }
};

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Box sx={{ minWidth: 0, "& + &": { mt: 2 } }}>
      <Typography variant="body2" sx={{ color: "text.secondary" }}>
        {label}
      </Typography>
      <Box
        sx={{
          mt: 0.5,
          fontSize: "subtitle2.fontSize",
          fontWeight: 600,
          overflowWrap: "anywhere",
        }}
      >
        {children}
      </Box>
    </Box>
  );
}

function Chips({ labels }: { labels: string[] }) {
  return (
    <Box
      component="ul"
      sx={{
        listStyle: "none",
        m: 0,
        p: 0,
        display: "flex",
        flexWrap: "wrap",
        gap: 1,
      }}
    >
      {labels.map((label) => (
        <Box component="li" key={label} sx={{ display: "flex", minWidth: 0 }}>
          <TagChip label={label} />
        </Box>
      ))}
    </Box>
  );
}

function Muted({ children }: { children: ReactNode }) {
  return (
    <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
      {children}
    </Typography>
  );
}

export default function SessionSummary({
  name,
  task,
  datasetName,
  newExp,
}: SessionSummaryProps) {
  const { t } = useTranslation(["models", "common"]);
  const [lists, setLists] = useState<{
    strategies: Component[];
    splitters: Component[];
    metrics: Component[];
    converters: Component[];
  } | null>(null);
  const taskName = task?.name;

  useEffect(() => {
    if (!taskName) return undefined;
    let cancelled = false;
    Promise.all([
      fetchList({
        selectTypes: ["EvaluationStrategy"],
        relatedComponent: taskName,
      }),
      fetchList({ selectTypes: ["Splitter"], relatedComponent: taskName }),
      fetchList({ selectTypes: ["Metric"], relatedComponent: taskName }),
      fetchList({ selectTypes: ["Converter"] }),
    ]).then(([strategies, splitters, metrics, converters]) => {
      if (!cancelled) setLists({ strategies, splitters, metrics, converters });
    });
    return () => {
      cancelled = true;
    };
  }, [taskName]);

  const displayName = (items: Component[] | undefined, value?: string) => {
    if (!value) return "";
    const found = items?.find((item) => item.name === value);
    return found?.display_name || value;
  };

  const steps = useMemo(
    () => (newExp.applyPreprocessing ? newExp.preprocessing || [] : []),
    [newExp.applyPreprocessing, newExp.preprocessing],
  );
  const stepNames = useMemo(
    () =>
      buildStepDisplayNames(
        steps,
        Object.fromEntries(
          (lists?.converters ?? []).map((item) => [item.name, item]),
        ),
      ),
    [steps, lists?.converters],
  );

  const roles = protectedRolesFirst(shownRoles(task?.metadata));
  const finalRoles = newExp.column_roles ?? {};
  const baseRoles = newExp.column_roles_stage1 ?? {};
  const columnsFor = (role: Role) => {
    const refs = finalRoles[role.name];
    if (refs?.length) {
      return refs.map((ref) => labelForRef(ref, stepNames, t));
    }
    return baseRoles[role.name] ?? [];
  };

  const partitions = (newExp.splitPartitions ?? []).filter(
    (partition): partition is (typeof PARTITIONS)[number] =>
      (PARTITIONS as readonly string[]).includes(partition),
  );
  const partitionLabel = (partition: (typeof PARTITIONS)[number]) => {
    const share = newExp.splits?.[partition];
    const label = t(`common:${partition}`);
    return typeof share === "number" && share > 0 && share <= 1
      ? `${label} ${Math.round(share * 100)}%`
      : label;
  };
  const splitterName = newExp.splits?.splitter_name as string | undefined;
  const taskLabel = task?.display_name || task?.name || "";

  return (
    <SessionConfigBar
      title={t("models:sessionConfig.summaryTitle")}
      Icon={FactCheckOutlinedIcon}
      footer={
        <Typography variant="body2" sx={{ color: "text.secondary" }}>
          {t("models:sessionConfig.summaryFooter")}
        </Typography>
      }
    >
      <ConfigSection label={t("models:sessionConfig.summarySession")}>
        <Fact label={t("models:sessionConfig.summaryName")}>{name}</Fact>
        <Fact label={t("models:sessionConfig.summaryTask")}>{taskLabel}</Fact>
        <Fact label={t("models:sessionConfig.dataset")}>
          {datasetName || ""}
        </Fact>
      </ConfigSection>

      <ConfigSection label={t("models:sessionConfig.summaryEvaluation")}>
        {lists == null ? (
          <Muted>
            <LoadingText>
              {t("models:sessionConfig.summaryLoading")}
            </LoadingText>
          </Muted>
        ) : (
          <>
            <Fact label={t("models:sessionConfig.summaryStrategy")}>
              {displayName(lists.strategies, newExp.evaluation_strategy)}
            </Fact>
            {splitterName && (
              <Fact label={t("models:sessionConfig.summarySplitter")}>
                {displayName(lists.splitters, splitterName)}
              </Fact>
            )}
            {partitions.length > 0 && (
              <Fact label={t("models:sessionConfig.summaryPartitions")}>
                <Chips labels={partitions.map(partitionLabel)} />
              </Fact>
            )}
          </>
        )}
      </ConfigSection>

      <ConfigSection
        label={t("models:sessionConfig.summaryPreprocessing")}
        count={steps.length}
      >
        {steps.length === 0 ? (
          <Muted>{t("models:sessionConfig.summaryNoPreprocessing")}</Muted>
        ) : (
          <Box
            component="ol"
            sx={{ listStyle: "none", m: 0, p: 0, display: "grid", gap: 1 }}
          >
            {steps.map((step, index) => (
              <Box
                component="li"
                key={`${step.converter}-${index}`}
                sx={{
                  display: "flex",
                  gap: 2,
                  fontSize: "subtitle2.fontSize",
                  fontWeight: 600,
                }}
              >
                <Box
                  component="span"
                  sx={{
                    fontFamily: "fontFamilyMono",
                    fontSize: "code.fontSize",
                    color: "text.secondary",
                    minWidth: 20,
                    pt: 0.25,
                  }}
                >
                  {String(index + 1).padStart(2, "0")}
                </Box>
                <span>{stepNames[index]}</span>
              </Box>
            ))}
          </Box>
        )}
      </ConfigSection>

      <ConfigSection label={t("models:sessionConfig.summaryColumns")}>
        {roles.map((role) => {
          const columns = columnsFor(role);
          return (
            <Fact key={role.name} label={role.label || role.name}>
              {columns.length ? (
                <Chips labels={columns} />
              ) : (
                <Muted>{t("models:sessionConfig.summaryNotChosen")}</Muted>
              )}
            </Fact>
          );
        })}
      </ConfigSection>

      <ConfigSection
        label={t("models:sessionConfig.summaryMetrics")}
        count={lists?.metrics.length}
      >
        {lists == null ? (
          <Muted>
            <LoadingText>
              {t("models:sessionConfig.summaryLoading")}
            </LoadingText>
          </Muted>
        ) : lists.metrics.length === 0 ? (
          <Muted>{t("models:sessionConfig.summaryNoMetrics")}</Muted>
        ) : (
          <>
            <Chips
              labels={lists.metrics.map(
                (metric) => metric.display_name || metric.name,
              )}
            />
            <Typography
              variant="body2"
              sx={{ color: "text.secondary", mt: 1.5 }}
            >
              {t("models:sessionConfig.summaryMetricsHint")}
            </Typography>
          </>
        )}
      </ConfigSection>
    </SessionConfigBar>
  );
}
