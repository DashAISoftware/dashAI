import type { ComponentType } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import { Link as RouterLink, useLocation } from "react-router-dom";
import HomeOutlinedIcon from "@mui/icons-material/HomeOutlined";
import HomeIcon from "@mui/icons-material/Home";
import DatasetOutlinedIcon from "@mui/icons-material/DatasetOutlined";
import DatasetIcon from "@mui/icons-material/Dataset";
import ScienceOutlinedIcon from "@mui/icons-material/ScienceOutlined";
import ScienceIcon from "@mui/icons-material/Science";
import AutoAwesomeOutlinedIcon from "@mui/icons-material/AutoAwesomeOutlined";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import ExtensionOutlinedIcon from "@mui/icons-material/ExtensionOutlined";
import ExtensionIcon from "@mui/icons-material/Extension";
import { useTranslation } from "react-i18next";
import DashMark from "./DashMark";
import {
  CredentialsTool,
  HardwareTool,
  LanguageTool,
  ThemeTool,
  TourTool,
  UpdatesTool,
} from "./RailTools";
import JobQueueTool from "../jobs/JobQueueTool";

interface RailModule {
  key: string;
  labelKey: string;
  to: string;
  match: (pathname: string) => boolean;
  Icon: ComponentType<SvgIconProps>;
  ActiveIcon: ComponentType<SvgIconProps>;
}

const within = (root: string) => (pathname: string) =>
  pathname.toLowerCase() === root ||
  pathname.toLowerCase().startsWith(`${root}/`);

const MODULES: RailModule[] = [
  {
    key: "home",
    labelKey: "common:home",
    to: "/app",
    match: (pathname) => pathname === "/" || /^\/app\/?$/i.test(pathname),
    Icon: HomeOutlinedIcon,
    ActiveIcon: HomeIcon,
  },
  {
    key: "data",
    labelKey: "common:data",
    to: "/app/data",
    match: within("/app/data"),
    Icon: DatasetOutlinedIcon,
    ActiveIcon: DatasetIcon,
  },
  {
    key: "models",
    labelKey: "common:models",
    to: "/app/models",
    match: within("/app/models"),
    Icon: ScienceOutlinedIcon,
    ActiveIcon: ScienceIcon,
  },
  {
    key: "generative",
    labelKey: "common:generative",
    to: "/app/generative",
    match: within("/app/generative"),
    Icon: AutoAwesomeOutlinedIcon,
    ActiveIcon: AutoAwesomeIcon,
  },
  {
    key: "plugins",
    labelKey: "common:plugins",
    to: "/app/plugins/browse",
    match: within("/app/plugins"),
    Icon: ExtensionOutlinedIcon,
    ActiveIcon: ExtensionIcon,
  },
];

export default function AppRail() {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const { pathname } = useLocation();
  const { radius, motion, dimensions } = theme.layout;

  return (
    <Box
      component="nav"
      aria-label={t("common:mainNavigation")}
      sx={{
        width: dimensions.railWidth,
        flexShrink: 0,
        height: "100%",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 0.5,
        py: 3.5,
        bgcolor: "background.box",
        borderRight: `1px solid ${theme.palette.divider}`,
        overflowY: "auto",
        overflowX: "hidden",
      }}
    >
      <ButtonBase
        component={RouterLink}
        to="/app"
        aria-label="dashAI"
        sx={{
          mb: 4,
          p: 1,
          borderRadius: `${radius.control}px`,
          color: "primary.main",
          "&:focus-visible": {
            outline: `2px solid ${theme.palette.primary.main}`,
          },
        }}
      >
        <DashMark sx={{ height: 24, width: "auto" }} />
      </ButtonBase>

      {MODULES.map(({ key, labelKey, to, match, Icon, ActiveIcon }) => {
        const active = match(pathname);
        const ShownIcon = active ? ActiveIcon : Icon;
        return (
          <ButtonBase
            key={key}
            component={RouterLink}
            to={to}
            aria-current={active ? "page" : undefined}
            sx={{
              width: 62,
              py: 1.75,
              px: 0.5,
              borderRadius: `${radius.sheet - 2}px`,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 0.75,
              color: active ? "primary.main" : "text.secondary",
              backgroundColor: active
                ? alpha(theme.palette.primary.main, 0.1)
                : "transparent",
              transition: `background-color ${motion.fast} ${motion.easing}, color ${motion.fast} ${motion.easing}`,
              "&:hover": {
                backgroundColor: active
                  ? alpha(theme.palette.primary.main, 0.14)
                  : theme.palette.ui.hover,
                color: active ? "primary.main" : "text.primary",
              },
              "&:focus-visible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: 1,
              },
            }}
          >
            <ShownIcon sx={{ fontSize: 21 }} />
            <Typography
              component="span"
              sx={{
                fontSize: 10.5,
                fontWeight: 500,
                lineHeight: 1.2,
                textAlign: "center",
                maxWidth: "100%",
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {t(labelKey)}
            </Typography>
          </ButtonBase>
        );
      })}

      <Box sx={{ flex: 1, minHeight: 16 }} />

      <JobQueueTool />
      <HardwareTool />
      <UpdatesTool />
      <CredentialsTool />
      <Box
        aria-hidden
        sx={{ width: 32, height: "1px", bgcolor: "divider", my: 2 }}
      />
      <TourTool />
      <LanguageTool />
      <ThemeTool />
    </Box>
  );
}
