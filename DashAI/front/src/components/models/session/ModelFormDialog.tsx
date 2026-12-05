import { useId, type ReactNode } from "react";
import {
  Box,
  CircularProgress,
  Dialog,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import CloseIcon from "@mui/icons-material/Close";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import { useTranslation } from "react-i18next";
import { StepChip } from "../../notebooks/tool/ConfigureToolModal";
import { dashButtonSx } from "../../../styles/dashButton";
import {
  dialogSurfaceSx as dialogSurfaceSxJs,
  iconTileSx as iconTileSxJs,
} from "../../../styles/surfaces";
import FactLine from "./FactLine";
import { ModelIcon, modelTone, type SessionModel } from "./runTypes";
import type { SxProps, Theme } from "@mui/material/styles";

const dialogSurfaceSx = dialogSurfaceSxJs as unknown as (
  theme: Theme,
) => SxProps<Theme>;
const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  tone: string,
  size?: number,
) => SxProps<Theme>;

interface ModelFormDialogProps {
  open: boolean;
  onClose: () => void;
  busy?: boolean;
  title: string;
  subtitle?: string;
  context?: string | null;
  model?: SessionModel | null;
  icon?: ReactNode;
  tone?: string;
  steps?: string[];
  activeStep?: number;
  notice?: ReactNode;
  children: ReactNode;
  onBack?: () => void;
  secondaryAction?: ReactNode;
  primaryLabel: ReactNode;
  onPrimary: () => void;
  primaryDisabled?: boolean;
  primaryTooltip?: string;
  primaryDataTour?: string;
  showNextArrow?: boolean;
  maxWidth?: "sm" | "md" | "lg";
  minHeight?: number;
  cancelLabel?: string;
  hideCancel?: boolean;
}

export default function ModelFormDialog({
  open,
  onClose,
  busy = false,
  title,
  subtitle,
  context,
  model,
  icon,
  tone: toneOverride,
  steps = [],
  activeStep = 0,
  notice,
  children,
  onBack,
  secondaryAction,
  primaryLabel,
  onPrimary,
  primaryDisabled = false,
  primaryTooltip = "",
  primaryDataTour,
  showNextArrow = false,
  maxWidth = "md",
  minHeight = 560,
  cancelLabel,
  hideCancel = false,
}: ModelFormDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common", "models"]);
  const titleId = useId();
  const tone = toneOverride ?? modelTone(theme, model);
  const facts: ReactNode[] = [subtitle, context].filter(Boolean);

  return (
    <Dialog
      open={open}
      onClose={busy ? undefined : onClose}
      maxWidth={maxWidth}
      fullWidth
      aria-labelledby={titleId}
      onClick={(event) => event.stopPropagation()}
      slotProps={{
        paper: {
          sx: [
            dialogSurfaceSx(theme),
            {
              display: "flex",
              flexDirection: "column",
              minHeight,
              maxHeight: "calc(100% - 48px)",
            },
          ] as SxProps<Theme>,
        },
      }}
    >
      <Box
        sx={{
          flexShrink: 0,
          px: 5,
          pt: 5,
          pb: 3.5,
          borderBottom: `1px solid ${theme.palette.divider}`,
        }}
      >
        <Box
          sx={{
            display: "flex",
            alignItems: facts.length > 0 ? "flex-start" : "center",
            gap: 3,
          }}
        >
          <Box
            sx={
              [
                iconTileSx(theme, tone, 40),
                { "& svg": { fontSize: "21px !important" } },
              ] as SxProps<Theme>
            }
          >
            {icon ?? (
              <ModelIcon iconName={model?.metadata?.icon} color={tone} />
            )}
          </Box>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography
              id={titleId}
              component="h2"
              sx={{
                fontSize: 17,
                fontWeight: 700,
                lineHeight: 1.35,
                overflowWrap: "anywhere",
              }}
            >
              {title}
            </Typography>
            {facts.length > 0 && (
              <Box sx={{ mt: 0.5 }}>
                <FactLine items={facts} />
              </Box>
            )}
          </Box>
          <Tooltip title={t("common:close")}>
            <span>
              <IconButton
                size="small"
                aria-label={t("common:close")}
                onClick={onClose}
                disabled={busy}
                sx={{ color: "text.secondary", mr: -1 }}
              >
                <CloseIcon fontSize="small" />
              </IconButton>
            </span>
          </Tooltip>
        </Box>
        {steps.length > 0 && (
          <Box
            component="ol"
            aria-label={t("models:session.formSteps")}
            sx={{
              listStyle: "none",
              m: 0,
              p: 0,
              mt: 3.5,
              display: "flex",
              flexWrap: "wrap",
              gap: 1,
            }}
          >
            {steps.map((label, index) => (
              <StepChip
                key={label}
                index={index + 1}
                label={label}
                active={index === activeStep}
                done={index < activeStep}
              />
            ))}
          </Box>
        )}
      </Box>

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          px: 5,
          py: 4,
          display: "flex",
          flexDirection: "column",
          gap: 3,
        }}
      >
        {notice}
        {children}
      </Box>

      <Box
        sx={{
          flexShrink: 0,
          display: "flex",
          justifyContent: "flex-end",
          alignItems: "center",
          gap: 2,
          px: 5,
          py: 3.5,
          borderTop: `1px solid ${theme.palette.divider}`,
        }}
      >
        {!hideCancel && (
          <Box
            component="button"
            type="button"
            onClick={onClose}
            disabled={busy}
            sx={dashButtonSx(theme, "secondary")}
          >
            {cancelLabel ?? t("common:cancel")}
          </Box>
        )}
        {onBack && (
          <Box
            component="button"
            type="button"
            onClick={onBack}
            disabled={busy}
            sx={dashButtonSx(theme, "secondary")}
          >
            {t("common:back")}
          </Box>
        )}
        {secondaryAction}
        <Tooltip title={primaryTooltip}>
          <Box component="span" sx={{ display: "inline-flex" }}>
            <Box
              component="button"
              type="button"
              onClick={onPrimary}
              disabled={primaryDisabled || busy}
              aria-busy={busy || undefined}
              data-tour={primaryDataTour}
              sx={dashButtonSx(theme, "primary")}
            >
              {busy && (
                <CircularProgress
                  size={18}
                  sx={{
                    position: "absolute",
                    left: "50%",
                    ml: "-13px",
                    color: "inherit",
                  }}
                />
              )}
              <Box
                component="span"
                sx={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 1.5,
                  visibility: busy ? "hidden" : "visible",
                }}
              >
                {primaryLabel}
                {showNextArrow && (
                  <ArrowForwardRoundedIcon sx={{ fontSize: 18 }} />
                )}
              </Box>
            </Box>
          </Box>
        </Tooltip>
      </Box>
    </Dialog>
  );
}
