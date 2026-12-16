import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentType,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  Box,
  Dialog,
  DialogContent,
  IconButton,
  InputAdornment,
  TextField,
  Tooltip,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import VpnKeyOutlinedIcon from "@mui/icons-material/VpnKeyOutlined";
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";
import VisibilityOffOutlinedIcon from "@mui/icons-material/VisibilityOffOutlined";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import { useTranslation } from "react-i18next";
import { useSnackbar } from "notistack";
import {
  authenticateCredential,
  deleteCredential,
  getCredentials,
} from "../../api/credentials";
import type { ICredential } from "../../types/credential";
import {
  setCredentialStatus as setCredentialStatusView,
  setCredentialStatuses as setCredentialStatusesView,
} from "./credentialStatus";
import DialogHeaderView from "../shared/DialogHeader";
import DashButton from "../shared/DashButton";
import Callout from "../shared/Callout";
import LoadingText from "../shared/LoadingText";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import OperationState from "../models/runResults/OperationState";
import { dialogSurfaceSx, iconTileSx } from "../../styles/surfaces";

const DialogHeader = DialogHeaderView as unknown as ComponentType<{
  id?: string;
  title: string;
  subtitle?: ReactNode;
  icon?: ReactNode;
  onClose?: () => void;
}>;

const setCredentialStatus = setCredentialStatusView as unknown as (
  name: string,
  isAuthenticated: boolean,
) => void;

const setCredentialStatuses = setCredentialStatusesView as unknown as (
  credentials: ICredential[],
) => void;

type RowError = "verify" | "remove" | null;

interface CredentialRowProps {
  credential: ICredential;
  onChanged: () => void;
  focused?: boolean;
}

function CredentialRow({
  credential,
  onChanged,
  focused = false,
}: CredentialRowProps) {
  const theme = useTheme();
  const { t } = useTranslation(["credentials"]);
  const { enqueueSnackbar } = useSnackbar();
  const inputId = useId();
  const errorId = useId();
  const errorRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [key, setKey] = useState(credential.key ?? "");
  const [showKey, setShowKey] = useState(false);
  const [action, setAction] = useState<"verify" | "remove" | null>(null);
  const [error, setError] = useState<RowError>(null);

  useEffect(() => {
    if (error) errorRef.current?.scrollIntoView({ block: "nearest" });
  }, [error]);

  useEffect(() => {
    if (!focused) return undefined;
    const frame = requestAnimationFrame(() => {
      inputRef.current?.scrollIntoView({ block: "center" });
      inputRef.current?.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(frame);
  }, [focused]);

  const authed = credential.is_authenticated;
  const busy = action !== null;
  const label = credential.display_name || credential.name;

  const handleVerify = async (event?: FormEvent) => {
    event?.preventDefault();
    if (!key || busy) return;
    setAction("verify");
    setError(null);
    try {
      const { is_authenticated: isAuthenticated } =
        await authenticateCredential(credential.name, key);
      setCredentialStatus(credential.name, isAuthenticated);
      enqueueSnackbar(t("credentials:verifySuccess"), { variant: "success" });
      onChanged();
    } catch {
      setError("verify");
    } finally {
      setAction(null);
    }
  };

  const handleRemove = async () => {
    setAction("remove");
    setError(null);
    try {
      const { is_authenticated: isAuthenticated } = await deleteCredential(
        credential.name,
      );
      setCredentialStatus(credential.name, isAuthenticated);
      setKey("");
      onChanged();
    } catch {
      setError("remove");
    } finally {
      setAction(null);
    }
  };

  const toggleLabel = showKey
    ? t("credentials:hideKey")
    : t("credentials:showKey");

  return (
    <FormSchemaFieldCard
      label={label}
      description={credential.description}
      headerRight={
        <Box
          component="span"
          sx={{
            display: "inline-flex",
            alignItems: "center",
            gap: 1.5,
            flexShrink: 0,
            fontSize: 12,
            fontWeight: 600,
            color: authed ? "success.main" : "text.secondary",
          }}
        >
          <Box
            component="span"
            aria-hidden
            sx={{
              width: 7,
              height: 7,
              flexShrink: 0,
              borderRadius: "50%",
              bgcolor: authed ? "success.main" : "text.disabled",
            }}
          />
          {authed
            ? t("credentials:authenticated")
            : t("credentials:notAuthenticated")}
        </Box>
      }
    >
      <Box
        component="form"
        onSubmit={handleVerify}
        sx={{ display: "flex", alignItems: "center", gap: 2 }}
      >
        <TextField
          id={inputId}
          inputRef={inputRef}
          size="small"
          fullWidth
          type={showKey ? "text" : "password"}
          placeholder={t("credentials:keyPlaceholder")}
          value={key}
          onChange={(event) => {
            setKey(event.target.value);
            if (error === "verify") setError(null);
          }}
          error={error === "verify"}
          autoComplete="off"
          slotProps={{
            htmlInput: {
              "aria-label": t("credentials:keyLabel", { platform: label }),
              "aria-describedby": error === "verify" ? errorId : undefined,
              spellCheck: false,
            },
            input: {
              endAdornment: (
                <InputAdornment position="end">
                  <Tooltip title={toggleLabel}>
                    <IconButton
                      size="small"
                      edge="end"
                      aria-label={toggleLabel}
                      aria-pressed={showKey}
                      onClick={() => setShowKey((value) => !value)}
                    >
                      {showKey ? (
                        <VisibilityOffOutlinedIcon fontSize="small" />
                      ) : (
                        <VisibilityOutlinedIcon fontSize="small" />
                      )}
                    </IconButton>
                  </Tooltip>
                </InputAdornment>
              ),
            },
          }}
          sx={{
            "& input": { fontFamily: '"Geist Mono", monospace', fontSize: 13 },
          }}
        />
        <DashButton
          type="submit"
          tone="primary"
          disabled={!key || action === "remove"}
          loading={action === "verify"}
        >
          {t("credentials:verify")}
        </DashButton>
        {authed && (
          <DashButton
            tone="text"
            onClick={handleRemove}
            disabled={action === "verify"}
            loading={action === "remove"}
            startIcon={<DeleteOutlineIcon />}
            sx={{ color: "error.main", px: "10px" }}
          >
            {t("credentials:remove")}
          </DashButton>
        )}
      </Box>
      {error && (
        <Box
          ref={errorRef}
          id={errorId}
          role="alert"
          sx={{ mt: 2.5, scrollMarginBlock: "16px" }}
        >
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineRoundedIcon}
            title={
              error === "verify"
                ? t("credentials:verifyError")
                : t("credentials:removeError")
            }
            sx={{ py: 2.5 }}
          />
        </Box>
      )}
    </FormSchemaFieldCard>
  );
}

interface CredentialsDialogProps {
  open: boolean;
  onClose: () => void;
  focusName?: string | null;
}

export default function CredentialsDialog({
  open,
  onClose,
  focusName = null,
}: CredentialsDialogProps) {
  const theme = useTheme();
  const { t } = useTranslation(["credentials", "common"]);
  const titleId = useId();
  const [credentials, setCredentials] = useState<ICredential[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");

  const refresh = useCallback(async () => {
    try {
      const data = await getCredentials();
      const list = Array.isArray(data) ? data : [];
      setCredentials(list);
      setCredentialStatuses(list);
      setState("ready");
    } catch {
      setState((current) => (current === "ready" ? current : "failed"));
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    setState((current) => (current === "ready" ? current : "loading"));
    refresh();
  }, [open, refresh]);

  const retry = () => {
    setState("loading");
    refresh();
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      aria-labelledby={titleId}
      slotProps={{ paper: { sx: dialogSurfaceSx(theme) } }}
    >
      <DialogHeader
        id={titleId}
        title={t("credentials:title")}
        subtitle={t("credentials:subtitle")}
        icon={
          <Box sx={iconTileSx(theme, theme.palette.primary.main, 36)}>
            <VpnKeyOutlinedIcon sx={{ fontSize: 19 }} />
          </Box>
        }
        onClose={onClose}
      />
      <DialogContent sx={{ px: 6, pb: 6 }}>
        {state === "loading" && credentials.length === 0 && (
          <OperationState kind="loading">
            <LoadingText>{t("common:loading")}</LoadingText>
          </OperationState>
        )}
        {state === "failed" && (
          <OperationState
            kind="failed"
            detail={
              <DashButton tone="secondary" onClick={retry}>
                {t("common:retry")}
              </DashButton>
            }
          >
            {t("credentials:loadError")}
          </OperationState>
        )}
        {state === "ready" && credentials.length === 0 && (
          <OperationState kind="empty">{t("credentials:empty")}</OperationState>
        )}
        {credentials.length > 0 && (
          <Box sx={{ display: "flex", flexDirection: "column", gap: 2.5 }}>
            {credentials.map((credential) => (
              <CredentialRow
                key={credential.name}
                credential={credential}
                onChanged={refresh}
                focused={open && credential.name === focusName}
              />
            ))}
          </Box>
        )}
      </DialogContent>
    </Dialog>
  );
}
