import { tours, TOUR_KEYS } from ".";
import en from "../../utils/i18n/locales/en/pluginsTour.json";
import es from "../../utils/i18n/locales/es/pluginsTour.json";
import pt from "../../utils/i18n/locales/pt/pluginsTour.json";
import de from "../../utils/i18n/locales/de/pluginsTour.json";
import zh from "../../utils/i18n/locales/zh/pluginsTour.json";

const locales = { en, es, pt, de, zh };
const { steps } = tours[TOUR_KEYS.PLUGINS];
const keyOf = (step) => step.content.props.i18nKey;

it("targets body or a data-tour anchor on every step", () => {
  steps.forEach((step) => {
    expect(step.target).toMatch(/^(body|\[data-tour="[\w-]+"\])$/);
  });
});

it.each(Object.keys(locales))("has every step text in %s", (lang) => {
  steps.forEach((step) => {
    const [ns, key] = keyOf(step).split(":");
    expect(ns).toBe("pluginsTour");
    expect(locales[lang][key]).toEqual(expect.any(String));
  });
  expect(locales[lang].tabsGoExplore).toEqual(expect.any(String));
});

// Nobody installs a plugin for the tour: no step waits on one.
it("points at no installed plugin's control", () => {
  const targets = steps.map((step) => step.target).join(" ");
  expect(targets).not.toMatch(/switch|uninstall|settings/);
});

describe("tabs step", () => {
  const tabs = () =>
    steps.find((step) => step.target === '[data-tour="plugins-tabs"]');
  const open = (tab) => {
    document.body.innerHTML = `<div data-tour="plugins-tabs" data-tab="${tab}"></div>`;
  };
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("on Installed asks for a click on Explore", () => {
    open("installed");
    expect(keyOf(tabs())).toBe("pluginsTour:tabsGoExplore");
    expect(tabs().isInteractive).toBe(true);
  });

  it("on Explore explains the tabs", () => {
    open("explore");
    expect(keyOf(tabs())).toBe("pluginsTour:tabs");
    expect(tabs().isInteractive).toBe(false);
  });
});
