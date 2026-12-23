import React from "react";
import Link from "@docusaurus/Link";
import Translate from "@docusaurus/Translate";
import useDocusaurusContext from "@docusaurus/useDocusaurusContext";
import { useLocation } from "@docusaurus/router";
import { useColorMode } from "@docusaurus/theme-common";
import { useAlternatePageUtils } from "@docusaurus/theme-common/internal";

function ThemeRow() {
  const { colorMode, setColorMode } = useColorMode();
  const dark = colorMode === "dark";

  return (
    <button
      type="button"
      className="mobile-menu__item mobile-menu__theme"
      onClick={() => setColorMode(dark ? "light" : "dark")}
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {dark ? (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </>
        ) : (
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
        )}
      </svg>
      {dark ? (
        <Translate id="mobileMenu.theme.light">Switch to light mode</Translate>
      ) : (
        <Translate id="mobileMenu.theme.dark">Switch to dark mode</Translate>
      )}
    </button>
  );
}

function Languages() {
  const {
    i18n: { currentLocale, locales, localeConfigs },
  } = useDocusaurusContext();
  const { createUrl } = useAlternatePageUtils();
  const { search, hash } = useLocation();

  return (
    <ul className="mobile-menu__languages">
      {locales.map((locale) => (
        <li key={locale}>
          {/* pathname:// makes a full page load: each language is its own site */}
          <Link
            to={`pathname://${createUrl({ locale, fullyQualified: false })}${search}${hash}`}
            target="_self"
            autoAddBaseUrl={false}
            lang={localeConfigs[locale].htmlLang}
            aria-current={locale === currentLocale ? "true" : undefined}
          >
            <span className="mobile-menu__code">{locale}</span>
            {localeConfigs[locale].label}
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** Color mode and language, at the end of both views of the mobile menu. */
export default function MobileMenuSettings() {
  return (
    <>
      <section className="mobile-menu__group">
        <ThemeRow />
      </section>
      <section className="mobile-menu__group">
        <h2>
          <Translate id="mobileMenu.language">Language</Translate>
        </h2>
        <Languages />
      </section>
    </>
  );
}
