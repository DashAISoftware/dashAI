import { useCallback, useEffect, useRef, useState } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import { useTranslation } from "react-i18next";
import {
  getLoadedModels,
  unloadModel,
  type LoadedModel,
} from "../../api/loadedModels";
import { getDateLocale } from "../../utils/localize";
import { formatBytes as formatBytesJs } from "./formatBytes";
import PanelSection from "./PanelSection";
import LoadingText from "../shared/LoadingText";
import DashButton from "../shared/DashButton";
import { TagChip } from "../shared/TagChip";

const formatBytes = formatBytesJs as unknown as (
  bytes: number | null | undefined,
) => string;

function formatLastUsed(value: string, locale: string) {
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`;
  return new Date(iso).toLocaleTimeString(locale);
}

function formatParamValue(value: unknown) {
  return typeof value === "string" ? value : JSON.stringify(value);
}

interface LoadedModelsSectionProps {
  tick: unknown;
}

export default function LoadedModelsSection({
  tick,
}: LoadedModelsSectionProps) {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["common"]);
  const dateLocale = getDateLocale(i18n.language);
  const [models, setModels] = useState<LoadedModel[]>([]);
  const [pendingIds, setPendingIds] = useState<number[]>([]);
  const [error, setError] = useState(false);
  const inFlight = useRef(false);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const refresh = useCallback(async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    try {
      const list = await getLoadedModels();
      if (!mounted.current) return;
      setModels(list);
      setPendingIds((prev) =>
        prev.filter((id) => list.some((model) => model.id === id)),
      );
    } catch (fetchError) {
      console.error("Failed to fetch loaded models:", fetchError);
    } finally {
      inFlight.current = false;
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [tick, refresh]);

  const handleUnload = async (id: number) => {
    setError(false);
    setPendingIds((prev) => [...prev, id]);
    try {
      await unloadModel(id);
    } catch (unloadError) {
      const status = (unloadError as { response?: { status?: number } })
        ?.response?.status;
      setPendingIds((prev) => prev.filter((pending) => pending !== id));
      if (status !== 404) {
        console.error("Failed to unload model:", unloadError);
        if (mounted.current) setError(true);
      }
    }
    inFlight.current = false;
    refresh();
  };

  return (
    <PanelSection title={t("common:hardwareMonitor.loadedModels.title")}>
      {models.length === 0 && (
        <Typography
          variant="subtitle2"
          sx={{ py: 1.5, color: "text.secondary" }}
        >
          {t("common:hardwareMonitor.loadedModels.empty")}
        </Typography>
      )}
      {models.map((model, index) => {
        const pending = model.unload_requested || pendingIds.includes(model.id);
        const params = Object.entries(model.load_params || {});
        const memory = [
          model.ram_bytes != null && `~${formatBytes(model.ram_bytes)} RAM`,
          model.gpu_bytes != null && `~${formatBytes(model.gpu_bytes)} GPU`,
        ]
          .filter(Boolean)
          .join(", ");
        return (
          <Box
            key={model.id}
            sx={{
              display: "flex",
              alignItems: "flex-start",
              gap: 3,
              py: 2,
              borderTop:
                index > 0 ? `1px dashed ${theme.palette.divider}` : "none",
            }}
          >
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 1.5,
                }}
              >
                <Typography
                  variant="subtitle2"
                  noWrap
                  title={model.label}
                  sx={{ minWidth: 0, fontWeight: 600 }}
                >
                  {model.label}
                </Typography>
                <TagChip label={model.slot} />
                {model.in_use && (
                  <Box
                    component="span"
                    sx={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 1.25,
                      fontSize: "body2.fontSize",
                      fontWeight: 600,
                      color: "primary.main",
                    }}
                  >
                    {t("common:hardwareMonitor.loadedModels.inUse")}
                  </Box>
                )}
              </Box>
              <Box
                component="dl"
                sx={{
                  m: 0,
                  mt: 1,
                  display: "grid",
                  gridTemplateColumns: "auto 1fr",
                  columnGap: 2,
                  rowGap: 0.25,
                  fontSize: "body2.fontSize",
                }}
              >
                {params.map(([key, value]) => (
                  <Box key={key} sx={{ display: "contents" }}>
                    <Box
                      component="dt"
                      sx={{ color: "text.secondary", whiteSpace: "nowrap" }}
                    >
                      {t(`common:hardwareMonitor.loadedModels.params.${key}`, {
                        defaultValue: key,
                      })}
                    </Box>
                    <Box
                      component="dd"
                      sx={{
                        m: 0,
                        fontFamily: "fontFamilyMono",
                        color: "text.primary",
                        overflowWrap: "anywhere",
                      }}
                    >
                      {formatParamValue(value)}
                    </Box>
                  </Box>
                ))}
              </Box>
              <Typography
                component="p"
                variant="code"
                sx={{
                  mt: 0.75,
                  color: "text.secondary",
                }}
              >
                {[
                  memory,
                  t("common:hardwareMonitor.loadedModels.lastUsed", {
                    time: formatLastUsed(model.last_used_at, dateLocale),
                  }),
                ]
                  .filter(Boolean)
                  .join(", ")}
              </Typography>
            </Box>
            <DashButton
              disabled={model.in_use || pending}
              onClick={() => handleUnload(model.id)}
              sx={{ height: 28, px: "10px", fontSize: "body2.fontSize" }}
            >
              {pending ? (
                <LoadingText>
                  {t("common:hardwareMonitor.loadedModels.unloading")}
                </LoadingText>
              ) : (
                t("common:hardwareMonitor.loadedModels.unload")
              )}
            </DashButton>
          </Box>
        );
      })}
      {error && (
        <Box
          role="alert"
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 1.5,
            mt: 1,
            fontSize: "body2.fontSize",
            color: "error.main",
          }}
        >
          <ErrorOutlineRoundedIcon sx={{ fontSize: 16 }} />
          {t("common:hardwareMonitor.loadedModels.error")}
        </Box>
      )}
    </PanelSection>
  );
}
