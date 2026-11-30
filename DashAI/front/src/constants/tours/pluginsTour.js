import { Trans } from "react-i18next";
import GitHubIcon from "@mui/icons-material/GitHub";
import GppGoodOutlinedIcon from "@mui/icons-material/GppGoodOutlined";
import WarningAmberIcon from "@mui/icons-material/WarningAmber";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import SettingsOutlinedIcon from "@mui/icons-material/SettingsOutlined";
import ToggleOnOutlinedIcon from "@mui/icons-material/ToggleOnOutlined";
import { homeTourConfig } from "./homeTour";

const tipStyle = {
  backgroundColor: "rgba(76, 175, 80, 0.12)",
  color: "inherit",
  padding: "8px",
  borderRadius: "4px",
  marginTop: "10px",
  borderLeft: "3px solid #43A047",
};

// Icons in a tip, each with what it means.
const iconSx = { fontSize: 16, verticalAlign: "text-bottom", mr: 0.5 };
const iconList = { margin: 0, padding: 0, listStyle: "none" };

const interactive = { spotlightClicks: true, isInteractive: true };
const titled = (key) => (
  <Trans i18nKey={key}>
    <div>
      <h3></h3>
      <p></p>
    </div>
  </Trans>
);

// Joyride 2.9 scrolls every step until its target is 100 px from the top, even
// when the step is in view (a jump on a long list, or a page opened
// scrolled). These steps scroll only when it isn't: the target below the app
// bar and above the bottom, with room for the tooltip on its side. Joyride
// reads `disableScrolling` as each step starts.
const TOOLTIP_ROOM = 400; // px: the tallest of these tooltips, about
const scrollIfHidden = (props) => {
  // Copies getters as getters (the tabs step's).
  const step = Object.defineProperties(
    { disableBeacon: true },
    Object.getOwnPropertyDescriptors(props),
  );
  return step.target === "body" || step.disableScrolling
    ? step
    : Object.defineProperty(step, "disableScrolling", {
        enumerable: true,
        get() {
          const rect = document
            .querySelector(step.target)
            ?.getBoundingClientRect();
          if (!rect) return false;
          const top =
            document.querySelector("header")?.getBoundingClientRect().bottom ??
            0;
          const above = step.placement === "top" ? TOOLTIP_ROOM : 0;
          const below = step.placement === "bottom" ? TOOLTIP_ROOM : 0;
          return (
            rect.top - above >= top && rect.bottom + below <= window.innerHeight
          );
        },
      });
};

const action = (key) => (
  <Trans i18nKey={key}>
    <div>
      <h3></h3>
      <p></p>
      <p>
        <strong></strong>
      </p>
    </div>
  </Trans>
);

// A tip listing three icons, each before its text in the locale.
const iconTip = (first, second, third) => (
  <div style={tipStyle}>
    <ul style={iconList}>
      <li>{first}</li>
      <li>{second}</li>
      <li>{third}</li>
    </ul>
  </div>
);

// Step 3 by the tab open: on Installed it asks for a click on Explore, where
// the cards are (Plugins.jsx). One step either way, so the step numbers match
// on the plugin's page, where the tour goes on.
const onInstalled = () =>
  document.querySelector('[data-tour="plugins-tabs"]')?.dataset.tab ===
  "installed";

const tabsStep = Object.defineProperties(
  { target: '[data-tour="plugins-tabs"]', placement: "bottom" },
  {
    content: {
      enumerable: true,
      get: () =>
        onInstalled()
          ? action("pluginsTour:tabsGoExplore")
          : titled("pluginsTour:tabs"),
    },
    spotlightClicks: { enumerable: true, get: onInstalled },
    isInteractive: { enumerable: true, get: onInstalled },
  },
);

// One tour, started only on the plugins page: opening the first card goes on
// with it on that store plugin's page (Plugins.jsx), which explains the
// installed plugin's controls too, so nobody installs one for the tour.
export const pluginsTourSteps = [
  {
    target: "body",
    content: titled("pluginsTour:pluginsModule"),
    placement: "center",
  },
  {
    target: '[data-tour="plugins-dev"]',
    content: titled("pluginsTour:developers"),
    placement: "bottom",
  },
  tabsStep,
  {
    target: '[data-tour="plugins-toolbar"]',
    content: titled("pluginsTour:search"),
    placement: "bottom",
  },
  {
    // The first card: a page of them is too tall to point at.
    target: '[data-tour="plugins-cards"]',
    content: (
      <Trans i18nKey="pluginsTour:cards">
        <div>
          <h3></h3>
          <p></p>
          {iconTip(
            <GppGoodOutlinedIcon sx={{ ...iconSx, color: "primary.main" }} />,
            <GitHubIcon sx={iconSx} />,
            <WarningAmberIcon sx={{ ...iconSx, color: "warning.main" }} />,
          )}
          <p>
            <strong></strong>
          </p>
        </div>
      </Trans>
    ),
    placement: "bottom",
    ...interactive,
  },
  // On the store plugin's page.
  {
    target: '[data-tour="plugin-detail-trust"]',
    content: titled("pluginsTour:detailTrust"),
    placement: "auto",
  },
  {
    target: '[data-tour="plugin-detail-panel"]',
    content: titled("pluginsTour:detailPanel"),
    // Beside the column, at its top: Joyride scrolls a "left" tooltip into
    // view, not the target, and on a column taller than the screen that hid
    // the column's top under the app bar.
    placement: "left-start",
  },
  {
    target: '[data-tour="plugin-detail-install"]',
    content: titled("pluginsTour:detailInstall"),
    placement: "bottom",
  },
  {
    target: "body",
    content: (
      <Trans i18nKey="pluginsTour:detailAfterInstall">
        <div>
          <h3></h3>
          <p></p>
          {iconTip(
            <ToggleOnOutlinedIcon sx={iconSx} />,
            <SettingsOutlinedIcon sx={iconSx} />,
            <DeleteOutlineIcon sx={{ ...iconSx, color: "error.main" }} />,
          )}
        </div>
      </Trans>
    ),
    placement: "center",
  },
  {
    target: "body",
    content: titled("pluginsTour:done"),
    placement: "center",
  },
].map(scrollIfHidden);

export const pluginsTourConfig = homeTourConfig;
