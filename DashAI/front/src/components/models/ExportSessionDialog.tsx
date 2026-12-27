import { useEffect, useState } from "react";
import { Box, ButtonBase, CircularProgress, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import IosShareRoundedIcon from "@mui/icons-material/IosShareRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import {
  exportModelSession,
  getSessionExportPreview,
} from "../../api/modelSession";
import type { IExportPreview } from "../../types/modelSession";
import { getApiErrorMessageAsync as getApiErrorMessageAsyncJs } from "../../utils/apiError";
import { triggerDownload as triggerDownloadJs } from "../../utils/downloadArtifact";
import {
  formatBytes as formatBytesJs,
  sessionFilename as sessionFilenameJs,
} from "../../utils/sessionFile";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import ModelFormDialog from "./session/ModelFormDialog";
import PickRow from "./session/PickRow";
import useMetricLabel from "./useMetricLabel";

const getApiErrorMessageAsync = getApiErrorMessageAsyncJs as unknown as (
  error: unknown,
  fallback?: string,
) => Promise<string>;
const triggerDownload = triggerDownloadJs as unknown as (
  blob: Blob,
  filename: string,
) => void;
const formatBytes = formatBytesJs as unknown as (bytes: number) => string;
const sessionFilename = sessionFilenameJs as unknown as (
  name: string,
) => string;

interface ExportSessionDialogProps {
  open: boolean;
  sessionId: number | string | null;
  onClose: () => void;
}

export default function ExportSessionDialog({
  open,
  sessionId,
  onClose,
}: ExportSessionDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const metricLabel = useMetricLabel();
  const [preview, setPreview] = useState<IExportPreview | null>(null);
  const [selected, setSelected] = useState<number[]>([]);
  const [includeModels, setIncludeModels] = useState(true);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    if (!open || sessionId == null) return undefined;
    let cancelled = false;
    setPreview(null);
    setIncludeModels(true);
    getSessionExportPreview(Number(sessionId))
      .then((data) => {
        if (cancelled) return;
        setPreview(data);
        setSelected(
          data.runs.filter((run) => !run.in_progress).map((run) => run.id),
        );
      })
      .catch(() => {
        if (cancelled) return;
        enqueueSnackbar(t("models:error.loadExportPreview"), {
          variant: "error",
        });
        onClose();
      });
    return () => {
      cancelled = true;
    };
  }, [open, sessionId]);

  const selectableIds = (preview?.runs ?? [])
    .filter((run) => !run.in_progress)
    .map((run) => run.id);

  const toggle = (id: number) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );

  const handleExport = async () => {
    if (!preview || sessionId == null) return;
    setExporting(true);
    try {
      const blob = await exportModelSession(
        Number(sessionId),
        selected,
        includeModels,
      );
      triggerDownload(blob, sessionFilename(preview.session_name));
      onClose();
    } catch (error) {
      const reason = await getApiErrorMessageAsync(error);
      const message = t("models:error.exportSession");
      enqueueSnackbar(reason ? `${message}: ${reason}` : message, {
        variant: "error",
      });
    } finally {
      setExporting(false);
    }
  };

  const size = preview
    ? includeModels
      ? preview.size_bytes.with_models
      : preview.size_bytes.recipe_only
    : 0;

  const linkSx = {
    fontSize: "body2.fontSize",
    fontWeight: 600,
    color: "primary.main",
    borderRadius: "4px",
    px: 0.5,
    "&:hover": { textDecoration: "underline" },
    "&.Mui-focusVisible": {
      outline: `2px solid ${theme.palette.primary.main}`,
    },
  };

  return (
    <ModelFormDialog
      open={open}
      onClose={onClose}
      busy={exporting}
      maxWidth="sm"
      minHeight={0}
      title={t("models:label.exportSessionTitle", {
        name: preview?.session_name ?? "",
      })}
      subtitle={
        preview
          ? t("models:label.runsSelected", { count: selected.length })
          : undefined
      }
      icon={<IosShareRoundedIcon />}
      tone={theme.palette.primary.main}
      primaryLabel={t("common:export")}
      onPrimary={handleExport}
      primaryDisabled={!preview || selected.length === 0}
    >
      {!preview ? (
        <Box
          sx={{
            py: 6,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 2,
            color: "text.secondary",
          }}
        >
          <CircularProgress size={20} />
          <Typography variant="subtitle2">
            <LoadingText>{t("common:loading")}</LoadingText>
          </Typography>
        </Box>
      ) : (
        <>
          <FormSchemaFieldCard
            label={t("models:session.runs")}
            headerRight={
              <Box sx={{ display: "flex", gap: 1.5 }}>
                <ButtonBase
                  onClick={() => setSelected(selectableIds)}
                  sx={linkSx}
                >
                  {t("models:button.selectAll")}
                </ButtonBase>
                <ButtonBase onClick={() => setSelected([])} sx={linkSx}>
                  {t("models:button.selectNone")}
                </ButtonBase>
              </Box>
            }
          >
            <Box
              sx={{
                display: "flex",
                flexDirection: "column",
                gap: 1.5,
                maxHeight: 300,
                overflowY: "auto",
                mx: -1,
                px: 1,
              }}
            >
              {preview.runs.map((run) => {
                const asRecipe = !run.with_model || !includeModels;
                const detail = run.in_progress
                  ? t("models:label.waitUntilFinished")
                  : asRecipe
                    ? t("models:label.recipeOnly")
                    : run.goal_metric_value != null
                      ? `${metricLabel(run.goal_metric)} ${run.goal_metric_value.toFixed(3)}`
                      : null;
                return (
                  <PickRow
                    key={run.id}
                    title={run.name}
                    facts={detail ? [detail] : []}
                    selected={selected.includes(run.id)}
                    disabled={run.in_progress}
                    onToggle={() => toggle(run.id)}
                  />
                );
              })}
            </Box>
          </FormSchemaFieldCard>

          <PickRow
            title={t("models:label.includeTrainedModels")}
            description={t("models:label.includeTrainedModelsHelp")}
            selected={includeModels}
            onToggle={() => setIncludeModels((prev) => !prev)}
          />

          <Callout
            tone={theme.palette.info.main}
            Icon={InfoOutlinedIcon}
            title={t("models:label.approxSize", { size: formatBytes(size) })}
          >
            <Typography
              variant="subtitle2"
              sx={{ mt: 0.5, color: "text.secondary" }}
            >
              {t("models:label.includesDataset", {
                name: preview.dataset_name,
              })}
            </Typography>
          </Callout>
        </>
      )}
    </ModelFormDialog>
  );
}
