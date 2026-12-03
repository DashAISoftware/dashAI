import Box from "@mui/material/Box";
import LinearProgress from "@mui/material/LinearProgress";
import Typography from "@mui/material/Typography";
import Divider from "@mui/material/Divider";
import Chip from "@mui/material/Chip";
import { useTranslation } from "react-i18next";
import { formatBytes } from "./formatBytes";
import LoadedModelsSection from "./LoadedModelsSection";
import LoadingText from "../shared/LoadingText";

function UsageBar({ label, value, detail, color = "primary" }) {
  const percent = value ?? 0;

  return (
    <Box sx={{ mb: 6 }}>
      <Box
        sx={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          mb: 2,
        }}
      >
        <Typography variant="body2" fontWeight={500}>
          {label}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {value !== null ? `${percent.toFixed(1)}%` : "N/A"}
          {detail ? `, ${detail}` : ""}
        </Typography>
      </Box>
      <LinearProgress
        variant="determinate"
        value={Math.min(percent, 100)}
        color={color}
        sx={{ height: 6, borderRadius: 1 }}
      />
    </Box>
  );
}

// Fixed so the popover does not shift when the loaded models arrive.
const PANEL_WIDTH = 400;

export default function HardwareMonitorPanel({ stats, connected }) {
  const { t } = useTranslation(["common"]);

  if (!connected || !stats) {
    return (
      <Box sx={{ p: 8, width: PANEL_WIDTH, maxWidth: "100%" }}>
        <Typography variant="body2" color="text.secondary" textAlign="center">
          <LoadingText>{t("common:hardwareMonitor.connecting")}</LoadingText>
        </Typography>
      </Box>
    );
  }

  const { cpu, ram, gpus } = stats;

  return (
    <Box sx={{ p: 4, width: PANEL_WIDTH, maxWidth: "100%" }}>
      <Typography variant="subtitle2" gutterBottom>
        {t("common:hardwareMonitor.cpu")}
        {cpu.frequency_mhz != null && (
          <Typography
            component="span"
            variant="caption"
            color="text.secondary"
            sx={{ ml: 4 }}
          >
            {cpu.frequency_mhz.toFixed(0)} MHz, {cpu.cores_physical}C/
            {cpu.cores_logical}T
          </Typography>
        )}
      </Typography>
      <UsageBar
        label={t("common:hardwareMonitor.overall")}
        value={cpu.percent}
        color="primary"
      />

      <Divider sx={{ my: 6 }} />

      <Typography variant="subtitle2" gutterBottom>
        {t("common:hardwareMonitor.ram")}
      </Typography>
      <UsageBar
        label={`${formatBytes(ram.used)} / ${formatBytes(ram.total)}`}
        value={ram.percent}
        color="info"
      />

      {gpus.length > 0 && (
        <>
          <Divider sx={{ my: 6 }} />
          <Typography variant="subtitle2" gutterBottom>
            {t("common:hardwareMonitor.gpu")}
          </Typography>
          {gpus.map((gpu, idx) => (
            <Box key={gpu.name} sx={{ mb: idx < gpus.length - 1 ? 8 : 0 }}>
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 4,
                  mb: 2,
                }}
              >
                <Typography variant="body2" fontWeight={500} noWrap>
                  {gpu.name}
                </Typography>
                <Chip label={gpu.vendor} size="small" variant="outlined" />
                {gpu.temperature != null && (
                  <Typography variant="caption" color="text.secondary">
                    {gpu.temperature}°C
                  </Typography>
                )}
              </Box>
              <UsageBar
                label={t("common:hardwareMonitor.utilization")}
                value={gpu.utilization}
                color="secondary"
              />
              {gpu.memory_percent != null && (
                <UsageBar
                  label={`VRAM ${formatBytes(gpu.memory_used)} / ${formatBytes(
                    gpu.memory_total,
                  )}`}
                  value={gpu.memory_percent}
                  color="warning"
                />
              )}
            </Box>
          ))}
        </>
      )}

      <Divider sx={{ my: 6 }} />
      <LoadedModelsSection tick={stats} />
    </Box>
  );
}
