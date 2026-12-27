import {
  lazy,
  Suspense,
  useCallback,
  useContext,
  useEffect,
  useState,
  type MouseEvent,
} from "react";
import { Box, ListSubheader, Menu, MenuItem, Popover } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import MonitorHeartOutlinedIcon from "@mui/icons-material/MonitorHeartOutlined";
import SystemUpdateAltOutlinedIcon from "@mui/icons-material/SystemUpdateAltOutlined";
import VpnKeyOutlinedIcon from "@mui/icons-material/VpnKeyOutlined";
import HelpOutlineIcon from "@mui/icons-material/HelpOutline";
import TranslateIcon from "@mui/icons-material/Translate";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import DarkModeOutlinedIcon from "@mui/icons-material/DarkModeOutlined";
import LightModeOutlinedIcon from "@mui/icons-material/LightModeOutlined";
import { useTranslation } from "react-i18next";
import RailButton from "./RailButton";
import HardwareMonitorPanel from "../hardware/HardwareMonitorPanel";
import CredentialsDialog from "../credentials/CredentialsDialog";
import { useHardwareMonitor } from "../../hooks/useHardwareMonitor";
import { useTourRegistry } from "../../contexts/TourRegistryContext";
import { ColorModeContext } from "../../contexts/ThemeContext";
import { getUpdateCheck, type UpdateInfo } from "../../api/system";
import { floatingPanelSx as floatingPanelSxJs } from "../../styles/surfaces";

const UpdatesDialog = lazy(() => import("../updates/UpdatesDialog"));

const floatingPanelSx = floatingPanelSxJs as unknown as (
  theme: Theme,
) => SxProps<Theme>;

interface ActiveTour {
  disabled?: boolean;
  disabledMessage?: string;
  resetTour: () => void;
  startTour: () => void;
}

interface TourRegistry {
  getActive: () => ActiveTour | null;
  subscribe: (listener: () => void) => () => void;
}

const NOOP_REGISTRY: TourRegistry = {
  getActive: () => null,
  subscribe: () => () => {},
};

export const LANGUAGES = [
  { code: "es", name: "Español" },
  { code: "en", name: "English" },
  { code: "pt", name: "Português" },
  { code: "de", name: "Deutsch" },
  { code: "zh", name: "中文" },
] as const;

const besideRail = {
  anchorOrigin: { vertical: "bottom", horizontal: "right" },
  transformOrigin: { vertical: "bottom", horizontal: "left" },
} as const;

const besideRailPaper = (theme: Theme, extra: SxProps<Theme> = {}) => ({
  paper: { sx: [floatingPanelSx(theme), { ml: 2 }, extra] as SxProps<Theme> },
});

export function HardwareTool() {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const open = Boolean(anchorEl);
  const { stats, connected } = useHardwareMonitor(open);

  return (
    <>
      <RailButton
        label={t("common:hardwareMonitor.title")}
        icon={<MonitorHeartOutlinedIcon />}
        onClick={(event: MouseEvent<HTMLButtonElement>) =>
          setAnchorEl(event.currentTarget)
        }
        active={open}
        popupOpen={open}
      />
      <Popover
        open={open}
        anchorEl={anchorEl}
        onClose={() => setAnchorEl(null)}
        {...besideRail}
        slotProps={besideRailPaper(theme)}
      >
        <HardwareMonitorPanel stats={stats} connected={connected} />
      </Popover>
    </>
  );
}

export function UpdatesTool() {
  const { t } = useTranslation(["updates"]);
  const [open, setOpen] = useState(false);
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [checking, setChecking] = useState(true);

  const check = useCallback(() => {
    setChecking(true);
    getUpdateCheck()
      .then((result) => setInfo(result))
      .catch(() => setInfo(null))
      .finally(() => setChecking(false));
  }, []);

  useEffect(() => {
    check();
  }, [check]);

  const updateAvailable = Boolean(info?.update_available);

  return (
    <>
      <RailButton
        label={t("updates:title")}
        tooltip={
          updateAvailable
            ? t("updates:updateAvailableTooltip", {
                version: info?.latest_version,
              })
            : t("updates:title")
        }
        icon={<SystemUpdateAltOutlinedIcon />}
        onClick={() => setOpen(true)}
        badge={updateAvailable}
        active={open}
      />
      <Suspense fallback={null}>
        <UpdatesDialog
          open={open}
          onClose={() => setOpen(false)}
          info={info}
          checking={checking}
          onCheck={check}
        />
      </Suspense>
    </>
  );
}

export function CredentialsTool() {
  const { t } = useTranslation(["credentials"]);
  const [open, setOpen] = useState(false);

  return (
    <>
      <RailButton
        label={t("credentials:title")}
        icon={<VpnKeyOutlinedIcon />}
        onClick={() => setOpen(true)}
        active={open}
      />
      <CredentialsDialog open={open} onClose={() => setOpen(false)} />
    </>
  );
}

export function TourTool() {
  const { t } = useTranslation(["common"]);
  const registry =
    (useTourRegistry() as unknown as TourRegistry | null) ?? NOOP_REGISTRY;
  const [active, setActive] = useState<ActiveTour | null>(() =>
    registry.getActive(),
  );

  useEffect(() => {
    setActive(registry.getActive());
    return registry.subscribe(() => setActive(registry.getActive()));
  }, [registry]);

  const disabled = !active || Boolean(active.disabled);
  const tooltip = !active
    ? t("common:noTourAvailable")
    : active.disabled
      ? active.disabledMessage || t("common:tourNotAvailable")
      : t("common:startTour");

  return (
    <RailButton
      label={t("common:startTour")}
      tooltip={tooltip}
      icon={<HelpOutlineIcon />}
      disabled={disabled}
      onClick={() => {
        if (active && !active.disabled) {
          active.resetTour();
          active.startTour();
        }
      }}
    />
  );
}

export function LanguageTool() {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["common"]);
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const open = Boolean(anchorEl);
  const current = i18n.language.split("-")[0];

  return (
    <>
      <RailButton
        label={t("common:language")}
        icon={<TranslateIcon />}
        corner={current}
        onClick={(event: MouseEvent<HTMLButtonElement>) =>
          setAnchorEl(event.currentTarget)
        }
        active={open}
        popupOpen={open}
      />
      <Menu
        anchorEl={anchorEl}
        open={open}
        onClose={() => setAnchorEl(null)}
        {...besideRail}
        slotProps={{
          ...besideRailPaper(theme, { minWidth: 184 }),
          list: { dense: true, "aria-label": t("common:language") },
        }}
      >
        <ListSubheader
          disableSticky
          sx={{
            px: 3,
            pt: 1,
            pb: 0.5,
            lineHeight: "28px",
            bgcolor: "transparent",
            color: "text.primary",
            fontSize: "subtitle2.fontSize",
            fontWeight: 700,
          }}
        >
          {t("common:language")}
        </ListSubheader>
        {LANGUAGES.map((language) => {
          const selected = language.code === current;
          return (
            <MenuItem
              key={language.code}
              selected={selected}
              role="menuitemradio"
              aria-checked={selected}
              lang={language.code}
              onClick={() => {
                i18n.changeLanguage(language.code);
                setAnchorEl(null);
              }}
              sx={{ gap: 2, fontSize: "subtitle2.fontSize", minHeight: 34 }}
            >
              <Box sx={{ width: 18, display: "flex" }}>
                {selected && (
                  <CheckRoundedIcon
                    sx={{ fontSize: 17, color: "primary.main" }}
                  />
                )}
              </Box>
              <Box component="span" sx={{ flex: 1, minWidth: 0 }}>
                {language.name}
              </Box>
              <Box
                component="span"
                aria-hidden
                sx={{
                  fontFamily: "fontFamilyMono",
                  fontSize: "sectionLabel.fontSize",
                  letterSpacing: "0.06em",
                  textTransform: "uppercase",
                  color: "text.secondary",
                }}
              >
                {language.code}
              </Box>
            </MenuItem>
          );
        })}
      </Menu>
    </>
  );
}

export function ThemeTool() {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const colorMode = useContext(ColorModeContext);
  const dark = theme.palette.mode === "dark";
  const label = dark
    ? t("common:switchToLightMode")
    : t("common:switchToDarkMode");

  return (
    <RailButton
      label={label}
      icon={dark ? <LightModeOutlinedIcon /> : <DarkModeOutlinedIcon />}
      onClick={colorMode.toggleColorMode}
    />
  );
}
