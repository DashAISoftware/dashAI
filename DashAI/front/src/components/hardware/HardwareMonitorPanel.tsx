import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme, type Theme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { formatBytes as formatBytesJs } from "./formatBytes";
import LoadedModelsSection from "./LoadedModelsSection";
import PanelSection from "./PanelSection";
import StatusDot from "../shared/StatusDot";
import LoadingText from "../shared/LoadingText";
import { TagChip } from "../shared/TagChip";

const formatBytes = formatBytesJs as unknown as (
  bytes: number | null | undefined,
) => string;

interface CpuStats {
  percent: number | null;
  frequency_mhz?: number | null;
  cores_physical?: number | null;
  cores_logical?: number | null;
  per_cpu?: number[] | null;
}

interface RamStats {
  percent: number | null;
  used: number | null;
  total: number | null;
}

interface GpuStats {
  name: string;
  vendor: string;
  utilization: number | null;
  temperature: number | null;
  memory_used: number | null;
  memory_total: number | null;
  memory_percent: number | null;
}

export interface HardwareStats {
  cpu: CpuStats;
  ram: RamStats;
  gpus: GpuStats[];
}

interface HardwareMonitorPanelProps {
  stats: HardwareStats | null;
  connected: boolean;
}

const PANEL_WIDTH = 380;

const MONO = '"Geist Mono", monospace';

export const loadTone = (theme: Theme, value: number | null | undefined) => {
  if (value == null) return theme.palette.text.disabled;
  if (value >= 90) return theme.palette.error.main;
  if (value >= 75) return theme.palette.warning.main;
  return theme.palette.success.main;
};

function Readout({
  label,
  value,
  detail,
}: {
  label: ReactNode;
  value: number | null;
  detail?: ReactNode;
}) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const tone = loadTone(theme, value);
  const bar = value != null && value >= 75 ? tone : theme.palette.primary.main;
  return (
    <Box sx={{ py: 1.5 }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 1.5 }}>
        <StatusDot color={tone} />
        <Typography
          component="div"
          sx={{ flex: 1, minWidth: 0, fontSize: 12.5, color: "text.primary" }}
          noWrap
        >
          {label}
        </Typography>
        {detail && (
          <Typography
            component="span"
            sx={{ fontFamily: MONO, fontSize: 11.5, color: "text.secondary" }}
          >
            {detail}
          </Typography>
        )}
        <Typography
          component="span"
          sx={{
            minWidth: 52,
            textAlign: "right",
            fontFamily: MONO,
            fontSize: 12.5,
            fontWeight: 600,
            color: "text.primary",
          }}
        >
          {value != null ? `${value.toFixed(1)}%` : t("common:na")}
        </Typography>
      </Box>
      <Box
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value ?? undefined}
        aria-label={typeof label === "string" ? label : undefined}
        sx={{
          height: 4,
          borderRadius: 2,
          overflow: "hidden",
          bgcolor: alpha(theme.palette.primary.main, 0.12),
        }}
      >
        <Box
          sx={{
            width: `${Math.min(value ?? 0, 100)}%`,
            height: "100%",
            borderRadius: 2,
            bgcolor: bar,
            transition: `width ${theme.layout.motion.slow} ${theme.layout.motion.easing}`,
          }}
        />
      </Box>
    </Box>
  );
}

function CoreBars({ loads }: { loads: number[] }) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  return (
    <Box sx={{ mt: 2 }}>
      <Typography sx={{ fontSize: 11.5, color: "text.secondary", mb: 1 }}>
        {t("common:hardwareMonitor.perCore")}
      </Typography>
      <Box
        role="group"
        aria-label={t("common:hardwareMonitor.perCore")}
        sx={{
          display: "grid",
          gridTemplateColumns: `repeat(${Math.min(
            loads.length,
            16,
          )}, minmax(0, 1fr))`,
          gap: "3px",
        }}
      >
        {loads.map((load, index) => {
          const label = t("common:hardwareMonitor.coreNumber", {
            number: index + 1,
          });
          return (
            <Box
              key={index}
              role="progressbar"
              aria-label={label}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(load)}
              title={`${label}: ${load.toFixed(0)}%`}
              sx={{
                position: "relative",
                height: 22,
                borderRadius: "3px",
                overflow: "hidden",
                bgcolor: alpha(theme.palette.primary.main, 0.12),
              }}
            >
              <Box
                sx={{
                  position: "absolute",
                  left: 0,
                  right: 0,
                  bottom: 0,
                  height: `${Math.min(Math.max(load, 0), 100)}%`,
                  bgcolor: loadTone(theme, load),
                  transition: `height ${theme.layout.motion.slow} ${theme.layout.motion.easing}`,
                }}
              />
            </Box>
          );
        })}
      </Box>
    </Box>
  );
}

export default function HardwareMonitorPanel({
  stats,
  connected,
}: HardwareMonitorPanelProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const live = connected && Boolean(stats);

  const header = (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 2,
        px: 4,
        py: 3,
      }}
    >
      <Typography
        component="h2"
        sx={{ flex: 1, minWidth: 0, fontSize: 14.5, fontWeight: 700 }}
      >
        {t("common:hardwareMonitor.title")}
      </Typography>
      <Box
        role="status"
        sx={{ display: "flex", alignItems: "center", gap: 1.5 }}
      >
        <StatusDot
          color={
            live ? theme.palette.success.main : theme.palette.text.disabled
          }
          pulse={!live}
        />
        <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
          {live ? (
            t("common:hardwareMonitor.live")
          ) : (
            <LoadingText>{t("common:hardwareMonitor.connecting")}</LoadingText>
          )}
        </Typography>
      </Box>
    </Box>
  );

  if (!live || !stats) {
    return <Box sx={{ width: PANEL_WIDTH, maxWidth: "100%" }}>{header}</Box>;
  }

  const { cpu, ram, gpus } = stats;
  const cores =
    cpu.cores_physical != null || cpu.cores_logical != null
      ? `${cpu.cores_physical ?? "?"}C/${cpu.cores_logical ?? "?"}T`
      : null;
  const cpuMeta =
    cpu.frequency_mhz != null
      ? [`${cpu.frequency_mhz.toFixed(0)} MHz`, cores]
          .filter(Boolean)
          .join(", ")
      : null;

  return (
    <Box sx={{ width: PANEL_WIDTH, maxWidth: "100%" }}>
      {header}

      <PanelSection title={t("common:hardwareMonitor.cpu")} meta={cpuMeta}>
        <Readout
          label={t("common:hardwareMonitor.overall")}
          value={cpu.percent}
        />
        {Array.isArray(cpu.per_cpu) && cpu.per_cpu.length > 1 && (
          <CoreBars loads={cpu.per_cpu} />
        )}
      </PanelSection>

      <PanelSection title={t("common:hardwareMonitor.ram")}>
        <Readout
          label={
            <Box component="span" sx={{ fontFamily: MONO, fontSize: 12 }}>
              {`${formatBytes(ram.used)} / ${formatBytes(ram.total)}`}
            </Box>
          }
          value={ram.percent}
        />
      </PanelSection>

      {gpus.length > 0 && (
        <PanelSection title={t("common:hardwareMonitor.gpu")}>
          {gpus.map((gpu, index) => (
            <Box
              key={gpu.name}
              sx={{
                pt: index > 0 ? 3 : 1,
                mt: index > 0 ? 2 : 0,
                borderTop:
                  index > 0 ? `1px dashed ${theme.palette.divider}` : "none",
              }}
            >
              <Box
                sx={{ display: "flex", alignItems: "center", gap: 2, mb: 0.5 }}
              >
                <Typography
                  noWrap
                  title={gpu.name}
                  sx={{ flex: 1, minWidth: 0, fontSize: 13, fontWeight: 600 }}
                >
                  {gpu.name}
                </Typography>
                <TagChip label={gpu.vendor} />
                {gpu.temperature != null && (
                  <Typography
                    component="span"
                    sx={{
                      fontFamily: MONO,
                      fontSize: 11.5,
                      color: "text.secondary",
                    }}
                  >
                    {`${gpu.temperature}°C`}
                  </Typography>
                )}
              </Box>
              <Readout
                label={t("common:hardwareMonitor.utilization")}
                value={gpu.utilization}
              />
              {gpu.memory_percent != null && (
                <Readout
                  label={
                    <>
                      {"VRAM "}
                      <Box
                        component="span"
                        sx={{ fontFamily: MONO, fontSize: 12 }}
                      >
                        {`${formatBytes(gpu.memory_used)} / ${formatBytes(
                          gpu.memory_total,
                        )}`}
                      </Box>
                    </>
                  }
                  value={gpu.memory_percent}
                />
              )}
            </Box>
          ))}
        </PanelSection>
      )}

      <LoadedModelsSection tick={stats} />
    </Box>
  );
}
