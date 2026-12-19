import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import LanguageDetector from "i18next-browser-languagedetector";

const fallbackFiles = import.meta.glob("./locales/en/*.json", {
  eager: true,
  import: "default",
});

const lazyFiles = import.meta.glob(
  ["./locales/*/*.json", "!./locales/en/*.json"],
  {
    import: "default",
  },
);

const resources = { en: {} };
for (const [path, content] of Object.entries(fallbackFiles)) {
  const [, namespace] = path.match(/\.\/locales\/en\/([^/]+)\.json$/);
  resources.en[namespace] = content;
}

const lazyLocaleBackend = {
  type: "backend",
  init() {},
  read(language, namespace, callback) {
    const load = lazyFiles[`./locales/${language}/${namespace}.json`];
    if (!load) {
      callback(null, {});
      return;
    }
    load().then(
      (content) => callback(null, content),
      (error) => callback(error, null),
    );
  },
};

export const i18nReady = i18n
  .use(lazyLocaleBackend)
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources,
    partialBundledLanguages: true,
    supportedLngs: ["en", "es", "pt", "de", "zh"],
    nonExplicitSupportedLngs: true,
    fallbackLng: "en",
    ns: Object.keys(resources.en),
    defaultNS: "common",

    interpolation: {
      escapeValue: false,
    },
  });

const setDocumentLanguage = () => {
  document.documentElement.lang = i18n.resolvedLanguage ?? i18n.language;
};

setDocumentLanguage();
i18n.on("languageChanged", setDocumentLanguage);

export default i18n;
