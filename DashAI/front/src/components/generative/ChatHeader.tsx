import {
  useState,
  useContext,
  type ComponentType,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Box, IconButton, InputBase, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import EditOutlinedIcon from "@mui/icons-material/EditOutlined";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import HistoryRoundedIcon from "@mui/icons-material/HistoryRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import IosShareRoundedIcon from "@mui/icons-material/IosShareRounded";
import MemoryRoundedIcon from "@mui/icons-material/MemoryRounded";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { iconTileSx } from "../../styles/surfaces";
import { ThreePanelLayoutContext } from "../threeSectionLayout/panels/ThreePanelLayoutContext";
import { WORKFLOW_ENTRY_POINTS as WORKFLOW_ENTRY_POINTS_JS } from "./workflowEntryPoints";
import { INFERENCE_WORKFLOW_NAME } from "../../constants/generativeWorkflows";
import { useTaskDisplayName as useTaskDisplayNameJs } from "../../hooks/generative/useTaskDisplayName";
import ModelSwitcher from "./ModelSwitcher";
import ParamStrip, { type StripParam } from "./ParamStrip";
import InfoSessionModal from "./InfoSessionModal";
import SessionHistoryModal from "./SessionHistoryModal";
import ExportGenerativeSessionDialog from "./ExportGenerativeSessionDialog";
import {
  propertyLabel,
  useGenerativeSlice,
  type GenerativeSession,
  type HistoryEvent,
  type SchemaProperty,
} from "./generativeTypes";

const WORKFLOW_ENTRY_POINTS = WORKFLOW_ENTRY_POINTS_JS as unknown as Record<
  string,
  { Icon: ComponentType<SvgIconProps> }
>;
const useTaskDisplayName = useTaskDisplayNameJs as unknown as (
  name?: string | null,
) => string;

const DEVICE_KEY = "device";

interface LayoutSlice {
  rightBarVisible?: boolean;
  handleToggleRight?: () => void;
}

interface ChatHeaderProps {
  session: GenerativeSession | null;
  isRAG: boolean;
  history: HistoryEvent[];
  schemaProperties?: Record<string, SchemaProperty> | null;
  onModelChanged: () => void;
  onRenamed: () => void;
}

export function formatParamValue(value: unknown, t: TFunction): string {
  if (value === null || value === undefined || value === "")
    return t("common:none");
  if (typeof value === "boolean") return t(value ? "common:yes" : "common:no");
  if (Array.isArray(value)) return value.map(String).join(", ");
  if (typeof value === "object") {
    const component = (value as { component?: unknown }).component;
    if (typeof component === "string") return component;
    try {
      return JSON.stringify(value);
    } catch {
      return String(value);
    }
  }
  return String(value);
}

function Pill({
  children,
  icon,
  title,
  shrink = false,
}: {
  children: ReactNode;
  icon?: ReactNode;
  title?: string;
  shrink?: boolean;
}) {
  const theme = useTheme();
  return (
    <Box
      component="span"
      title={title}
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1,
        height: 22,
        px: 2,
        maxWidth: 220,
        minWidth: shrink ? 0 : "auto",
        flexShrink: shrink ? 1 : 0,
        borderRadius: `${theme.layout.radius.pill}px`,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        fontSize: 11.5,
        color: "text.secondary",
        whiteSpace: "nowrap",
        "& svg": { fontSize: 13 },
      }}
    >
      {icon}
      <Box
        component="span"
        sx={{ overflow: "hidden", textOverflow: "ellipsis" }}
      >
        {children}
      </Box>
    </Box>
  );
}

function HeaderIconButton({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: ReactNode;
}) {
  const theme = useTheme();
  return (
    <Tooltip title={label}>
      <IconButton
        aria-label={label}
        onClick={onClick}
        sx={{
          width: 34,
          height: 34,
          flexShrink: 0,
          borderRadius: `${theme.layout.radius.control}px`,
          border: `1px solid ${theme.palette.ui.borderMed}`,
          color: "text.secondary",
          "& svg": { fontSize: 19 },
          "&:hover": {
            color: "primary.main",
            borderColor: alpha(theme.palette.primary.main, 0.55),
          },
        }}
      >
        {children}
      </IconButton>
    </Tooltip>
  );
}

export default function ChatHeader({
  session,
  isRAG,
  history,
  schemaProperties,
  onModelChanged,
  onRenamed,
}: ChatHeaderProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative", "common", "models"]);
  const { editSession } = useGenerativeSlice();
  const layout = useContext(ThreePanelLayoutContext) as LayoutSlice | null;
  const taskLabel = useTaskDisplayName(session?.task_name);
  const workflowLabel = useTaskDisplayName(session?.workflow_name);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [dialog, setDialog] = useState<"info" | "history" | "export" | null>(
    null,
  );

  const workflowName = session?.workflow_name ?? INFERENCE_WORKFLOW_NAME;
  const TileIcon = (
    WORKFLOW_ENTRY_POINTS[workflowName] ??
    WORKFLOW_ENTRY_POINTS[INFERENCE_WORKFLOW_NAME]
  ).Icon;
  const parameters = session?.parameters ?? {};
  const device = parameters[DEVICE_KEY];

  const orderedKeys = [
    ...Object.keys(schemaProperties ?? {}).filter((key) => key in parameters),
    ...Object.keys(parameters).filter(
      (key) => !(key in (schemaProperties ?? {})),
    ),
  ].filter((key) => key !== DEVICE_KEY);
  const stripParams: StripParam[] = orderedKeys.map((key) => ({
    key,
    label: propertyLabel(key, schemaProperties?.[key]),
    value: formatParamValue(parameters[key], t),
  }));

  const startEditing = () => {
    setDraft(session?.name ?? "");
    setEditing(true);
  };

  const saveName = async () => {
    const name = draft.trim();
    if (!session || !name || name === session.name) {
      setEditing(false);
      return;
    }
    setSaving(true);
    try {
      await editSession(session.id, name);
      setEditing(false);
      onRenamed();
    } catch {
      return;
    } finally {
      setSaving(false);
    }
  };

  const onNameKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      void saveName();
    } else if (event.key === "Escape") {
      event.preventDefault();
      setEditing(false);
    }
  };

  const editParameters = () => {
    const focusFirst = () =>
      document
        .querySelector<HTMLElement>(
          '[data-tour="parameters-right-panel"] input, [data-tour="parameters-right-panel"] [role="combobox"]',
        )
        ?.focus();
    if (layout && layout.rightBarVisible === false) {
      layout.handleToggleRight?.();
      setTimeout(focusFirst, 340);
    } else {
      focusFirst();
    }
  };

  const name = session?.name || t("generative:label.untitledSession");

  return (
    <Box sx={{ width: "100%", flexShrink: 0 }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 3,
          px: 4,
          py: 3.5,
          minWidth: 0,
        }}
      >
        <Box sx={iconTileSx(theme, theme.palette.primary.main, 38)}>
          <TileIcon sx={{ fontSize: 20 }} />
        </Box>
        <Box sx={{ flex: 1, minWidth: 0, containerType: "inline-size" }}>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1.5,
              minWidth: 0,
              minHeight: 30,
            }}
          >
            {editing ? (
              <>
                <InputBase
                  autoFocus
                  value={draft}
                  disabled={saving}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={onNameKey}
                  inputProps={{
                    "aria-label": t("generative:label.sessionName"),
                  }}
                  sx={{
                    flex: "0 1 360px",
                    minWidth: 120,
                    height: 30,
                    px: 2,
                    fontSize: 15,
                    fontWeight: 600,
                    borderRadius: `${theme.layout.radius.control}px`,
                    border: `1px solid ${theme.palette.primary.main}`,
                    boxShadow: `0 0 0 3px ${alpha(theme.palette.primary.main, 0.14)}`,
                  }}
                />
                <Tooltip title={t("common:save")}>
                  <IconButton
                    size="small"
                    aria-label={t("common:save")}
                    onClick={() => void saveName()}
                    disabled={saving}
                  >
                    <CheckRoundedIcon sx={{ fontSize: 18 }} />
                  </IconButton>
                </Tooltip>
                <Tooltip title={t("common:cancel")}>
                  <IconButton
                    size="small"
                    aria-label={t("common:cancel")}
                    onClick={() => setEditing(false)}
                    disabled={saving}
                  >
                    <CloseRoundedIcon sx={{ fontSize: 18 }} />
                  </IconButton>
                </Tooltip>
              </>
            ) : (
              <>
                <Typography
                  component="h1"
                  noWrap
                  title={name}
                  sx={{
                    fontSize: 17,
                    fontWeight: 700,
                    letterSpacing: "-0.01em",
                    flexShrink: 1,
                    minWidth: 0,
                  }}
                >
                  {name}
                </Typography>
                {session && (
                  <Tooltip title={t("generative:chat.rename")}>
                    <IconButton
                      size="small"
                      aria-label={t("generative:chat.rename")}
                      onClick={startEditing}
                      sx={{ color: "text.secondary", flexShrink: 0 }}
                    >
                      <EditOutlinedIcon sx={{ fontSize: 16 }} />
                    </IconButton>
                  </Tooltip>
                )}
                {session?.description && (
                  <Typography
                    noWrap
                    title={session.description}
                    sx={{
                      display: "none",
                      fontSize: 13,
                      color: "text.secondary",
                      minWidth: 0,
                      flex: "1 1 0",
                      "@container (min-width: 420px)": { display: "block" },
                    }}
                  >
                    {session.description}
                  </Typography>
                )}
              </>
            )}
          </Box>
          {session && (
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1.5,
                mt: 1,
                minWidth: 0,
                overflow: "hidden",
              }}
            >
              {!isRAG && <Pill title={taskLabel}>{taskLabel}</Pill>}
              <Pill title={workflowLabel}>{workflowLabel}</Pill>
              {device != null && device !== "" && (
                <Pill
                  shrink
                  icon={<MemoryRoundedIcon />}
                  title={`${t("generative:chat.device")} ${String(device)}`}
                >
                  {String(device)}
                </Pill>
              )}
            </Box>
          )}
        </Box>
        {session && !isRAG && (
          <ModelSwitcher
            sessionId={session.id}
            taskName={session.task_name}
            currentModelName={session.model_name}
            onChanged={onModelChanged}
          />
        )}
        {session && (
          <Box sx={{ display: "flex", gap: 1, flexShrink: 0 }}>
            {!isRAG && (
              <HeaderIconButton
                label={t("generative:chat.history")}
                onClick={() => setDialog("history")}
              >
                <HistoryRoundedIcon />
              </HeaderIconButton>
            )}
            <HeaderIconButton
              label={t("generative:label.sessionInformation")}
              onClick={() => setDialog("info")}
            >
              <InfoOutlinedIcon />
            </HeaderIconButton>
            <HeaderIconButton
              label={t("generative:chat.export")}
              onClick={() => setDialog("export")}
            >
              <IosShareRoundedIcon />
            </HeaderIconButton>
          </Box>
        )}
      </Box>

      {!isRAG && session ? (
        <ParamStrip params={stripParams} onEdit={editParameters} />
      ) : (
        <Box sx={{ borderBottom: `1px solid ${theme.palette.divider}` }} />
      )}

      {session && (
        <>
          <InfoSessionModal
            sessionData={session}
            open={dialog === "info"}
            onClose={() => setDialog(null)}
          />
          <SessionHistoryModal
            historyChanges={history}
            taskName={session.task_name}
            open={dialog === "history"}
            setOpen={(open: boolean) => setDialog(open ? "history" : null)}
          />
          <ExportGenerativeSessionDialog
            open={dialog === "export"}
            sessionId={session.id}
            onClose={() => setDialog(null)}
          />
        </>
      )}
    </Box>
  );
}
