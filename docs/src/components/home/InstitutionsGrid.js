import React from "react";
import Translate from "@docusaurus/Translate";
import { useBaseUrlUtils } from "@docusaurus/useBaseUrl";
import useDocusaurusContext from "@docusaurus/useDocusaurusContext";
import ThemedImage from "@theme/ThemedImage";
import institutionsData from "@site/static/institutions/institutions.json";

// Port of the website's InstitutionsGrid, with the same names and roles.

// University of Chile units, shown together in one card, each logo linking to
// its own site.
const UCHILE_UNITS = [
  {
    id: "fcfm",
    name: "FCFM",
    url: "https://www.fcfm.uchile.cl/",
    logo: "img/institutions/fcfm-logo.png",
  },
  {
    id: "dcc",
    name: "DCC",
    url: "https://dcc.uchile.cl/",
    logo: "img/institutions/dcc-logo.png",
  },
  {
    id: "idia",
    name: "IDIA",
    url: "https://idia.uchile.cl/",
    logo: "img/institutions/idia-logo.png",
  },
];

// Left out of the individual cards: the units above, and IMFD, which took part
// in early phases and is still credited in the funding text.
const NOT_LISTED = ["uchile", "fcfm", "idia", "imfd"];

// Logos with a copy for the dark theme in img/institutions/dark/.
const DARK_LOGOS = ["dcc-logo.png", "fcfm-logo.png", "unholster-logo.png"];

// Override the name and role of the shared data file, as the website does.
const NAMES = { cenia: "Centro Nacional de Inteligencia Artificial" };
const ROLES = {
  cenia: (
    <Translate id="home.institutions.cenia.role">
      Associated institution
    </Translate>
  ),
  unholster: (
    <Translate id="home.institutions.unholster.role">
      Active collaborator: testing and feedback
    </Translate>
  ),
  anid: (
    <Translate id="home.institutions.anid.role">Funding, Fondef IDeA</Translate>
  ),
};

const INSTITUTIONS = [
  ...institutionsData.institutions,
  ...institutionsData.acknowledgments.logos,
].filter((inst) => inst.logo && !NOT_LISTED.includes(inst.id));

function Logo({ src, alt }) {
  const { withBaseUrl } = useBaseUrlUtils();
  const file = src.slice(src.lastIndexOf("/") + 1);
  const dark = DARK_LOGOS.includes(file)
    ? `img/institutions/dark/${file}`
    : src;
  return (
    <ThemedImage
      alt={alt}
      loading="lazy"
      sources={{ light: withBaseUrl(src), dark: withBaseUrl(dark) }}
    />
  );
}

export default function InstitutionsGrid() {
  const { i18n } = useDocusaurusContext();

  return (
    <div className="institutions">
      <div className="institution institution--group">
        <span className="institution__logo">
          {UCHILE_UNITS.map((unit) => (
            <a
              key={unit.id}
              className={`institution__unit institution__unit--${unit.id}`}
              href={unit.url}
              target="_blank"
              rel="noopener noreferrer"
            >
              <Logo src={unit.logo} alt={unit.name} />
            </a>
          ))}
        </span>
        <span className="institution__name">
          <strong>Universidad de Chile</strong>
          <span>
            <Translate id="home.institutions.uchile.role">
              Beneficiary institution (FCFM, DCC, IDIA)
            </Translate>
          </span>
        </span>
      </div>
      {INSTITUTIONS.map((inst) => (
        <a
          key={inst.id}
          className={`institution institution--${inst.id}`}
          href={inst.url}
          target="_blank"
          rel="noopener noreferrer"
        >
          <span className="institution__logo">
            <Logo src={inst.logo} alt="" />
          </span>
          <span className="institution__name">
            <strong>{NAMES[inst.id] || inst.fullName || inst.name}</strong>
            <span>
              {ROLES[inst.id] ||
                inst.role?.[i18n.currentLocale] ||
                inst.role?.en}
            </span>
          </span>
        </a>
      ))}
    </div>
  );
}
