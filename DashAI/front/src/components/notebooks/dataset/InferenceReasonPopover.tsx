import { useId, useState, type MouseEvent } from "react";
import { Box, IconButton, Popover, Typography } from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { getColumnTypeLabel as getColumnTypeLabelJs } from "../../../utils/typesLists";
import { getColorByColumnType as getColorByColumnTypeJs } from "../../../utils";
import cellText, { type CategoryLabel } from "../../../utils/cellText";
import { floatingPanelSx as floatingPanelSxJs } from "../../../styles/surfaces";
import KindPill from "../../documents/KindPill";
import { SpecCell } from "../../shared/SpecSheet";
import { TagChip } from "../../shared/TagChip";
import SubtitleMark from "../../shared/logo/SubtitleMark";

export interface InferenceReason {
  rule?: string;
  final_type: string;
  inferred_base_type?: string;
  is_categorical?: boolean;
  unique_count?: number;
  total_count?: number;
  unique_ratio?: number;
  thresholds?: { max_unique_ratio?: number } | null;
  string_length?: { mean?: number; std?: number } | null;
  sample_values?: unknown[];
}

interface InferenceReasonPopoverProps {
  columnName: string;
  reason?: InferenceReason | null;
  label?: CategoryLabel;
}

const getColumnTypeLabel = getColumnTypeLabelJs as unknown as (
  type: string,
  t: TFunction,
) => string;
const getColorByColumnType = getColorByColumnTypeJs as unknown as (
  type: string,
  theme: Theme,
) => string;
const floatingPanelSx = floatingPanelSxJs as unknown as (
  theme: Theme,
) => Record<string, unknown>;

const BASE_COLUMN_TYPES: Record<string, string> = {
  boolean: "Boolean",
  float: "Float",
  float_comma: "Float",
  integer: "Integer",
  string: "Text",
};

const RULE_DESCRIPTIONS: Record<string, string> = {
  boolean_always_categorical: "datasets:inferenceReason.rule.boolean",
  date_type_excluded: "datasets:inferenceReason.rule.dateExcluded",
  date_detected_mapped_to_text:
    "datasets:inferenceReason.rule.dateMappedToText",
  string_looks_like_date: "datasets:inferenceReason.rule.stringLooksLikeDate",
  too_many_unique_values: "datasets:inferenceReason.rule.tooManyUnique",
  unique_ratio_above_threshold:
    "datasets:inferenceReason.rule.uniqueRatioAbove",
  string_too_long: "datasets:inferenceReason.rule.stringTooLong",
  string_high_length_variance:
    "datasets:inferenceReason.rule.stringHighVariance",
  integer_all_unique: "datasets:inferenceReason.rule.integerAllUnique",
  integer_sequential_range:
    "datasets:inferenceReason.rule.integerSequentialRange",
  integer_dense_small_range:
    "datasets:inferenceReason.rule.integerDenseSmallRange",
  integer_wide_range_few_values:
    "datasets:inferenceReason.rule.integerWideRangeFewValues",
  float_has_decimals: "datasets:inferenceReason.rule.floatHasDecimals",
  low_cardinality: "datasets:inferenceReason.rule.lowCardinality",
  ml_classifier_categorical:
    "datasets:inferenceReason.rule.mlClassifierCategorical",
  ml_classifier_not_categorical:
    "datasets:inferenceReason.rule.mlClassifierNotCategorical",
  empty_column: "datasets:inferenceReason.rule.emptyColumn",
  unsupported_base_type: "datasets:inferenceReason.rule.unsupportedBaseType",
  unknown: "datasets:inferenceReason.rule.unknown",
};

const SKIP_THRESHOLD_RULES = new Set([
  "date_type_excluded",
  "date_detected_mapped_to_text",
  "string_looks_like_date",
  "empty_column",
  "unsupported_base_type",
  "float_has_decimals",
]);

const sampleText = (value: unknown, finalType: string) => {
  const number = Number(value);
  return finalType === "Float" && number % 1 ? cellText(number) : String(value);
};

export default function InferenceReasonPopover({
  columnName,
  reason,
  label,
}: InferenceReasonPopoverProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const titleId = useId();
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);

  if (!reason) return null;

  const ruleKey =
    RULE_DESCRIPTIONS[reason.rule ?? "unknown"] || RULE_DESCRIPTIONS.unknown;
  const ratioPct = ((reason.unique_ratio ?? 0) * 100).toFixed(2);
  const maxRatio = reason.thresholds?.max_unique_ratio;
  const showThreshold =
    !SKIP_THRESHOLD_RULES.has(reason.rule ?? "") && maxRatio != null;
  const tone = getColorByColumnType(reason.final_type, theme);
  const samples = reason.sample_values ?? [];
  const baseColumnType = BASE_COLUMN_TYPES[reason.inferred_base_type ?? ""];

  const cells = [
    {
      key: "base",
      label: t("datasets:inferenceReason.baseTypeLabel"),
      value: baseColumnType
        ? getColumnTypeLabel(baseColumnType, t)
        : (reason.inferred_base_type ?? ""),
      mono: !baseColumnType,
    },
    {
      key: "unique",
      label: t("datasets:inferenceReason.uniqueValues"),
      value: t("datasets:inferenceReason.uniqueOfRows", {
        unique: reason.unique_count,
        total: reason.total_count,
      }),
    },
    {
      key: "ratio",
      label: t("datasets:inferenceReason.uniqueRatioLabel"),
      value: `${ratioPct} %`,
      mono: true,
    },
    ...(showThreshold
      ? [
          {
            key: "threshold",
            label: t("datasets:inferenceReason.thresholdLabel"),
            value: `≤ ${(maxRatio * 100).toFixed(1)} %`,
            mono: true,
          },
        ]
      : []),
    ...(reason.string_length
      ? [
          {
            key: "length",
            label: t("datasets:inferenceReason.textLengthLabel"),
            value: t("datasets:inferenceReason.textLengthValue", {
              mean: reason.string_length.mean,
              std: reason.string_length.std,
            }),
          },
        ]
      : []),
  ];

  return (
    <>
      <IconButton
        size="small"
        onClick={(event: MouseEvent<HTMLElement>) => {
          event.stopPropagation();
          setAnchorEl(event.currentTarget);
        }}
        sx={{ p: 1, ml: 1 }}
        aria-label={t("datasets:inferenceReason.openExplanation")}
        aria-haspopup="dialog"
        aria-expanded={Boolean(anchorEl)}
      >
        <InfoOutlinedIcon sx={{ fontSize: "0.95rem" }} />
      </IconButton>
      <Popover
        open={Boolean(anchorEl)}
        anchorEl={anchorEl}
        onClose={() => setAnchorEl(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "left" }}
        slotProps={{
          paper: {
            role: "dialog",
            "aria-labelledby": titleId,
            sx: {
              ...floatingPanelSx(theme),
              mt: 1,
              width: 380,
              maxWidth: "calc(100vw - 32px)",
              overflow: "hidden",
            },
          },
        }}
      >
        <Box sx={{ px: 4, pt: 3.5, pb: 3 }}>
          <Typography
            variant="subtitle1"
            id={titleId}
            component="h2"
            sx={{ fontWeight: 700, lineHeight: 1.35 }}
          >
            {t("datasets:inferenceReason.title", { column: columnName })}
          </Typography>
          <Box sx={{ mt: 2 }}>
            <KindPill
              label={getColumnTypeLabel(reason.final_type, t)}
              color={tone}
              selected
            />
          </Box>
          <Typography
            variant="subtitle2"
            sx={{ mt: 2, lineHeight: 1.5, color: "text.primary" }}
          >
            {t(ruleKey, { baseType: reason.inferred_base_type })}
          </Typography>
        </Box>

        <Typography
          variant="sectionLabel"
          component="h3"
          sx={{ display: "block", px: 4, pb: 1, color: "text.secondary" }}
        >
          <SubtitleMark inline />
          {t("datasets:inferenceReason.stats")}
        </Typography>
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          }}
        >
          {cells.map(({ key, ...cell }) => (
            <SpecCell key={key} {...cell} />
          ))}
        </Box>

        {samples.length > 0 && (
          <Box
            sx={{
              px: 4,
              pt: 2.5,
              pb: 3,
              borderTop: `1px solid ${theme.palette.divider}`,
            }}
          >
            <Typography
              variant="sectionLabel"
              component="h3"
              sx={{ display: "block", color: "text.secondary" }}
            >
              <SubtitleMark inline />
              {t("datasets:inferenceReason.sampleValues")}
            </Typography>
            <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1, mt: 1.5 }}>
              {samples.map((value, index) => (
                <TagChip
                  key={index}
                  label={
                    label ? label(value) : sampleText(value, reason.final_type)
                  }
                />
              ))}
            </Box>
          </Box>
        )}

        <Typography
          variant="body2"
          sx={{
            px: 4,
            py: 2.5,
            color: "text.secondary",
            bgcolor: "background.box",
            borderTop: `1px solid ${theme.palette.divider}`,
          }}
        >
          {t("datasets:inferenceReason.canChangeHint")}
        </Typography>
      </Popover>
    </>
  );
}
