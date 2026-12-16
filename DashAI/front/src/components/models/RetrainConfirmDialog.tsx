import { useId } from "react";
import {
  Box,
  Dialog,
  DialogActions,
  DialogContent,
  Typography,
} from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import SaveOutlinedIcon from "@mui/icons-material/SaveOutlined";
import { Trans, useTranslation } from "react-i18next";
import DialogHeaderView from "../shared/DialogHeader";
import Callout from "../shared/Callout";
import { dashButtonSx } from "../../styles/dashButton";
import {
  dialogSurfaceSx as dialogSurfaceSxJs,
  iconTileSx as iconTileSxJs,
} from "../../styles/surfaces";
import type { ComponentType, ReactNode } from "react";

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
  tone: string,
  size?: number,
) => SxProps<Theme>;

interface RetrainConfirmDialogProps {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  run?: { id?: number; name?: string } | null;
  operationsCount?: { explainers?: number; predictions?: number } | null;
  mode?: "retrain" | "save";
}

export default function RetrainConfirmDialog({
  open,
  onClose,
  onConfirm,
  run,
  operationsCount,
  mode = "retrain",
}: RetrainConfirmDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "common"]);
  const titleId = useId();
  const explainers = operationsCount?.explainers ?? 0;
  const predictions = operationsCount?.predictions ?? 0;
  const hasOperations = explainers > 0 || predictions > 0;
  const saving = mode === "save";
  const tone = hasOperations
    ? theme.palette.warning.main
    : theme.palette.primary.main;
  const strong = { 1: <strong /> };
  const runName = run?.name ?? "";
  const Icon = hasOperations
    ? WarningAmberRoundedIcon
    : saving
      ? SaveOutlinedIcon
      : ReplayRoundedIcon;

  const confirmSx = [
    dashButtonSx(theme, "primary"),
    hasOperations
      ? {
          backgroundColor: theme.palette.warning.main,
          color: theme.palette.warning.contrastText,
          "&:hover": { backgroundColor: theme.palette.warning.dark },
        }
      : {},
  ] as SxProps<Theme>;

  const textSx = {
    fontSize: "subtitle1.fontSize",
    lineHeight: 1.55,
    color: "text.secondary",
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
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
        title={
          saving
            ? t("models:label.saveParameterChanges")
            : t("models:label.retrainModel")
        }
        icon={
          <Box sx={iconTileSx(theme, tone, 36)}>
            <Icon sx={{ fontSize: 20 }} />
          </Box>
        }
        onClose={onClose}
      />

      <DialogContent
        sx={{ display: "flex", flexDirection: "column", gap: 3, px: 6, pb: 5 }}
      >
        {hasOperations ? (
          <>
            <Callout
              tone={theme.palette.warning.main}
              Icon={WarningAmberRoundedIcon}
              title={
                saving
                  ? t("models:message.saveWillDeleteOperations")
                  : t("models:label.retrainWillDeleteOperations")
              }
            />
            <Typography variant="subtitle1" sx={textSx}>
              <Trans
                i18nKey={
                  saving
                    ? "models:label.saveWillDeleteOperationsDetails"
                    : "models:label.retrainWillDeleteOperationsDetails"
                }
                values={{ runName }}
                components={strong}
              />
            </Typography>
            <Box
              component="ul"
              sx={{
                m: 0,
                pl: 5,
                display: "flex",
                flexDirection: "column",
                gap: 1,
                "& li": { ...textSx, "&::marker": { color: tone } },
              }}
            >
              {explainers > 0 && (
                <li>
                  <Trans
                    i18nKey="models:label.explainersCount"
                    count={explainers}
                    values={{ count: explainers }}
                    components={strong}
                  />
                </li>
              )}
              {predictions > 0 && (
                <li>
                  <Trans
                    i18nKey="models:label.predictionsCount"
                    count={predictions}
                    values={{ count: predictions }}
                    components={strong}
                  />
                </li>
              )}
            </Box>
            <Typography variant="subtitle1" sx={textSx}>
              {t("models:label.operationsWillBeDeletedWarning")}
            </Typography>
          </>
        ) : (
          <Typography variant="subtitle1" sx={textSx}>
            <Trans
              i18nKey={
                saving
                  ? "models:label.saveConfirmDetails"
                  : "models:label.retrainConfirmDetails"
              }
              values={{ runName }}
              components={strong}
            />
          </Typography>
        )}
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
        <Box
          component="button"
          type="button"
          onClick={onClose}
          autoFocus
          sx={dashButtonSx(theme, "secondary")}
        >
          {t("common:cancel")}
        </Box>
        <Box
          component="button"
          type="button"
          onClick={onConfirm}
          sx={confirmSx}
        >
          {saving
            ? t("common:saveChanges")
            : hasOperations
              ? t("models:button.deleteAndRetrain")
              : t("models:button.retrain")}
        </Box>
      </DialogActions>
    </Dialog>
  );
}
