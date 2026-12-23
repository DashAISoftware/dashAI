import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ForwardRefExoticComponent,
  type RefAttributes,
} from "react";
import {
  Box,
  CircularProgress,
  MenuItem,
  Select,
  Slider,
  TextField,
  Typography,
} from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import FunctionsRoundedIcon from "@mui/icons-material/FunctionsRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useTranslation } from "react-i18next";
import useMetricLabel from "./useMetricLabel";
import { getDateLocale } from "../../utils/localize";
import {
  getFoldMetrics,
  getSavedStatisticalTests,
  runStatisticalTest,
  saveStatisticalTestResults,
} from "../../api/statisticalTests";
import type {
  StatisticalTestResponse,
  StatisticalTestSavePayload,
} from "../../types/statisticalTests";
import { generateSequentialName } from "../../utils/naming";
import SingleTestResultView from "./SingleTestResult";
import PerRunResultsView from "./PerRunResults";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import SegmentedControl from "../shared/SegmentedControl";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import ModelFormDialog from "./session/ModelFormDialog";
import PickRow from "./session/PickRow";
import {
  ModelIcon,
  modelTone,
  type SessionModel,
  type SessionRun,
  type SessionShape,
} from "./session/runTypes";
import { dashButtonSx } from "../../styles/dashButton";
import { iconTileSx as iconTileSxJs } from "../../styles/surfaces";

const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  tone: string,
  size?: number,
) => SxProps<Theme>;

interface PerRunEntry {
  id: number;
  name: string;
  resp: StatisticalTestResponse | null;
  error?: string;
}

const SingleTestResult =
  SingleTestResultView as unknown as ForwardRefExoticComponent<
    { result: StatisticalTestResponse } & RefAttributes<HTMLDivElement>
  >;
const PerRunResults = PerRunResultsView as unknown as ForwardRefExoticComponent<
  {
    results: PerRunEntry[];
    title?: string;
    alpha?: number;
  } & RefAttributes<HTMLDivElement>
>;

interface StatisticalTest {
  name: string;
  display_name?: string;
  metadata?: {
    name?: string;
    min_runs?: number;
    max_runs?: number;
    supports_alternative?: boolean;
    supports_correction?: boolean;
    per_run?: boolean;
    is_parametric?: boolean;
    [key: string]: unknown;
  };
}

interface TestRun extends SessionRun {
  train_metrics?: Record<string, unknown> | null;
  validation_metrics?: Record<string, unknown> | null;
}

interface RequestError {
  response?: { status?: number; data?: { detail?: unknown } };
}

interface StatisticalTestsModalProps {
  test: StatisticalTest | null;
  runs?: TestRun[];
  models?: SessionModel[];
  session?: SessionShape | null;
  open?: boolean;
  onClose: () => void;
  onSaved?: () => void;
}

const CORRECTION_METHODS = [
  { value: "holm", label: "Holm" },
  { value: "bonferroni", label: "Bonferroni" },
  { value: "benjamini_hochberg", label: "Benjamini-Hochberg" },
];

const formatCreated = (value: string | undefined, locale: string) => {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString(locale, {
    day: "numeric",
    month: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
};

const errorText = (error: unknown) => {
  if (typeof error === "string") return error;
  if (error && typeof error === "object" && "msg" in error) {
    return String((error as { msg: unknown }).msg);
  }
  return JSON.stringify(error);
};

interface RunPickRowProps {
  run: TestRun;
  model?: SessionModel;
  selected: boolean;
  disabled: boolean;
  badge: string | null;
  onToggle: () => void;
}

function RunPickRow({
  run,
  model,
  selected,
  disabled,
  badge,
  onToggle,
}: RunPickRowProps) {
  const theme = useTheme();
  const { i18n } = useTranslation();
  const tone = modelTone(theme, model);
  const created = formatCreated(run.created, getDateLocale(i18n.language));
  const facts = [model?.display_name || run.model_name, created].filter(
    Boolean,
  );

  return (
    <PickRow
      title={run.name}
      facts={facts}
      badge={badge}
      selected={selected}
      disabled={disabled}
      onToggle={onToggle}
      leading={
        <Box
          sx={
            [
              iconTileSx(theme, tone, 30),
              { "& svg": { fontSize: "16px !important" } },
            ] as SxProps<Theme>
          }
        >
          <ModelIcon iconName={model?.metadata?.icon} color={tone} />
        </Box>
      }
    />
  );
}

export default function StatisticalTestsModal({
  test,
  runs = [],
  models = [],
  session = null,
  open = false,
  onClose,
  onSaved,
}: StatisticalTestsModalProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common"]);
  const metricLabel = useMetricLabel();

  const [selectedMetric, setSelectedMetric] = useState("");
  const [selectedSplit, setSelectedSplit] = useState("validation");
  const [selectedRuns, setSelectedRuns] = useState<TestRun[]>([]);
  const [alphaLevel, setAlphaLevel] = useState(0.05);
  const [alternative, setAlternative] = useState("two-sided");
  const [correctionMethod, setCorrectionMethod] = useState("");
  const [availableMetrics, setAvailableMetrics] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [results, setResults] = useState<StatisticalTestResponse | null>(null);
  const [perRunResults, setPerRunResults] = useState<PerRunEntry[] | null>(
    null,
  );
  const [repeatedCv, setRepeatedCv] = useState<{
    nRepeats: number;
    nScores: number;
  } | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [customName, setCustomName] = useState("");
  const [nameTouched, setNameTouched] = useState(false);
  const [savedTests, setSavedTests] = useState<
    Pick<StatisticalTestSavePayload, "name" | "test_name">[]
  >([]);
  const [customDescription, setCustomDescription] = useState("");
  const resultsRef = useRef<HTMLDivElement>(null);

  const minRuns = test?.metadata?.min_runs ?? 2;
  const maxRuns = test?.metadata?.max_runs ?? Infinity;
  const supportsAlternative = test?.metadata?.supports_alternative === true;
  const supportsCorrection = test?.metadata?.supports_correction === true;
  const isPerRun = test?.metadata?.per_run === true;
  const testIdentifier = test?.name;
  const testTitle =
    test?.metadata?.name || test?.display_name || test?.name || "";
  const isParametric = test?.metadata?.is_parametric;
  const sessionId = session?.id;

  const defaultName = useMemo(
    () =>
      testTitle
        ? generateSequentialName({
            base: testTitle,
            items: savedTests
              .filter((item) => item.test_name === testIdentifier)
              .map((item) => ({ name: item.name ?? "" })),
            spaced: true,
          }).defaultName
        : "",
    [testTitle, testIdentifier, savedTests],
  );
  const nameValue = nameTouched ? customName : defaultName;
  const categoryLabel =
    isParametric === true
      ? t("models:label.parametricTests")
      : isParametric === false
        ? t("models:label.nonParametricTests")
        : t("models:label.helperTests");

  const finishedRuns = useMemo(
    () => runs.filter((run) => run.status === 3),
    [runs],
  );

  const runNames = useMemo(() => {
    const names: Record<string, string> = {};
    selectedRuns.forEach((run) => {
      names[run.id.toString()] = run.name;
    });
    return names;
  }, [selectedRuns]);

  const countValid =
    selectedRuns.length >= minRuns && selectedRuns.length <= maxRuns;
  const atMax = selectedRuns.length >= maxRuns;
  const hasResults = Boolean(results || perRunResults);

  const runsRequirementText = useMemo(() => {
    if (maxRuns === Infinity) {
      return t("models:label.selectAtLeastRuns", { count: minRuns });
    }
    if (minRuns === maxRuns) {
      return t("models:label.selectExactlyRuns", { count: minRuns });
    }
    return t("models:label.selectBetweenRuns", { min: minRuns, max: maxRuns });
  }, [minRuns, maxRuns, t]);

  useEffect(() => {
    if (open) {
      setSelectedRuns([]);
      setResults(null);
      setPerRunResults(null);
      setRepeatedCv(null);
      setSaved(false);
      setError(null);
      setCustomName("");
      setNameTouched(false);
      setCustomDescription("");
      setAlternative("two-sided");
      setCorrectionMethod("");
      setSelectedMetric("");
      setSelectedSplit("validation");
    }
  }, [open, testIdentifier]);

  useEffect(() => {
    if (!open || sessionId == null) return undefined;
    let cancelled = false;
    getSavedStatisticalTests(sessionId)
      .then((data) => {
        if (!cancelled) setSavedTests(data);
      })
      .catch(() => {
        if (!cancelled) setSavedTests([]);
      });
    return () => {
      cancelled = true;
    };
  }, [open, sessionId]);

  useEffect(() => {
    if (finishedRuns.length > 0) {
      const metricsSet = new Set<string>();
      finishedRuns.forEach((run) => {
        const metricsObj =
          selectedSplit === "train"
            ? run.train_metrics
            : run.validation_metrics;
        if (metricsObj && typeof metricsObj === "object") {
          Object.keys(metricsObj).forEach((metric) => metricsSet.add(metric));
        }
      });
      const metricsList = Array.from(metricsSet).sort();
      setAvailableMetrics(metricsList);
      if (metricsList.length > 0 && !selectedMetric) {
        setSelectedMetric(metricsList[0]);
      }
    }
  }, [selectedSplit, finishedRuns, selectedMetric]);

  useEffect(() => {
    if ((results || perRunResults) && resultsRef.current) {
      requestAnimationFrame(() => {
        resultsRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      });
    }
  }, [results, perRunResults]);

  const handleRunToggle = (run: TestRun) => {
    setSelectedRuns((prev) => {
      const isSelected = prev.some((r) => r.id === run.id);
      if (isSelected) return prev.filter((r) => r.id !== run.id);
      if (prev.length >= maxRuns) return prev;
      return [...prev, run];
    });
  };

  useEffect(() => {
    if (supportsAlternative && selectedRuns.length >= 3) {
      setAlternative("two-sided");
    }
  }, [selectedRuns.length, supportsAlternative]);

  useEffect(() => {
    if (supportsCorrection) {
      if (selectedRuns.length >= 3) {
        setCorrectionMethod((prev) => (prev ? prev : "holm"));
      } else {
        setCorrectionMethod("");
      }
    }
  }, [selectedRuns.length, supportsCorrection]);

  const buildTestParams = () => {
    const params: Record<string, unknown> = {};
    if (supportsAlternative) {
      params.alternative = selectedRuns.length >= 3 ? "two-sided" : alternative;
    }
    if (supportsCorrection && selectedRuns.length >= 3 && correctionMethod) {
      params.correction_method = correctionMethod;
    }
    return params;
  };

  const handleExecuteTest = async () => {
    if (!countValid) {
      setError(runsRequirementText);
      return;
    }
    if (!selectedMetric || !testIdentifier) {
      setError(t("models:error.selectMetric"));
      return;
    }

    setLoading(true);
    setError(null);
    setResults(null);
    setPerRunResults(null);
    setRepeatedCv(null);
    setSaved(false);
    setCustomName("");
    setNameTouched(false);
    setCustomDescription("");

    let repeated: { nRepeats: number; nScores: number } | null = null;
    const fetchScores = async (run: TestRun) => {
      const { metrics, nRepeats } = await getFoldMetrics(
        String(run.id),
        selectedSplit,
      );
      const data = metrics[selectedMetric] || [];
      if (nRepeats > 1 && !repeated) {
        repeated = { nRepeats, nScores: data.length };
      }
      return data;
    };

    try {
      const params = buildTestParams();

      if (isPerRun) {
        const perRun = await Promise.all(
          selectedRuns.map(async (run): Promise<PerRunEntry> => {
            const data = await fetchScores(run);
            try {
              const resp = await runStatisticalTest({
                test_name: testIdentifier,
                metric_name: selectedMetric,
                metric_split: selectedSplit,
                run_ids: [run.id],
                run_names: { [run.id.toString()]: run.name },
                fold_metrics: { [run.id]: data },
                alpha: alphaLevel,
                params,
              });
              return { id: run.id, name: run.name, resp };
            } catch (err) {
              const requestError = err as RequestError;
              if (requestError.response?.status !== 400) throw err;
              return {
                id: run.id,
                name: run.name,
                resp: null,
                error: requestError.response.data?.detail as string,
              };
            }
          }),
        );
        setPerRunResults(perRun);
        setRepeatedCv(repeated);
        setError(null);
        return;
      }

      const foldMetricsData: Record<string, number[]> = {};
      for (const run of selectedRuns) {
        foldMetricsData[run.id] = await fetchScores(run);
      }

      const testResponse = await runStatisticalTest({
        test_name: testIdentifier,
        metric_name: selectedMetric,
        metric_split: selectedSplit,
        run_ids: selectedRuns.map((run) => run.id),
        run_names: runNames,
        fold_metrics: foldMetricsData,
        alpha: alphaLevel,
        params,
      });

      setResults(testResponse);
      setRepeatedCv(repeated);
      setError(null);
    } catch (err) {
      console.error("Error executing statistical test:", err);
      setError(
        (err as RequestError).response?.data?.detail ||
          t("models:error.failedToExecuteTest"),
      );
      setResults(null);
      setPerRunResults(null);
    } finally {
      setLoading(false);
    }
  };

  const buildSavePayload = (): StatisticalTestSavePayload[] => {
    if (!test) return [];
    const modelSessionId = session?.id ?? null;
    const name = nameValue.trim() || defaultName || null;
    const description = customDescription.trim() || null;
    const testName = test.name;

    if (isPerRun && perRunResults) {
      return perRunResults.flatMap(({ id, name: runName, resp }) =>
        resp
          ? [
              {
                test_name: testName,
                metric_name: selectedMetric,
                metric_split: selectedSplit,
                alpha: resp.alpha,
                significant: resp.significant,
                run_ids: [id],
                run_names: { [id.toString()]: runName },
                statistic: resp.statistic ?? null,
                p_value: resp.p_value ?? null,
                interpretation: resp.interpretation ?? null,
                params: {},
                details: resp.details ?? null,
                posthoc: (resp.posthoc ?? null) as
                  Record<string, unknown>[] | null,
                model_session_id: modelSessionId,
                name,
                description,
              },
            ]
          : [],
      );
    }

    if (results) {
      return [
        {
          test_name: testName,
          metric_name: selectedMetric,
          metric_split: selectedSplit,
          alpha: results.alpha,
          significant: results.significant,
          run_ids: selectedRuns.map((run) => run.id),
          run_names: runNames,
          statistic: results.statistic ?? null,
          p_value: results.p_value ?? null,
          interpretation: results.interpretation ?? null,
          params: buildTestParams(),
          details: results.details ?? null,
          posthoc: (results.posthoc ?? null) as
            Record<string, unknown>[] | null,
          model_session_id: modelSessionId,
          name,
          description,
        },
      ];
    }

    return [];
  };

  const handleSave = async () => {
    const payload = buildSavePayload();
    if (payload.length === 0) return;

    setSaving(true);
    setError(null);
    try {
      await saveStatisticalTestResults(payload);
      setSaved(true);
      setCustomName(payload[0].name ?? "");
      setNameTouched(true);
      setSavedTests((prev) => [
        ...prev,
        ...payload.map(({ name, test_name }) => ({ name, test_name })),
      ]);
      onSaved?.();
    } catch (err) {
      console.error("Error saving statistical test:", err);
      setError(
        (err as RequestError).response?.data?.detail ||
          t("models:error.failedToSaveTest"),
      );
    } finally {
      setSaving(false);
    }
  };

  if (!test) return null;

  const accent = theme.palette.primary.main;
  const saveDisabled =
    saving || saved || (isPerRun && !perRunResults?.some(({ resp }) => resp));

  const notice =
    error != null ? (
      <Callout
        tone={theme.palette.error.main}
        Icon={ErrorOutlineRoundedIcon}
        title={errorText(error)}
      />
    ) : null;

  const saveButton = hasResults ? (
    <Box
      component="button"
      type="button"
      onClick={handleSave}
      disabled={saveDisabled}
      aria-busy={saving || undefined}
      sx={dashButtonSx(theme, "secondary")}
    >
      <Box
        component="span"
        sx={{ display: "inline-flex", alignItems: "center", gap: 1.5 }}
      >
        {saving ? (
          <CircularProgress size={14} sx={{ color: "inherit" }} />
        ) : saved ? (
          <CheckRoundedIcon sx={{ fontSize: 17, color: "success.main" }} />
        ) : null}
        {saved ? t("models:label.resultSaved") : t("models:label.saveResult")}
      </Box>
    </Box>
  ) : null;

  return (
    <ModelFormDialog
      open={open}
      onClose={onClose}
      busy={loading}
      title={testTitle}
      subtitle={categoryLabel}
      context={session?.name}
      icon={<FunctionsRoundedIcon />}
      tone={accent}
      notice={notice}
      secondaryAction={saveButton}
      primaryLabel={
        loading ? (
          <LoadingText>{t("common:executing")}</LoadingText>
        ) : (
          t("common:execute")
        )
      }
      onPrimary={handleExecuteTest}
      primaryDisabled={!countValid || !selectedMetric}
      primaryTooltip={countValid ? "" : runsRequirementText}
    >
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", sm: "repeat(2, minmax(0, 1fr))" },
          gap: 3,
        }}
      >
        <FormSchemaFieldCard label={t("common:metric")}>
          <Select
            size="small"
            fullWidth
            value={selectedMetric}
            onChange={(event) => setSelectedMetric(event.target.value)}
            disabled={availableMetrics.length === 0}
            inputProps={{ "aria-label": t("common:metric") }}
          >
            {availableMetrics.map((metric) => (
              <MenuItem
                key={metric}
                value={metric}
                sx={{ fontSize: "subtitle2.fontSize" }}
              >
                {metricLabel(metric)}
              </MenuItem>
            ))}
          </Select>
        </FormSchemaFieldCard>
        <FormSchemaFieldCard label={t("common:split")}>
          <SegmentedControl
            ariaLabel={t("common:split")}
            value={selectedSplit}
            onChange={setSelectedSplit}
            options={[
              { value: "train", label: t("common:train") },
              { value: "validation", label: t("common:validation") },
            ]}
          />
        </FormSchemaFieldCard>
      </Box>

      <FormSchemaFieldCard
        label={t("models:label.modelsToCompare")}
        description={finishedRuns.length > 0 ? runsRequirementText : undefined}
        headerRight={
          <Typography
            component="p"
            variant="code"
            sx={{
              fontWeight: 600,
              color: countValid ? "success.main" : "text.secondary",
            }}
          >
            {t("models:label.runsSelected", { count: selectedRuns.length })}
          </Typography>
        }
      >
        {finishedRuns.length === 0 ? (
          <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
            {t("models:label.noFinishedRuns")}
          </Typography>
        ) : (
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "1fr",
                sm: "repeat(2, minmax(0, 1fr))",
              },
              gap: 2,
            }}
          >
            {finishedRuns.map((run) => {
              const selIdx = selectedRuns.findIndex((r) => r.id === run.id);
              const isSelected = selIdx >= 0;
              const badge =
                supportsAlternative && selIdx === 0
                  ? t("models:label.model1")
                  : supportsAlternative && selIdx === 1
                    ? t("models:label.model2")
                    : null;
              return (
                <RunPickRow
                  key={run.id}
                  run={run}
                  model={models.find((item) => item.name === run.model_name)}
                  selected={isSelected}
                  disabled={!isSelected && atMax}
                  badge={badge}
                  onToggle={() => handleRunToggle(run)}
                />
              );
            })}
          </Box>
        )}
      </FormSchemaFieldCard>

      <FormSchemaFieldCard
        label={`${t("models:label.significanceLevel")} (α)`}
        headerRight={
          <Typography
            component="p"
            variant="code"
            sx={{
              fontWeight: 700,
              color: "primary.main",
            }}
          >
            {alphaLevel.toFixed(2)}
          </Typography>
        }
      >
        <Box sx={{ px: 1.5 }}>
          <Slider
            value={alphaLevel}
            onChange={(_event, newValue) =>
              setAlphaLevel(Array.isArray(newValue) ? newValue[0] : newValue)
            }
            min={0.01}
            max={0.2}
            step={0.01}
            marks={[
              { value: 0.01, label: "0.01" },
              { value: 0.1, label: "0.1" },
              { value: 0.2, label: "0.2" },
            ]}
            valueLabelDisplay="off"
            disabled={loading}
            size="small"
            slotProps={{
              input: {
                "aria-label": t("models:label.significanceLevel"),
              },
            }}
            sx={{
              "& .MuiSlider-markLabel": {
                fontSize: "code.fontSize",
                fontFamily: "fontFamilyMono",
                color: "text.secondary",
              },
            }}
          />
        </Box>
      </FormSchemaFieldCard>

      {(supportsAlternative || supportsCorrection) && (
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: {
              xs: "1fr",
              sm:
                supportsAlternative && supportsCorrection
                  ? "repeat(2, minmax(0, 1fr))"
                  : "1fr",
            },
            gap: 3,
          }}
        >
          {supportsAlternative && (
            <FormSchemaFieldCard
              label={t("models:label.alternativeHypothesis")}
            >
              <Select
                size="small"
                fullWidth
                value={alternative}
                onChange={(event) => setAlternative(event.target.value)}
                disabled={selectedRuns.length >= 3}
                inputProps={{
                  "aria-label": t("models:label.alternativeHypothesis"),
                }}
              >
                <MenuItem
                  value="two-sided"
                  sx={{ fontSize: "subtitle2.fontSize" }}
                >
                  {t("models:label.twoSided")}
                </MenuItem>
                <MenuItem
                  value="greater"
                  sx={{ fontSize: "subtitle2.fontSize" }}
                >
                  {t("models:label.greater")}
                </MenuItem>
                <MenuItem value="less" sx={{ fontSize: "subtitle2.fontSize" }}>
                  {t("models:label.less")}
                </MenuItem>
              </Select>
              {selectedRuns.length === 2 && (
                <Box
                  sx={{
                    mt: 2,
                    display: "grid",
                    gridTemplateColumns: "auto minmax(0, 1fr)",
                    columnGap: 2,
                    rowGap: 0.5,
                    fontSize: "body2.fontSize",
                    color: "text.secondary",
                  }}
                >
                  <span>{t("models:label.model1")}</span>
                  <Box
                    component="strong"
                    sx={{ color: "text.primary", overflowWrap: "anywhere" }}
                  >
                    {selectedRuns[0].name}
                  </Box>
                  <span>{t("models:label.model2")}</span>
                  <Box
                    component="strong"
                    sx={{ color: "text.primary", overflowWrap: "anywhere" }}
                  >
                    {selectedRuns[1].name}
                  </Box>
                </Box>
              )}
            </FormSchemaFieldCard>
          )}

          {supportsCorrection && (
            <FormSchemaFieldCard
              label={t("models:label.correctionMethod")}
              description={
                selectedRuns.length < 3
                  ? t("models:label.correctionNeedsThree")
                  : undefined
              }
            >
              <Select
                size="small"
                fullWidth
                displayEmpty
                value={correctionMethod}
                onChange={(event) => setCorrectionMethod(event.target.value)}
                disabled={selectedRuns.length < 3}
                inputProps={{
                  "aria-label": t("models:label.correctionMethod"),
                }}
              >
                {CORRECTION_METHODS.map((method) => (
                  <MenuItem
                    key={method.value}
                    value={method.value}
                    sx={{ fontSize: "subtitle2.fontSize" }}
                  >
                    {method.label}
                  </MenuItem>
                ))}
              </Select>
            </FormSchemaFieldCard>
          )}
        </Box>
      )}

      {!isPerRun && results && (
        <SingleTestResult ref={resultsRef} result={results} />
      )}

      {isPerRun && perRunResults && (
        <PerRunResults
          ref={resultsRef}
          results={perRunResults}
          title={testTitle}
          alpha={alphaLevel}
        />
      )}

      {repeatedCv && hasResults && (
        <Callout
          tone={theme.palette.warning.main}
          Icon={WarningAmberRoundedIcon}
          title={t("models:message.repeatedCvIndependenceWarning", {
            repeats: repeatedCv.nRepeats,
            scores: repeatedCv.nScores,
          })}
        />
      )}

      {hasResults && (
        <Box>
          <Typography
            variant="body2"
            component="h3"
            sx={{
              fontWeight: 700,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "text.secondary",
              mb: 2,
            }}
          >
            {t("models:label.saveDetails")}
          </Typography>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "1fr",
                sm: "minmax(0, 1fr) minmax(0, 1.4fr)",
              },
              gap: 3,
            }}
          >
            <FormSchemaFieldCard
              label={t("models:label.testName")}
              description={t("models:label.testNameHelp")}
              headerRight={
                <Typography
                  component="p"
                  variant="code"
                  sx={{
                    color: "text.secondary",
                  }}
                >
                  {nameValue.length}/100
                </Typography>
              }
            >
              <TextField
                value={nameValue}
                onChange={(event) => {
                  setCustomName(event.target.value);
                  setNameTouched(true);
                }}
                placeholder={defaultName || testTitle}
                size="small"
                fullWidth
                disabled={saved}
                slotProps={{
                  htmlInput: {
                    maxLength: 100,
                    "aria-label": t("models:label.testName"),
                  },
                }}
              />
            </FormSchemaFieldCard>
            <FormSchemaFieldCard
              label={t("models:label.testDescription")}
              headerRight={
                <Typography
                  component="p"
                  variant="code"
                  sx={{
                    color: "text.secondary",
                  }}
                >
                  {customDescription.length}/500
                </Typography>
              }
            >
              <TextField
                value={customDescription}
                onChange={(event) => setCustomDescription(event.target.value)}
                size="small"
                fullWidth
                multiline
                minRows={2}
                disabled={saved}
                slotProps={{
                  htmlInput: {
                    maxLength: 500,
                    "aria-label": t("models:label.testDescription"),
                  },
                }}
              />
            </FormSchemaFieldCard>
          </Box>
        </Box>
      )}
    </ModelFormDialog>
  );
}
