import type { ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme, type Theme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import { Link as RouterLink } from "react-router-dom";
import { useTranslation } from "react-i18next";
import FileUploadIcon from "@mui/icons-material/FileUpload";
import ScienceIcon from "@mui/icons-material/Science";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import ExtensionIcon from "@mui/icons-material/Extension";
import ArrowForwardIcon from "@mui/icons-material/ArrowForward";
import DocsIcon from "@mui/icons-material/DescriptionOutlined";
import TutorialsIcon from "@mui/icons-material/SchoolOutlined";
import GitHubIcon from "@mui/icons-material/GitHub";
import WebsiteIcon from "@mui/icons-material/LanguageOutlined";
import DiscordIcon from "@mui/icons-material/ChatBubbleOutlineOutlined";
import MailingListIcon from "@mui/icons-material/CampaignOutlined";
import MailIcon from "@mui/icons-material/MailOutlineOutlined";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import { TourProvider } from "../../components/tour/TourProvider";
import { TOUR_KEYS } from "../../constants/tours";
import DashMark from "../../components/shell/DashMark";
import { iconTileSx } from "../../styles/surfaces";
import { DASH_HOVER_PARENT, dashButtonSx } from "../../styles/dashButton";

type AccentName = "amber" | "teal" | "purple" | "coral";

interface HomePath {
  key: string;
  to: string;
  nameKey: string;
  pathKey: string;
  descriptionKey: string;
  tagKey: string;
  chipKeys: string[];
  accent: AccentName;
  Icon: ComponentType<SvgIconProps>;
  tourAttr: string;
  primary?: boolean;
}

interface HomeLink {
  key: string;
  href: string;
  Icon: ComponentType<SvgIconProps>;
}

const PATHS: HomePath[] = [
  {
    key: "data",
    to: "/app/data",
    nameKey: "common:data",
    pathKey: "home:path.data",
    descriptionKey: "home:description.datasets",
    tagKey: "home:tag.beginner",
    chipKeys: [
      "home:chip.dataImport",
      "home:chip.dataCleaning",
      "home:chip.dataTransformation",
      "home:chip.exploreConvertData",
    ],
    accent: "amber",
    Icon: FileUploadIcon,
    tourAttr: "datasets-button",
    primary: true,
  },
  {
    key: "models",
    to: "/app/models",
    nameKey: "common:models",
    pathKey: "home:path.models",
    descriptionKey: "home:description.models",
    tagKey: "home:tag.beginner",
    chipKeys: [
      "home:chip.modelComparison",
      "home:chip.tabularClassification",
      "home:chip.textClassification",
      "home:chip.translation",
      "home:chip.regression",
    ],
    accent: "teal",
    Icon: ScienceIcon,
    tourAttr: "models-button",
  },
  {
    key: "generative",
    to: "/app/generative",
    nameKey: "common:generative",
    pathKey: "home:path.generative",
    descriptionKey: "home:description.generative",
    tagKey: "home:tag.advanced",
    chipKeys: [
      "home:chip.inference",
      "home:chip.parameterConfig",
      "home:chip.generativeTasks",
      "home:chip.contentGeneration",
    ],
    accent: "purple",
    Icon: AutoAwesomeIcon,
    tourAttr: "generative-button",
  },
];

const PLUGIN_CHIPS = [
  "home:chip.installation",
  "home:chip.extensions",
  "home:chip.customIntegrations",
];

const LINK_GROUPS: { labelKey: string; links: HomeLink[] }[] = [
  {
    labelKey: "home:label.resources",
    links: [
      {
        key: "documentation",
        href: "https://docs.dash-ai.com/",
        Icon: DocsIcon,
      },
      {
        key: "tutorials",
        href: "https://docs.dash-ai.com/learn/tutorials/upload-dataset",
        Icon: TutorialsIcon,
      },
      {
        key: "github",
        href: "https://github.com/DashAISoftware/DashAI",
        Icon: GitHubIcon,
      },
      { key: "website", href: "https://www.dash-ai.com", Icon: WebsiteIcon },
    ],
  },
  {
    labelKey: "home:label.community",
    links: [
      {
        key: "discord",
        href: "https://discord.gg/n9y2hEjFng",
        Icon: DiscordIcon,
      },
      {
        key: "mailingList",
        href: "https://groups.google.com/g/dashai-updates",
        Icon: MailingListIcon,
      },
      {
        key: "directMail",
        href: "mailto:dashai.nocode@gmail.com",
        Icon: MailIcon,
      },
    ],
  },
];

const sheetLinkSx = (theme: Theme) => ({
  position: "relative" as const,
  display: "flex",
  minWidth: 0,
  textDecoration: "none",
  color: "inherit",
  backgroundColor: theme.palette.background.paper,
  border: `1px solid ${theme.palette.ui.borderMed}`,
  borderRadius: `${theme.layout.radius.sheet}px`,
  transition: `border-color ${theme.layout.motion.base} ${theme.layout.motion.easing}, transform ${theme.layout.motion.base} ${theme.layout.motion.easing}, box-shadow ${theme.layout.motion.base} ${theme.layout.motion.easing}`,
  "&:hover": {
    borderColor: alpha(theme.palette.primary.main, 0.5),
    transform: "translateY(-2px)",
    boxShadow: `0 12px 26px -16px ${alpha(
      theme.palette.primary.dark,
      theme.palette.mode === "dark" ? 0.9 : 0.45,
    )}`,
  },
  "&:focus-visible": {
    outline: `2px solid ${theme.palette.primary.main}`,
    outlineOffset: 2,
  },
});

function SlantDash({
  tone,
  width = 9,
  height = 3,
}: {
  tone: string;
  width?: number;
  height?: number;
}) {
  const theme = useTheme();
  return (
    <Box
      component="span"
      aria-hidden
      sx={{
        display: "inline-block",
        width,
        height,
        flexShrink: 0,
        borderRadius: "1px",
        backgroundColor: tone,
        transform: `skewY(${theme.layout.dash.slope})`,
      }}
    />
  );
}

function TagPill({ label, tone }: { label: string; tone: string }) {
  return (
    <Box
      component="span"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        height: 20,
        px: 2,
        borderRadius: 999,
        border: `1px solid ${alpha(tone, 0.35)}`,
        color: tone,
        fontSize: 11,
        fontWeight: 500,
        whiteSpace: "nowrap",
      }}
    >
      {label}
    </Box>
  );
}

function PathTile({ path }: { path: HomePath }) {
  const theme = useTheme();
  const { t } = useTranslation(["home", "common"]);
  const tone = theme.palette.accent[path.accent];
  const { Icon } = path;

  return (
    <Box
      component={RouterLink}
      to={path.to}
      data-tour={path.tourAttr}
      className={DASH_HOVER_PARENT}
      sx={[
        sheetLinkSx(theme),
        { flexDirection: "column", p: "22px 20px 20px" },
      ]}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 2.5, mb: 4 }}>
        <Box sx={iconTileSx(theme, tone, 38)}>
          <Icon sx={{ fontSize: 21 }} />
        </Box>
        <Typography
          component="span"
          sx={{ fontWeight: 600, color: "text.secondary", fontSize: 14 }}
        >
          {t(path.nameKey)}
        </Typography>
        <TagPill label={t(path.tagKey)} tone={tone} />
        <Box
          aria-hidden
          sx={{ ml: "auto", display: "flex", alignItems: "center", gap: 1.25 }}
        >
          {[
            [48, 1],
            [28, 0.55],
            [16, 0.3],
          ].map(([width, opacity]) => (
            <Box
              key={width}
              component="span"
              sx={{
                display: "block",
                width,
                height: 6,
                borderRadius: "2px",
                backgroundColor: tone,
                opacity,
                transform: `skewY(${theme.layout.dash.slope})`,
              }}
            />
          ))}
        </Box>
      </Box>
      <Typography
        component="h2"
        sx={{ fontSize: 19, fontWeight: 700, color: "text.primary" }}
      >
        {t(path.pathKey)}
      </Typography>
      <Typography
        sx={{ color: "text.secondary", mt: 1.5, minHeight: 40, fontSize: 14 }}
      >
        {t(path.descriptionKey)}
      </Typography>
      <Box component="ul" sx={{ listStyle: "none", p: 0, m: 0, mt: 1 }}>
        {path.chipKeys.map((chipKey) => (
          <Box
            component="li"
            key={chipKey}
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 2,
              mt: 1.75,
              fontSize: 13,
              color: "text.secondary",
            }}
          >
            <SlantDash tone={tone} />
            {t(chipKey)}
          </Box>
        ))}
      </Box>
      <Box sx={{ flex: 1, minHeight: 20 }} />
      <Box>
        <Box
          component="span"
          sx={dashButtonSx(theme, path.primary ? "primary" : "secondary")}
        >
          {t("home:button.start")}
          <ArrowForwardIcon />
        </Box>
      </Box>
    </Box>
  );
}

function PluginsStrip() {
  const theme = useTheme();
  const { t } = useTranslation(["home"]);
  const tone = theme.palette.accent.coral;

  return (
    <Box
      component={RouterLink}
      to="/app/plugins/browse"
      data-tour="plugins-button"
      className={DASH_HOVER_PARENT}
      sx={[
        sheetLinkSx(theme),
        {
          alignItems: "center",
          gap: 4,
          px: 5,
          py: 4,
          flexWrap: { xs: "wrap", md: "nowrap" },
        },
      ]}
    >
      <Box sx={iconTileSx(theme, tone, 38)}>
        <ExtensionIcon sx={{ fontSize: 21 }} />
      </Box>
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 2.5,
            flexWrap: "wrap",
          }}
        >
          <Typography component="h2" sx={{ fontWeight: 700, fontSize: 14.5 }}>
            {t("home:plugins.title")}
          </Typography>
          <TagPill label={t("home:tag.advanced")} tone={tone} />
        </Box>
        <Typography sx={{ color: "text.secondary", fontSize: 13.5, mt: 0.5 }}>
          {t("home:description.plugins")}
        </Typography>
        <Box
          component="ul"
          sx={{
            listStyle: "none",
            p: 0,
            m: 0,
            mt: 1.5,
            display: "flex",
            flexWrap: "wrap",
            columnGap: 4,
            rowGap: 1,
          }}
        >
          {PLUGIN_CHIPS.map((chipKey) => (
            <Box
              component="li"
              key={chipKey}
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 2,
                fontSize: 12.5,
                color: "text.secondary",
              }}
            >
              <SlantDash tone={tone} />
              {t(chipKey)}
            </Box>
          ))}
        </Box>
      </Box>
      <Box component="span" sx={dashButtonSx(theme, "text")}>
        {t("home:button.browsePlugins")}
        <ArrowForwardIcon />
      </Box>
    </Box>
  );
}

function LinkPills() {
  const theme = useTheme();
  const { t } = useTranslation(["home"]);

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 2.5 }}>
      {LINK_GROUPS.map((group) => (
        <Box
          key={group.labelKey}
          component="section"
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 2.5,
            flexWrap: "wrap",
          }}
        >
          <Box
            sx={{
              width: 118,
              display: "flex",
              alignItems: "center",
              gap: 2,
              flexShrink: 0,
            }}
          >
            <SlantDash
              tone={theme.palette.primary.main}
              width={14}
              height={4}
            />
            <Typography
              variant="sectionLabel"
              component="h2"
              color="text.secondary"
              sx={{ m: 0 }}
            >
              {t(group.labelKey)}
            </Typography>
          </Box>
          {group.links.map(({ key, href, Icon }) => {
            const external = href.startsWith("http");
            return (
              <Box
                key={key}
                component="a"
                href={href}
                target={external ? "_blank" : undefined}
                rel={external ? "noopener noreferrer" : undefined}
                sx={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 1.5,
                  height: 30,
                  px: 3,
                  borderRadius: 999,
                  border: `1px solid ${theme.palette.ui.borderMed}`,
                  backgroundColor: "background.paper",
                  color: "text.secondary",
                  fontSize: 12.5,
                  fontWeight: 500,
                  textDecoration: "none",
                  transition: `border-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}, color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
                  "& .ext": { opacity: 0, transition: "opacity 120ms" },
                  "&:hover, &:focus-visible": {
                    borderColor: theme.palette.primary.main,
                    color: theme.palette.primary.main,
                    "& .ext": { opacity: 1 },
                  },
                  "&:focus-visible": {
                    outline: `2px solid ${theme.palette.primary.main}`,
                    outlineOffset: 2,
                  },
                }}
              >
                <Icon sx={{ fontSize: 15 }} />
                {t(`home:link.${key}`)}
                {external && (
                  <OpenInNewIcon className="ext" sx={{ fontSize: 12 }} />
                )}
              </Box>
            );
          })}
        </Box>
      ))}
    </Box>
  );
}

function HomeBackground() {
  const theme = useTheme();
  return (
    <Box
      aria-hidden
      sx={{
        position: "absolute",
        inset: 0,
        overflow: "hidden",
        pointerEvents: "none",
        zIndex: 0,
        background:
          "radial-gradient(1100px 440px at 82% -12%, rgba(44,122,255,0.07), transparent 60%), radial-gradient(820px 360px at -5% 115%, rgba(44,122,255,0.06), transparent 60%)",
      }}
    >
      <DashMark
        sx={{
          position: "absolute",
          top: -90,
          right: -70,
          width: 460,
          height: "auto",
          opacity: 0.05,
          transform: "rotate(-8deg)",
          color:
            theme.palette.mode === "dark"
              ? theme.palette.primary.light
              : theme.palette.primary.main,
        }}
      />
    </Box>
  );
}

export default function Home() {
  const { t } = useTranslation(["home"]);

  return (
    <TourProvider tourKey={TOUR_KEYS.HOME}>
      <Box
        sx={{
          position: "relative",
          minHeight: "100%",
          bgcolor: "background.box",
          display: "flex",
        }}
      >
        <HomeBackground />
        <Box
          sx={{
            position: "relative",
            zIndex: 1,
            flex: 1,
            minWidth: 0,
            px: { xs: 4, md: 6 },
            py: 6,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            gap: 4.5,
          }}
        >
          <Box sx={{ px: 2 }}>
            <Typography
              component="h1"
              sx={{
                fontSize: { xs: 26, md: 32 },
                fontWeight: 700,
                letterSpacing: "-0.02em",
                color: "text.primary",
              }}
            >
              {t("home:hero.title")}
            </Typography>
            <Typography sx={{ color: "text.secondary", fontSize: 15, mt: 1 }}>
              {t("home:hero.subtitle")}
            </Typography>
          </Box>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "1fr",
                md: "repeat(3, minmax(0, 1fr))",
              },
              gap: 4,
            }}
          >
            {PATHS.map((path) => (
              <PathTile key={path.key} path={path} />
            ))}
          </Box>
          <PluginsStrip />
          <Box sx={{ px: 1, pt: 1 }}>
            <LinkPills />
          </Box>
          <Typography
            variant="sectionLabel"
            component="p"
            color="text.disabled"
            sx={{ px: 1, m: 0 }}
          >
            {t("home:label.copyright", { year: new Date().getFullYear() })}
          </Typography>
        </Box>
      </Box>
    </TourProvider>
  );
}
