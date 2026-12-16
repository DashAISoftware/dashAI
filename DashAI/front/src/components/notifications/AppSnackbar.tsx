import {
  forwardRef,
  useCallback,
  useEffect,
  useRef,
  useState,
  type ComponentType,
  type CSSProperties,
  type MouseEvent,
  type ReactNode,
} from "react";
import {
  SnackbarContent,
  useSnackbar,
  type SnackbarKey,
  type VariantType,
} from "notistack";
import { Box, IconButton, Typography } from "@mui/material";
import { alpha, keyframes, useTheme, type Theme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import WarningAmberRoundedIcon from "@mui/icons-material/WarningAmberRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import CloseIcon from "@mui/icons-material/Close";
import { useTranslation } from "react-i18next";

export const NOTIFICATION_HIDE_MS = 6000;
const ERROR_HIDE_MS = 10000;
const INTERACTIVE =
  "a, button, input, textarea, select, label, [role='button'], [role='link'], [role='menuitem'], [contenteditable='true']";

type Severity = "success" | "info" | "warning" | "error";

const SEVERITIES: Severity[] = ["success", "info", "warning", "error"];

const ICONS: Record<Severity, ComponentType<SvgIconProps>> = {
  success: CheckCircleOutlineRoundedIcon,
  info: InfoOutlinedIcon,
  warning: WarningAmberRoundedIcon,
  error: ErrorOutlineRoundedIcon,
};

const drain = keyframes`
  from { transform: scaleX(1); }
  to { transform: scaleX(0); }
`;

const toneOf = (theme: Theme, severity: Severity) =>
  severity === "success"
    ? theme.palette.success.main
    : severity === "warning"
      ? theme.palette.warning.main
      : severity === "error"
        ? theme.palette.error.main
        : theme.palette.info.main;

interface AppSnackbarProps {
  id: SnackbarKey;
  message?: ReactNode;
  variant?: VariantType;
  persist?: boolean;
  autoHideDuration?: number | null;
  critical?: boolean;
  action?: ReactNode | ((key: SnackbarKey) => ReactNode);
  style?: CSSProperties;
  className?: string;
}

const AppSnackbar = forwardRef<HTMLDivElement, AppSnackbarProps>(
  function AppSnackbar(
    {
      id,
      message,
      variant,
      persist,
      autoHideDuration,
      critical,
      action,
      style,
      className,
    },
    ref,
  ) {
    const theme = useTheme();
    const { closeSnackbar } = useSnackbar();
    const { t } = useTranslation(["common"]);
    const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
    const tickRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const severity: Severity = SEVERITIES.includes(variant as Severity)
      ? (variant as Severity)
      : "info";
    const isCritical = critical === true;
    const hidesItself = !persist && !isCritical && autoHideDuration == null;
    const timed = !persist && !isCritical;
    const duration =
      autoHideDuration ??
      (severity === "error" ? ERROR_HIDE_MS : NOTIFICATION_HIDE_MS);
    const holdRef = useRef({ hover: false, focus: false });
    const [remaining, setRemaining] = useState(Math.ceil(duration / 1000));
    const [paused, setPaused] = useState(false);
    const [round, setRound] = useState(0);
    const tone = toneOf(theme, severity);
    const Icon = ICONS[severity];
    const actionNode = typeof action === "function" ? action(id) : action;

    const stopTimer = useCallback(() => {
      if (timerRef.current) clearTimeout(timerRef.current);
      if (tickRef.current) clearInterval(tickRef.current);
      timerRef.current = null;
      tickRef.current = null;
    }, []);

    const startTimer = useCallback(() => {
      if (!timed) return;
      stopTimer();
      const end = Date.now() + duration;
      setRemaining(Math.ceil(duration / 1000));
      tickRef.current = setInterval(() => {
        setRemaining(Math.max(1, Math.ceil((end - Date.now()) / 1000)));
      }, 250);
      if (hidesItself) {
        timerRef.current = setTimeout(() => closeSnackbar(id), duration);
      }
    }, [timed, hidesItself, duration, closeSnackbar, id, stopTimer]);

    useEffect(() => {
      startTimer();
      return stopTimer;
    }, [startTimer, stopTimer]);

    const hold = (reason: "hover" | "focus", on: boolean) => {
      if (!timed) return;
      const wasHeld = holdRef.current.hover || holdRef.current.focus;
      holdRef.current[reason] = on;
      const isHeld = holdRef.current.hover || holdRef.current.focus;
      if (isHeld === wasHeld) return;
      if (isHeld) {
        setPaused(true);
        stopTimer();
        return;
      }
      setPaused(false);
      setRound((value) => value + 1);
      startTimer();
    };

    const closeOnClick = (event: MouseEvent<HTMLDivElement>) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest(INTERACTIVE)) return;
      const selection = window.getSelection();
      if (selection && !selection.isCollapsed && selection.toString().trim())
        return;
      closeSnackbar(id);
    };

    return (
      <SnackbarContent ref={ref} style={style} className={className}>
        <Box
          role={isCritical || severity === "error" ? "alert" : "status"}
          onMouseEnter={() => hold("hover", true)}
          onMouseLeave={() => hold("hover", false)}
          onFocus={() => hold("focus", true)}
          onBlur={(event) => {
            if (
              !event.currentTarget.contains(event.relatedTarget as Node | null)
            )
              hold("focus", false);
          }}
          onClick={closeOnClick}
          sx={{
            position: "relative",
            overflow: "hidden",
            cursor: "pointer",
            width: { xs: "100%", sm: 380 },
            maxWidth: "calc(100vw - 32px)",
            pt: "34px",
            pr: "44px",
            pb: timed ? "16px" : "14px",
            pl: "14px",
            bgcolor: "background.paper",
            backgroundImage: "none",
            border: `1px solid ${theme.palette.ui.borderMed}`,
            borderRadius: `${theme.layout.radius.surface}px`,
            boxShadow: `0 14px 30px -18px ${alpha(
              theme.palette.mode === "dark"
                ? "#000"
                : theme.palette.primary.dark,
              theme.palette.mode === "dark" ? 0.9 : 0.45,
            )}`,
          }}
        >
          <Box
            sx={{
              position: "absolute",
              top: 0,
              left: 0,
              height: 24,
              display: "inline-flex",
              alignItems: "center",
              gap: 1.5,
              pl: "10px",
              pr: "18px",
              bgcolor: tone,
              color: theme.palette.getContrastText(tone),
              fontSize: "body2.fontSize",
              fontWeight: 600,
              whiteSpace: "nowrap",
              clipPath: "polygon(0 0, 100% 0, calc(100% - 9px) 100%, 0 100%)",
            }}
          >
            <Icon sx={{ fontSize: 14 }} />
            {t(`common:notification.label.${severity}`)}
          </Box>
          <IconButton
            size="small"
            onClick={() => closeSnackbar(id)}
            aria-label={t("common:close")}
            title={t("common:close")}
            sx={{
              position: "absolute",
              top: 4,
              right: 4,
              color: "text.secondary",
              borderRadius: `${theme.layout.radius.control}px`,
            }}
          >
            <CloseIcon fontSize="small" />
          </IconButton>
          <Typography
            variant="subtitle1"
            component="div"
            sx={{
              fontWeight: 500,
              lineHeight: 1.45,
              color: "text.primary",
              overflowWrap: "anywhere",
            }}
          >
            {message}
          </Typography>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: actionNode ? "space-between" : "flex-end",
              gap: 3,
              mt: 2,
              mr: "-30px",
            }}
          >
            {actionNode && <Box sx={{ minWidth: 0 }}>{actionNode}</Box>}
            <Typography
              variant="body2"
              component="span"
              sx={{ color: "text.secondary", flexShrink: 0 }}
            >
              {timed
                ? t("common:notification.closesIn", { count: remaining })
                : t("common:notification.staysOpen")}
            </Typography>
          </Box>
          {timed && (
            <Box
              aria-hidden
              sx={{
                position: "absolute",
                left: 0,
                right: 0,
                bottom: 0,
                height: 3,
                bgcolor: theme.palette.divider,
              }}
            >
              <Box
                key={round}
                sx={{
                  height: "100%",
                  bgcolor: tone,
                  transformOrigin: "left center",
                  animation: `${drain} ${duration}ms linear forwards`,
                  animationPlayState: paused ? "paused" : "running",
                  "@media (prefers-reduced-motion: reduce)": {
                    animation: "none",
                  },
                }}
              />
            </Box>
          )}
        </Box>
      </SnackbarContent>
    );
  },
);

export const SNACKBAR_COMPONENTS = {
  default: AppSnackbar,
  success: AppSnackbar,
  info: AppSnackbar,
  warning: AppSnackbar,
  error: AppSnackbar,
};

export default AppSnackbar;
