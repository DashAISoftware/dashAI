import { useId, type ComponentType, type ReactNode } from "react";
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  Typography,
} from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import { useTranslation } from "react-i18next";
import DialogHeaderView from "../shared/DialogHeader";
import DashButton from "../shared/DashButton";
import Callout from "../shared/Callout";
import {
  dialogSurfaceSx as dialogSurfaceSxJs,
  iconTileSx as iconTileSxJs,
} from "../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
  closeDisabled?: boolean;
}>;

const dialogSurfaceSx = dialogSurfaceSxJs as unknown as (
  theme: Theme,
) => SxProps<Theme>;

const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  tone: string,
  size?: number,
) => SxProps<Theme>;

type ActionVariant = "text" | "outlined" | "contained";

interface DeleteConfirmationModalProps {
  open: boolean;
  onClose: () => void;
  onConfirm?: () => void;
  content?: ReactNode;
  warning?: ReactNode;
  warningSeverity?: "error" | "warning";
  onExited?: () => void;
  confirmLabel?: ReactNode;
  onSecondary?: () => void;
  secondaryLabel?: ReactNode;
  confirmVariant?: ActionVariant;
  secondaryVariant?: ActionVariant;
  deleting?: boolean;
}

export default function DeleteConfirmationModal({
  open,
  onClose,
  onConfirm,
  content,
  warning,
  warningSeverity = "error",
  onExited,
  confirmLabel,
  onSecondary,
  secondaryLabel,
  confirmVariant = "contained",
  secondaryVariant = "outlined",
  deleting = false,
}: DeleteConfirmationModalProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const titleId = useId();
  const actionSx = { flex: { xs: "1 1 100%", sm: "0 0 auto" } };
  const demoted = confirmVariant === "outlined";
  const warningTone =
    warningSeverity === "warning"
      ? theme.palette.warning.main
      : theme.palette.error.main;

  return (
    <Dialog
      open={open}
      onClose={deleting ? undefined : onClose}
      onClick={(event) => event.stopPropagation()}
      maxWidth="xs"
      fullWidth
      aria-labelledby={titleId}
      slotProps={{
        transition: { onExited },
        paper: {
          sx: [
            dialogSurfaceSx(theme),
            { "&::before": { backgroundColor: theme.palette.error.main } },
          ] as SxProps<Theme>,
        },
        backdrop: {
          sx: {
            backgroundColor:
              theme.palette.mode === "dark"
                ? "rgba(10,10,9,0.62)"
                : "rgba(0,28,52,0.32)",
            backdropFilter: "blur(3px)",
          },
        },
      }}
    >
      <DialogHeader
        id={titleId}
        title={t("common:confirmDeletion")}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.error.main, 36)}>
            <DeleteOutlineIcon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
        closeDisabled={deleting}
      />
      <DialogContent
        sx={{ display: "flex", flexDirection: "column", gap: 3, px: 6, pb: 5 }}
      >
        <Typography
          sx={{ fontSize: 14, lineHeight: 1.6, whiteSpace: "pre-line" }}
          color="text.secondary"
        >
          {content || t("common:confirmDeletionMessage")}
        </Typography>
        {warning && (
          <Callout
            tone={warningTone}
            Icon={
              warningSeverity === "warning"
                ? WarningAmberRoundedIcon
                : ErrorOutlineRoundedIcon
            }
            title={warning}
            sx={{
              py: 3,
              "& .MuiTypography-root": { fontWeight: 500, fontSize: 13.5 },
            }}
          />
        )}
      </DialogContent>
      <DialogActions
        sx={{
          flexWrap: "wrap",
          gap: 2,
          px: 6,
          py: 3.5,
          backgroundColor: theme.palette.background.box,
          borderTop: `1px solid ${theme.palette.ui.border}`,
          "& > :not(style) ~ :not(style)": { ml: 0 },
        }}
      >
        <DashButton
          key="cancel"
          onClick={onClose}
          disabled={deleting}
          autoFocus
          sx={actionSx}
        >
          {t("common:cancel")}
        </DashButton>
        {onSecondary && (
          <DashButton
            key="secondary"
            tone={secondaryVariant === "contained" ? "primary" : "secondary"}
            onClick={onSecondary}
            disabled={deleting}
            sx={actionSx}
          >
            {secondaryLabel ?? t("common:cancel")}
          </DashButton>
        )}
        <DashButton
          key="confirm"
          tone={demoted ? "secondary" : "danger"}
          onClick={onConfirm}
          disabled={deleting}
          sx={[
            actionSx,
            demoted
              ? {
                  color: theme.palette.error.main,
                  borderColor: theme.palette.error.main,
                  "&::before": { backgroundColor: theme.palette.error.main },
                  "&:hover": { borderColor: theme.palette.error.main },
                }
              : {},
          ]}
        >
          {confirmLabel ?? t("common:delete")}
        </DashButton>
      </DialogActions>
    </Dialog>
  );
}
