import React from "react";
import Link from "@docusaurus/Link";
import Translate, { translate } from "@docusaurus/Translate";
import useDocusaurusContext from "@docusaurus/useDocusaurusContext";
import Layout from "@theme/Layout";
import DocCard from "../components/home/DocCard";
import InstitutionsGrid from "../components/home/InstitutionsGrid";
import institutionsData from "@site/static/institutions/institutions.json";

// Texts are translated in i18n/<locale>/code.json.
const BASIC = <Translate id="home.level.basic">Basic</Translate>;
const ADVANCED = <Translate id="home.level.advanced">Advanced</Translate>;

const SECTIONS = [
  {
    id: "discover",
    to: "/discover/overview",
    level: BASIC,
    title: <Translate id="home.section.discover.title">Introduction</Translate>,
    desc: (
      <Translate id="home.section.discover.desc">
        What dashAI is, key concepts, use cases, and a tour of the interface.
      </Translate>
    ),
  },
  {
    id: "learn",
    to: "/learn/tutorials/upload-dataset",
    level: BASIC,
    title: <Translate id="home.section.learn.title">Tutorials</Translate>,
    desc: (
      <Translate id="home.section.learn.desc">
        Step by step guides to load datasets, train models, and use the
        generative modules.
      </Translate>
    ),
  },
  {
    id: "deep-dive",
    to: "/deep-dive/architecture",
    level: ADVANCED,
    title: <Translate id="home.section.deepDive.title">Architecture</Translate>,
    desc: (
      <Translate id="home.section.deepDive.desc">
        System design, REST API, database, background jobs, and replicability.
      </Translate>
    ),
  },
  {
    id: "build",
    to: "/build/dev-setup",
    level: ADVANCED,
    title: <Translate id="home.section.build.title">Development</Translate>,
    desc: (
      <Translate id="home.section.build.desc">
        Environment setup, testing, contributing, and plugin creation.
      </Translate>
    ),
  },
];

// Generated from the code and consulted entry by entry, so it is shown apart
// from the written guides.
const REFERENCE = {
  id: "components",
  to: "/components/tasks",
  title: <Translate id="home.section.components.title">Components</Translate>,
  desc: (
    <Translate id="home.section.components.desc">
      An entry for each model, metric, converter, and other component, with its
      parameters. Generated from the code.
    </Translate>
  ),
};

export default function Home() {
  const { i18n } = useDocusaurusContext();
  const funding = institutionsData.acknowledgments.text;

  return (
    <Layout
      title={translate({ id: "home.title", message: "Documentation" })}
      description={translate({
        id: "home.description",
        message:
          "Tutorials, architecture and component reference for dashAI, the open source machine learning platform.",
      })}
    >
      <div className="home">
        <header className="home__header">
          <div className="home__inner">
            <h1>
              <Translate id="home.heading">dashAI documentation</Translate>
            </h1>
            <p>
              <Translate id="home.lead">
                Learn to train, evaluate, and explain machine learning models
                without writing code. Browse tutorials, the platform
                architecture, and the full component reference.
              </Translate>
            </p>
            <div className="home__actions">
              <Link to="/discover/overview" className="home__button">
                <Translate id="home.start">Get started</Translate>
              </Link>
            </div>
          </div>
        </header>

        <div className="home__inner">
          <section className="home__section">
            <h2>
              <Translate id="home.guides.title">Guides</Translate>
            </h2>
            <div className="home-cards">
              {SECTIONS.map((section) => (
                <DocCard key={section.id} {...section} />
              ))}
            </div>
            <h2 className="home__subheading">
              <Translate id="home.reference.title">Reference</Translate>
            </h2>
            <div className="home-cards home-cards--single">
              <DocCard {...REFERENCE} />
            </div>
          </section>

          <section className="home__section">
            <h2>
              <Translate id="home.institutions.title">
                Institutions and funding
              </Translate>
            </h2>
            <p>{funding[i18n.currentLocale] || funding.en}</p>
            <InstitutionsGrid />
          </section>
        </div>
      </div>
    </Layout>
  );
}
