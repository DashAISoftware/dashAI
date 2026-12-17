import React from "react";
import Translate, { translate } from "@docusaurus/Translate";
import useDocusaurusContext from "@docusaurus/useDocusaurusContext";
import useBaseUrl from "@docusaurus/useBaseUrl";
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
        What dashAI is and how to get started.
      </Translate>
    ),
    topics: [
      <Translate id="home.section.discover.topic.concepts">
        Key concepts
      </Translate>,
      <Translate id="home.section.discover.topic.tour">
        Interface tour
      </Translate>,
      <Translate id="home.section.discover.topic.installation">
        Installation
      </Translate>,
    ],
  },
  {
    id: "learn",
    to: "/learn/tutorials/upload-dataset",
    level: BASIC,
    title: <Translate id="home.section.learn.title">Tutorials</Translate>,
    desc: (
      <Translate id="home.section.learn.desc">
        Step by step guides for each module.
      </Translate>
    ),
    topics: [
      <Translate id="home.section.learn.topic.data">
        Loading and preparing data
      </Translate>,
      <Translate id="home.section.learn.topic.models">
        Training and comparing models
      </Translate>,
      <Translate id="home.section.learn.topic.generative">
        Generative models
      </Translate>,
    ],
  },
  {
    id: "deep-dive",
    to: "/deep-dive/architecture",
    level: ADVANCED,
    title: <Translate id="home.section.deepDive.title">Architecture</Translate>,
    desc: (
      <Translate id="home.section.deepDive.desc">
        How dashAI works internally.
      </Translate>
    ),
    topics: [
      <Translate id="home.section.deepDive.topic.system">
        System design
      </Translate>,
      <Translate id="home.section.deepDive.topic.api">
        REST API and database
      </Translate>,
      <Translate id="home.section.deepDive.topic.replicability">
        Replicability
      </Translate>,
    ],
  },
  {
    id: "build",
    to: "/build/dev-setup",
    level: ADVANCED,
    title: <Translate id="home.section.build.title">Development</Translate>,
    desc: (
      <Translate id="home.section.build.desc">
        How to modify and extend dashAI.
      </Translate>
    ),
    topics: [
      <Translate id="home.section.build.topic.setup">
        Development environment
      </Translate>,
      <Translate id="home.section.build.topic.contributing">
        Testing and contributing
      </Translate>,
      <Translate id="home.section.build.topic.plugins">
        Plugin creation
      </Translate>,
    ],
  },
];

// Generated from the code and consulted entry by entry, so it takes a full row
// and has no level.
const REFERENCE = {
  id: "components",
  to: "/components",
  title: <Translate id="home.section.components.title">Components</Translate>,
  desc: (
    <Translate id="home.section.components.desc">
      An entry for each component, with its parameters. Generated from the code.
    </Translate>
  ),
  topics: [
    <Translate id="home.section.components.topic.ml">
      Machine learning workflow
    </Translate>,
    <Translate id="home.section.components.topic.generative">
      Generative AI
    </Translate>,
    <Translate id="home.section.components.topic.rag">
      Document retrieval (RAG)
    </Translate>,
  ],
};

export default function Home() {
  const { i18n } = useDocusaurusContext();
  const symbolUrl = useBaseUrl("/img/dashai-isotype.svg");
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
              <img src={symbolUrl} alt="" />
              <span>
                <Translate
                  id="home.heading"
                  values={{
                    brand: (
                      <span className="home__brand">
                        dash<b>AI</b>
                      </span>
                    ),
                  }}
                >
                  {"{brand} documentation"}
                </Translate>
              </span>
            </h1>
            <p>
              <Translate id="home.lead">
                Learn to train, evaluate, and explain machine learning models
                without writing code.
              </Translate>
            </p>
          </div>
        </header>

        <div className="home__inner">
          <section className="home__section">
            <div className="home-cards">
              {SECTIONS.map((section) => (
                <DocCard key={section.id} {...section} />
              ))}
              <DocCard wide {...REFERENCE} />
            </div>
          </section>

          <div className="home__divider" />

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
