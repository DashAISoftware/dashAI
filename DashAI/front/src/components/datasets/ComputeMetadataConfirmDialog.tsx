import { useId, type ComponentType, type ReactNode } from "react";
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import QueryStatsRoundedIcon from "@mui/icons-material/QueryStatsRounded";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "../shared/DialogHeader";
import DashButton from "../shared/DashButton";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  icon?: ReactNode;
  onClose?: () => void;
}>;

function formatRows(n: number) {
  if (n >= 1_000_000) return `~${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `~${Math.round(n / 1_000)}k`;
  return `${n}`;
}

interface ComputeMetadataConfirmDialogProps {
  open: boolean;
  colCount?: number;
  estRows?: number | null;
  onConfirm: () => void;
  onCancel: () => void;
  confirmLabel?: string;
}

export default function ComputeMetadataConfirmDialog({
  open,
  colCount,
  estRows,
  onConfirm,
  onCancel,
  confirmLabel,
}: ComputeMetadataConfirmDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  const titleId = useId();

  return (
    <Dialog
      open={open}
      onClose={onCancel}
      maxWidth="xs"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx(theme) } }}
    >
      <DialogHeader
        id={titleId}
        title={t("datasets:computeMetadata.confirmTitle")}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
            <QueryStatsRoundedIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onCancel}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        <Typography variant="subtitle1" sx={{ color: "text.secondary" }}>
          {estRows
            ? t("datasets:computeMetadata.confirmBody", {
                colCount,
                estRows: formatRows(estRows),
              })
            : t("datasets:computeMetadata.confirmBodyColumns", { colCount })}
        </Typography>
      </DialogContent>
      <DialogActions
        sx={{
          gap: 2,
          px: 6,
          py: 3.5,
          bgcolor: "background.box",
          borderTop: `1px solid ${theme.palette.ui.border}`,
          "& > :not(style) ~ :not(style)": { ml: 0 },
        }}
      >
        <DashButton tone="secondary" onClick={onCancel} autoFocus>
          {t("common:cancel")}
        </DashButton>
        <DashButton tone="primary" onClick={onConfirm}>
          {confirmLabel ?? t("common:upload")}
        </DashButton>
      </DialogActions>
    </Dialog>
  );
}
