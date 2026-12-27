import { Box, ButtonBase, Stack, Tooltip, Typography } from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { SPLIT_ROLES as SPLIT_ROLES_JS } from "../../../utils/splitPreview";
import LoadingText from "../../shared/LoadingText";

const SPLIT_ROLES = SPLIT_ROLES_JS as {
  TRAIN: string;
  VALIDATION: string;
  TEST: string;
  UNUSED: string;
};

interface PreviewSegment {
  role: string;
  fraction: number;
}

interface PreviewRow {
  key: string;
  label: string;
  label_values?: Record<string, unknown>;
  ellipsis?: boolean;
  hidden_count?: number;
  segments: PreviewSegment[];
}

interface LegendEntry {
  role: string;
  key?: string;
  text?: string;
  values?: Record<string, unknown>;
}

export interface SplitPreviewData {
  rows: PreviewRow[];
  notes: { key: string; values?: Record<string, unknown> }[];
  shares: Record<string, number>;
  legend?: LegendEntry[];
}

interface SplitPreviewProps {
  preview?: SplitPreviewData | null;
  loading?: boolean;
  failure?: { reason?: string | null; invalid?: boolean } | null;
  onRetry?: () => void;
  description?: string | null;
  splitterDescription?: string | null;
}

const LEGEND_ORDER = [
  SPLIT_ROLES.TRAIN,
  SPLIT_ROLES.VALIDATION,
  SPLIT_ROLES.TEST,
  SPLIT_ROLES.UNUSED,
];

export const roleColors = (theme: Theme): Record<string, string> => {
  const [green, , orange] =
    (theme.palette as unknown as { chart?: { palette?: string[] } }).chart
      ?.palette ?? [];
  return {
    [SPLIT_ROLES.TRAIN]: theme.palette.primary.main,
    [SPLIT_ROLES.VALIDATION]: orange ?? theme.palette.warning.main,
    [SPLIT_ROLES.TEST]: green ?? theme.palette.success.main,
    [SPLIT_ROLES.UNUSED]: theme.palette.action.disabledBackground,
  };
};

const asPercent = (fraction?: number) => Math.round((fraction ?? 0) * 100);

const captionSx = {
  fontSize: "body2.fontSize",
  lineHeight: 1.45,
  color: "text.secondary",
};

const LABEL_WIDTH = 64;

function SplitPreview({
  preview,
  loading,
  failure,
  onRetry,
  description,
  splitterDescription,
}: SplitPreviewProps) {
  const theme = useTheme();
  const { t } = useTranslation(["experiments", "common"]);

  const explainers = [description, splitterDescription].filter(
    (text): text is string => Boolean(text),
  );

  const colors = roleColors(theme);

  const roleLabel = (role: string) =>
    role === SPLIT_ROLES.UNUSED
      ? t("experiments:splitPreview.unused")
      : t(`common:${role}`);

  const explainerBlock = explainers.length > 0 && (
    <Stack spacing={1.5}>
      {explainers.map((explainer) => (
        <Typography variant="body2" key={explainer} sx={captionSx}>
          {explainer}
        </Typography>
      ))}
    </Stack>
  );

  if (!preview) {
    return (
      <Stack spacing={2}>
        {explainerBlock}
        <Typography variant="body2" sx={captionSx}>
          {loading ? (
            <LoadingText>{t("experiments:splitPreview.loading")}</LoadingText>
          ) : failure?.invalid ? (
            t("experiments:splitPreview.invalid")
          ) : failure ? (
            t("experiments:splitPreview.failed", {
              reason: failure.reason,
            })
          ) : (
            t("experiments:splitPreview.unavailable")
          )}
        </Typography>
        {!loading && failure && !failure.invalid && onRetry && (
          <Box>
            <ButtonBase
              onClick={onRetry}
              sx={{
                fontSize: "subtitle2.fontSize",
                fontWeight: 600,
                color: "primary.main",
                borderRadius: "6px",
                px: 1,
                py: 0.5,
                ml: -1,
                "&.Mui-focusVisible": {
                  outline: `2px solid ${theme.palette.primary.main}`,
                },
              }}
            >
              {t("experiments:splitPreview.retry")}
            </ButtonBase>
          </Box>
        )}
      </Stack>
    );
  }

  const { rows, notes, shares } = preview;
  const legend =
    preview.legend ??
    LEGEND_ORDER.filter((role) => (shares[role] ?? 0) > 0.0001).map(
      (role): LegendEntry => ({
        role,
        text: `${roleLabel(role)} ${asPercent(shares[role])}%`,
      }),
    );
  const legendText = (entry: LegendEntry) =>
    entry.text ??
    t(`experiments:splitPreview.legend.${entry.key}`, {
      ...entry.values,
      role: roleLabel(entry.role),
    });

  return (
    <Stack spacing={3}>
      {explainerBlock}

      {rows.length > 0 && (
        <Box
          sx={{
            display: "grid",
            gap: 1,
            p: 2.5,
            borderRadius: `${theme.layout.radius.control + 2}px`,
            border: `1px solid ${theme.palette.ui.border}`,
            bgcolor: "background.box",
          }}
        >
          {rows.map((row) =>
            row.ellipsis ? (
              <Box
                key={row.key}
                sx={{ display: "flex", alignItems: "center", gap: 2 }}
              >
                <Box sx={{ width: LABEL_WIDTH, flexShrink: 0 }} />
                <Typography
                  variant="body2"
                  sx={{ ...captionSx, lineHeight: 1 }}
                >
                  {t(`experiments:splitPreview.${row.label}`, {
                    hidden: row.hidden_count,
                  })}
                </Typography>
              </Box>
            ) : (
              <Box
                key={row.key}
                sx={{ display: "flex", alignItems: "center", gap: 2 }}
              >
                <Typography
                  component="p"
                  variant="code"
                  noWrap
                  sx={{
                    width: LABEL_WIDTH,
                    flexShrink: 0,
                    color: "text.secondary",
                  }}
                >
                  {t(`experiments:splitPreview.${row.label}`, row.label_values)}
                </Typography>
                <Box
                  sx={{
                    display: "flex",
                    flex: 1,
                    height: 12,
                    borderRadius: "3px",
                    overflow: "hidden",
                    backgroundColor: colors[SPLIT_ROLES.UNUSED],
                  }}
                >
                  {row.segments.map((piece, index) => (
                    <Tooltip
                      key={`${row.key}-${index}`}
                      title={`${roleLabel(piece.role)} ${asPercent(
                        piece.fraction,
                      )}%`}
                      arrow
                    >
                      <Box
                        sx={{
                          width: `${piece.fraction * 100}%`,
                          minWidth: 2,
                          backgroundColor: colors[piece.role],
                          borderRight:
                            index < row.segments.length - 1
                              ? `1px solid ${theme.palette.background.paper}`
                              : "none",
                        }}
                      />
                    </Tooltip>
                  ))}
                </Box>
              </Box>
            ),
          )}
        </Box>
      )}

      {legend.length > 0 && (
        <Box
          component="ul"
          sx={{
            listStyle: "none",
            m: 0,
            p: 0,
            display: "flex",
            flexWrap: "wrap",
            columnGap: 3,
            rowGap: 1,
          }}
        >
          {legend.map((entry) => (
            <Box
              component="li"
              key={entry.role}
              sx={{ display: "flex", alignItems: "center", gap: 1.25 }}
            >
              <Box
                sx={{
                  width: 8,
                  height: 8,
                  borderRadius: "2px",
                  backgroundColor: colors[entry.role],
                }}
              />
              <Typography
                component="p"
                variant="code"
                sx={{
                  color: "text.secondary",
                }}
              >
                {legendText(entry)}
              </Typography>
            </Box>
          ))}
        </Box>
      )}

      {notes.length > 0 && (
        <Stack spacing={0.75}>
          {notes.map((note) => (
            <Typography variant="body2" key={note.key} sx={{ ...captionSx }}>
              {t(`experiments:splitPreview.notes.${note.key}`, note.values)}
            </Typography>
          ))}
        </Stack>
      )}
    </Stack>
  );
}

export default SplitPreview;
