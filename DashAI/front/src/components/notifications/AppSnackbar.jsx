import { forwardRef, useCallback, useEffect, useRef } from "react";
import PropTypes from "prop-types";
import { SnackbarContent, useSnackbar } from "notistack";
import Alert from "@mui/material/Alert";
import { useTranslation } from "react-i18next";

export const NOTIFICATION_HIDE_MS = 6000;

const SEVERITIES = ["success", "info", "warning", "error"];

export const isCriticalSnack = ({ variant, critical }) =>
  critical ?? variant === "error";

const AppSnackbar = forwardRef(function AppSnackbar(
  {
    id,
    message,
    variant,
    persist,
    autoHideDuration,
    critical,
    style,
    className,
  },
  ref,
) {
  const { closeSnackbar } = useSnackbar();
  const { t } = useTranslation(["common"]);
  const timerRef = useRef(null);
  const isCritical = isCriticalSnack({ variant, critical });
  const hidesItself = !persist && !isCritical && autoHideDuration == null;

  const stopTimer = useCallback(() => {
    clearTimeout(timerRef.current);
    timerRef.current = null;
  }, []);

  const startTimer = useCallback(() => {
    if (!hidesItself) return;
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(
      () => closeSnackbar(id),
      NOTIFICATION_HIDE_MS,
    );
  }, [hidesItself, closeSnackbar, id]);

  useEffect(() => {
    startTimer();
    return stopTimer;
  }, [startTimer, stopTimer]);

  return (
    <SnackbarContent ref={ref} style={style} className={className}>
      <Alert
        variant="filled"
        severity={SEVERITIES.includes(variant) ? variant : "info"}
        role={isCritical ? "alert" : "status"}
        onClose={() => closeSnackbar(id)}
        closeText={t("common:close")}
        onMouseEnter={stopTimer}
        onMouseLeave={startTimer}
        sx={{
          width: { xs: "100%", sm: 380 },
          maxWidth: "calc(100vw - 32px)",
          alignItems: "center",
          boxShadow: 6,
          overflowWrap: "anywhere",
        }}
      >
        {message}
      </Alert>
    </SnackbarContent>
  );
});

AppSnackbar.propTypes = {
  id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]).isRequired,
  message: PropTypes.node,
  variant: PropTypes.string,
  persist: PropTypes.bool,
  autoHideDuration: PropTypes.number,
  critical: PropTypes.bool,
  style: PropTypes.object,
  className: PropTypes.string,
};

export const SNACKBAR_COMPONENTS = {
  default: AppSnackbar,
  success: AppSnackbar,
  info: AppSnackbar,
  warning: AppSnackbar,
  error: AppSnackbar,
};

export default AppSnackbar;
