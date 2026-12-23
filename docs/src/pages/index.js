import React from "react";
import Link from "@docusaurus/Link";
import Translate, { translate } from "@docusaurus/Translate";
import useBaseUrl from "@docusaurus/useBaseUrl";
import useDocusaurusContext from "@docusaurus/useDocusaurusContext";
import Layout from "@theme/Layout";
import InstitutionsGrid from "../components/home/InstitutionsGrid";
import LogoLine from "../components/logo/LogoLine";
import institutionsData from "@site/static/institutions/institutions.json";

// Texts are translated in i18n/<locale>/code.json.
const GROUPS = [
  {
    id: "use",
    title: <Translate id="home.group.use">Use dashAI</Translate>,
    sections: [
      {
        id: "discover",
        title: (
          <Translate id="home.section.discover.title">Introduction</Translate>
        ),
        desc: (
          <Translate id="home.section.discover.desc">
            What dashAI is and how to get started.
          </Translate>
        ),
        links: [
          {
            to: "/discover/overview",
            label: (
              <Translate id="home.section.discover.link.overview">
                What is dashAI?
              </Translate>
            ),
          },
          {
            to: "/discover/features",
            label: (
              <Translate id="home.section.discover.link.features">
                Key features
              </Translate>
            ),
          },
          {
            to: "/discover/use-cases",
            label: (
              <Translate id="home.section.discover.link.useCases">
                Use cases
              </Translate>
            ),
          },
          {
            to: "/discover/concepts",
            label: (
              <Translate id="home.section.discover.link.concepts">
                Key concepts
              </Translate>
            ),
          },
          {
            to: "/discover/interface-tour",
            label: (
              <Translate id="home.section.discover.link.tour">
                Interface tour
              </Translate>
            ),
          },
          {
            to: "/discover/installation",
            label: (
              <Translate id="home.section.discover.link.installation">
                Installation
              </Translate>
            ),
          },
        ],
      },
      {
        id: "learn",
        title: <Translate id="home.section.learn.title">Tutorials</Translate>,
        desc: (
          <Translate id="home.section.learn.desc">
            Step by step guides for each module.
          </Translate>
        ),
        links: [
          {
            to: "/learn/tutorials/upload-dataset",
            label: (
              <Translate id="home.section.learn.link.dataset">
                Upload a dataset
              </Translate>
            ),
          },
          {
            to: "/learn/tutorials/notebook",
            label: (
              <Translate id="home.section.learn.link.notebook">
                Explore and transform data in a notebook
              </Translate>
            ),
          },
          {
            to: "/learn/tutorials/Models/train",
            label: (
              <Translate id="home.section.learn.link.train">
                Train a model
              </Translate>
            ),
          },
          {
            to: "/learn/tutorials/Models/comparison",
            label: (
              <Translate id="home.section.learn.link.comparison">
                Compare models
              </Translate>
            ),
          },
          {
            to: "/learn/tutorials/Models/explainability",
            label: (
              <Translate id="home.section.learn.link.explainability">
                Explain a model
              </Translate>
            ),
          },
          {
            to: "/learn/tutorials/generative",
            label: (
              <Translate id="home.section.learn.link.generative">
                Use generative AI
              </Translate>
            ),
          },
        ],
      },
    ],
  },
  {
    id: "extend",
    title: (
      <Translate id="home.group.extend">Understand and extend dashAI</Translate>
    ),
    sections: [
      {
        id: "deepDive",
        title: (
          <Translate id="home.section.deepDive.title">Architecture</Translate>
        ),
        desc: (
          <Translate id="home.section.deepDive.desc">
            How dashAI works internally.
          </Translate>
        ),
        links: [
          {
            to: "/deep-dive/architecture",
            label: (
              <Translate id="home.section.deepDive.link.architecture">
                System architecture
              </Translate>
            ),
          },
          {
            to: "/deep-dive/components",
            label: (
              <Translate id="home.section.deepDive.link.components">
                Components
              </Translate>
            ),
          },
          {
            to: "/deep-dive/api",
            label: (
              <Translate id="home.section.deepDive.link.api">
                REST API
              </Translate>
            ),
          },
          {
            to: "/deep-dive/database",
            label: (
              <Translate id="home.section.deepDive.link.database">
                Database
              </Translate>
            ),
          },
          {
            to: "/deep-dive/replicability",
            label: (
              <Translate id="home.section.deepDive.link.replicability">
                Replicability and export
              </Translate>
            ),
          },
        ],
      },
      {
        id: "build",
        title: <Translate id="home.section.build.title">Development</Translate>,
        desc: (
          <Translate id="home.section.build.desc">
            How to modify and extend dashAI.
          </Translate>
        ),
        links: [
          {
            to: "/build/dev-setup",
            label: (
              <Translate id="home.section.build.link.setup">
                Development environment
              </Translate>
            ),
          },
          {
            to: "/build/testing",
            label: (
              <Translate id="home.section.build.link.testing">
                Testing
              </Translate>
            ),
          },
          {
            to: "/build/contributing",
            label: (
              <Translate id="home.section.build.link.contributing">
                Contributing
              </Translate>
            ),
          },
          {
            to: "/build/plugin-development/overview",
            label: (
              <Translate id="home.section.build.link.plugin">
                What is a plugin?
              </Translate>
            ),
          },
          {
            to: "/build/plugin-development/develop",
            label: (
              <Translate id="home.section.build.link.developPlugin">
                Develop a plugin
              </Translate>
            ),
          },
        ],
      },
      {
        id: "components",
        title: (
          <Translate id="home.section.components.title">Components</Translate>
        ),
        desc: (
          <Translate id="home.section.components.desc">
            An entry for each component, with its parameters.
          </Translate>
        ),
        links: [
          {
            to: "/components/models",
            label: (
              <Translate id="home.section.components.link.models">
                Models
              </Translate>
            ),
          },
          {
            to: "/components/converters",
            label: (
              <Translate id="home.section.components.link.converters">
                Converters
              </Translate>
            ),
          },
          {
            to: "/components/metrics",
            label: (
              <Translate id="home.section.components.link.metrics">
                Metrics
              </Translate>
            ),
          },
          {
            to: "/components/generativemodels",
            label: (
              <Translate id="home.section.components.link.generative">
                Generative models
              </Translate>
            ),
          },
          {
            to: "/components",
            label: (
              <Translate id="home.section.components.link.all">
                All components
              </Translate>
            ),
          },
        ],
      },
    ],
  },
];

function Section({ title, desc, links }) {
  return (
    <section>
      <h3>{title}</h3>
      <p>{desc}</p>
      <ul className="home-links">
        {links.map(({ to, label }) => (
          <li key={to}>
            <Link to={to}>
              {label}
              <LogoLine />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Home() {
  const { i18n } = useDocusaurusContext();
  const logo = useBaseUrl("img/dashai-logo.svg");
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
        <div className="home__inner">
          <header className="home__header">
            <div>
              <h1>
                <img src={logo} alt="dashAI" /> <span>Docs</span>
              </h1>
              <p className="home__lead">
                <Translate id="home.lead">
                  Documentation, guides and tutorials to train and compare
                  models without writing code.
                </Translate>
              </p>
            </div>
            <div className="home__actions">
              <Link
                className="home-button home-button--primary"
                to="/discover/overview"
              >
                <Translate id="home.action.start">Get started</Translate>
              </Link>
              <Link
                className="home-button"
                to="https://www.dash-ai.com/download"
              >
                <Translate id="home.action.install">Install dashAI</Translate>
              </Link>
            </div>
          </header>

          {GROUPS.map(({ id, title, sections }) => (
            <div key={id} className="home__group">
              <h2>{title}</h2>
              <div className={`home__sections home__sections--${id}`}>
                {sections.map((section) => (
                  <Section key={section.id} {...section} />
                ))}
              </div>
            </div>
          ))}

          <section className="home__funding">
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
