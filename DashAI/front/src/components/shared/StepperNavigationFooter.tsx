import type { ReactNode } from "react";
import { Box, CircularProgress } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { dashButtonSx } from "../../styles/dashButton";

const FOOTER_GAP = 3;

interface StepperNavigationFooterProps {
  onBack?: () => void;
  onNext?: () => void;
  backDisabled?: boolean;
  nextDisabled?: boolean;
  backLabel?: string;
  nextLabel?: string;
  showBack?: boolean;
  showNext?: boolean;
  variant?: "next" | "save";
  loading?: boolean;
  sx?: SxProps<Theme>;
  nextDataTour?: string | null;
  leftContent?: ReactNode;
  bottomGap?: boolean;
}

export default function StepperNavigationFooter({
  onBack,
  onNext,
  backDisabled = false,
  nextDisabled = false,
  backLabel,
  nextLabel,
  showBack = true,
  showNext = true,
  variant = "next",
  loading = false,
  sx,
  nextDataTour = null,
  leftContent = null,
  bottomGap = false,
}: StepperNavigationFooterProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const finalBackLabel = backLabel ?? t("common:back");
  const finalNextLabel =
    nextLabel ?? (variant === "save" ? t("common:save") : t("common:next"));

  return (
    <Box
      sx={[
        {
          mt: "auto",
          borderTop: `1px solid ${theme.palette.divider}`,
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: leftContent ? "space-between" : "flex-end",
          gap: 2,
          pt: FOOTER_GAP,
          pb: bottomGap ? FOOTER_GAP : 0,
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      {leftContent && (
        <Box sx={{ display: "flex", alignItems: "center" }}>{leftContent}</Box>
      )}
      <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        {showBack && onBack && (
          <Box
            component="button"
            type="button"
            onClick={onBack}
            disabled={backDisabled || loading}
            sx={dashButtonSx(theme, "secondary")}
          >
            {finalBackLabel}
          </Box>
        )}
        {showNext && onNext && (
          <Box
            component="button"
            type="button"
            onClick={onNext}
            disabled={nextDisabled || loading}
            aria-busy={loading || undefined}
            data-tour={nextDataTour || undefined}
            sx={dashButtonSx(theme, "primary")}
          >
            {loading && (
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
              sx={{ visibility: loading ? "hidden" : "visible" }}
            >
              {finalNextLabel}
            </Box>
          </Box>
        )}
      </Box>
    </Box>
  );
}
