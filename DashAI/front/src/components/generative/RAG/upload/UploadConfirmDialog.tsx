import { useId, type ComponentType, type ReactNode } from "react";
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  Typography,
} from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import { useTranslation } from "react-i18next";
import DashButton from "../../../shared/DashButton";
import DialogHeaderView from "../../../shared/DialogHeader";
import {
  dialogSurfaceSx as dialogSurfaceSxJs,
  iconTileSx as iconTileSxJs,
} from "../../../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;

const dialogSurfaceSx = dialogSurfaceSxJs as unknown as (
  theme: Theme,
) => SxProps<Theme>;

const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  color: string,
  size: number,
) => SxProps<Theme>;

interface UploadConfirmDialogProps {
  open: boolean;
  title: string;
  body: string;
  confirmLabel: string;
  tone: string;
  Icon: ComponentType<SvgIconProps>;
  onCancel: () => void;
  onConfirm: () => void;
}

export default function UploadConfirmDialog({
  open,
  title,
  body,
  confirmLabel,
  tone,
  Icon,
  onCancel,
  onConfirm,
}: UploadConfirmDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const titleId = useId();
  return (
    <Dialog
      open={open}
      onClose={onCancel}
      fullWidth
      maxWidth="xs"
      aria-labelledby={titleId}
      slotProps={{
        paper: {
          sx: [dialogSurfaceSx(theme), { maxWidth: 480 }] as SxProps<Theme>,
        },
      }}
    >
      <DialogHeader
        id={titleId}
        title={title}
        icon={
          <Box sx={iconTileSx(theme, tone, 36)}>
            <Icon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onCancel}
      />
      <DialogContent sx={{ px: 6, pb: 5 }}>
        <Typography variant="subtitle1" sx={{ lineHeight: 1.55 }}>
          {body}
        </Typography>
      </DialogContent>
      <DialogActions
        sx={{
          gap: 2,
          px: 6,
          py: 3.5,
          backgroundColor: theme.palette.background.box,
          borderTop: `1px solid ${theme.palette.ui.border}`,
          "& > :not(style) ~ :not(style)": { ml: 0 },
        }}
      >
        <DashButton onClick={onCancel} autoFocus>
          {t("common:cancel")}
        </DashButton>
        <DashButton tone="primary" onClick={onConfirm}>
          {confirmLabel}
        </DashButton>
      </DialogActions>
    </Dialog>
  );
}
