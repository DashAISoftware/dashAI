import type { MouseEvent } from "react";
import { Box, IconButton, Typography } from "@mui/material";
import { useTheme, type Theme } from "@mui/material/styles";
import type { SystemStyleObject } from "@mui/system";
import CloseIcon from "@mui/icons-material/Close";
import { useTranslation } from "react-i18next";
import type { Placement, TooltipRenderProps } from "react-joyride";
import DashButton from "../shared/DashButton";
import { floatingPanelSx } from "../../styles/surfaces";

const ARROW = 8;

interface TourStepExtras {
  isInteractive?: boolean;
  disableBackButton?: boolean;
}

function arrowSx(
  placement: Placement | "auto" | "center" | undefined,
  theme: Theme,
): SystemStyleObject<Theme> | null {
  if (!placement || placement === "center" || placement === "auto") return null;
  const border = `1px solid ${theme.palette.ui.borderMed}`;
  const base: SystemStyleObject<Theme> = {
    position: "absolute",
    width: ARROW * 2,
    height: ARROW * 2,
    backgroundColor: theme.palette.background.paper,
    transform: "rotate(45deg)",
    zIndex: 0,
  };
  if (placement.startsWith("top"))
    return {
      ...base,
      bottom: -ARROW - 1,
      left: `calc(50% - ${ARROW}px)`,
      borderBottom: border,
      borderRight: border,
    };
  if (placement.startsWith("bottom"))
    return {
      ...base,
      top: -ARROW - 1,
      left: `calc(50% - ${ARROW}px)`,
      borderTop: border,
      borderLeft: border,
    };
  if (placement.startsWith("left"))
    return {
      ...base,
      right: -ARROW - 1,
      top: `calc(50% - ${ARROW}px)`,
      borderTop: border,
      borderRight: border,
    };
  if (placement.startsWith("right"))
    return {
      ...base,
      left: -ARROW - 1,
      top: `calc(50% - ${ARROW}px)`,
      borderBottom: border,
      borderLeft: border,
    };
  return null;
}

function placementMargin(placement?: string): SystemStyleObject<Theme> {
  if (!placement) return {};
  if (placement.startsWith("top")) return { mb: "7px" };
  if (placement.startsWith("bottom")) return { mt: "7px" };
  if (placement.startsWith("left")) return { mr: "7px" };
  if (placement.startsWith("right")) return { ml: "7px" };
  return {};
}

export function CustomTooltip({
  index,
  step,
  backProps,
  closeProps,
  primaryProps,
  skipProps,
  tooltipProps,
  size,
  isLastStep,
}: TooltipRenderProps) {
  const { t } = useTranslation(["common"]);
  const theme = useTheme();
  const { isInteractive, disableBackButton } = step as typeof step &
    TourStepExtras;
  const arrow = arrowSx(step.placement, theme);
  const showBack = index > 0 && !disableBackButton;
  const fire =
    (handler: (event: MouseEvent<HTMLElement>) => void) =>
    (event: MouseEvent<HTMLButtonElement>) =>
      handler(event);

  return (
    <Box
      {...tooltipProps}
      sx={[
        floatingPanelSx(theme),
        {
          position: "relative",
          overflow: "visible",
          zIndex: 1,
          width: 340,
          maxWidth: "calc(100vw - 32px)",
          px: 5,
          pt: 5,
          pb: 4,
          "&::before": {
            content: '""',
            position: "absolute",
            top: 0,
            left: 20,
            width: 36,
            height: 4,
            zIndex: 2,
            backgroundColor: theme.palette.primary.main,
            transform: `skewY(${theme.layout.dash.slope})`,
            transformOrigin: "left top",
            pointerEvents: "none",
          },
        },
        placementMargin(step.placement),
      ]}
    >
      {arrow && <Box sx={arrow} />}

      <IconButton
        {...closeProps}
        size="small"
        sx={{
          position: "absolute",
          top: 10,
          right: 10,
          zIndex: 3,
          color: "text.secondary",
          borderRadius: `${theme.layout.radius.control}px`,
          "&:hover": { color: "text.primary" },
        }}
      >
        <CloseIcon fontSize="small" />
      </IconButton>

      <Typography
        variant="sectionLabel"
        component="p"
        sx={{
          position: "relative",
          zIndex: 2,
          m: 0,
          pr: 6,
          color: "primary.main",
        }}
      >
        {t("common:tour.stepCount", { current: index + 1, total: size })}
      </Typography>

      <Box
        sx={{
          position: "relative",
          zIndex: 2,
          mt: 2,
          fontSize: 13.5,
          lineHeight: 1.55,
          color: "text.secondary",
          "& h3": {
            m: 0,
            mb: 1.5,
            pr: 4,
            fontSize: 16,
            fontWeight: 700,
            lineHeight: 1.3,
            letterSpacing: "-0.01em",
            color: "text.primary",
          },
          "& p": { m: 0, mb: 1.5 },
          "& ul": { my: 1.5, pl: 5 },
          "& li": { mb: 0.5 },
          "& strong": { fontWeight: 600, color: "text.primary" },
        }}
      >
        {step.content}
      </Box>

      <Box
        sx={{
          position: "relative",
          zIndex: 2,
          display: "flex",
          alignItems: "center",
          gap: 2,
          mt: 3,
          pt: 3,
          borderTop: `1px solid ${theme.palette.divider}`,
        }}
      >
        {!isLastStep && (
          <DashButton
            tone="text"
            onClick={fire(skipProps.onClick)}
            data-action={skipProps["data-action"]}
            sx={{ px: "8px", color: "text.secondary" }}
          >
            {t("common:skipTour")}
          </DashButton>
        )}
        <Box sx={{ display: "flex", alignItems: "center", gap: 2, ml: "auto" }}>
          {showBack && (
            <DashButton
              tone="secondary"
              onClick={fire(backProps.onClick)}
              data-action={backProps["data-action"]}
            >
              {t("common:back")}
            </DashButton>
          )}
          {!isInteractive && (
            <DashButton
              tone="primary"
              onClick={fire(primaryProps.onClick)}
              data-action={primaryProps["data-action"]}
            >
              {isLastStep ? t("common:tour.done") : t("common:next")}
            </DashButton>
          )}
        </Box>
      </Box>
    </Box>
  );
}
