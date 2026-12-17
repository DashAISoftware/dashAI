import React, { Fragment } from "react";
import Link from "@docusaurus/Link";
import Translate from "@docusaurus/Translate";
import { Arrow, Diagram, Icon } from "./parts";

// Categories are [folder in /components, name in the sidebar].
const STAGES = [
  {
    icon: "data",
    color: "amber",
    title: <Translate id="diagram.map.load">Load data</Translate>,
    categories: [
      ["dataloaders", "Data Loaders"],
      ["datasetsources", "Dataset Sources"],
    ],
  },
  {
    icon: "form",
    color: "amber",
    title: <Translate id="diagram.map.prepare">Explore and prepare</Translate>,
    categories: [
      ["explorers", "Explorers"],
      ["converters", "Converters"],
    ],
  },
  {
    icon: "model",
    title: <Translate id="diagram.map.train">Train</Translate>,
    categories: [
      ["tasks", "Tasks"],
      ["models", "Models"],
      ["splitters", "Splitters"],
      ["optimizers", "Optimizers"],
    ],
  },
  {
    icon: "evaluation",
    title: <Translate id="diagram.map.evaluate">Evaluate</Translate>,
    categories: [
      ["evaluationstrategys", "Evaluation Strategies"],
      ["metrics", "Metrics"],
      ["reports", "Reports"],
      ["statisticaltests", "Statistical Tests"],
    ],
  },
  {
    icon: "explain",
    color: "purple",
    title: <Translate id="diagram.map.explain">Explain</Translate>,
    categories: [
      ["globalexplainers", "Global Explainers"],
      ["localexplainers", "Local Explainers"],
    ],
  },
];

const OTHER_GROUPS = [
  {
    icon: "generative",
    color: "teal",
    title: <Translate id="diagram.map.generative">Generative AI</Translate>,
    categories: [
      ["generativetasks", "Generative Tasks"],
      ["generativemodels", "Generative Models"],
      ["generativeworkflows", "Generative Workflows"],
    ],
  },
  {
    icon: "registry",
    color: "teal",
    title: <Translate id="diagram.map.rag">Document retrieval (RAG)</Translate>,
    categories: [
      ["chunkingmodels", "Chunking Models"],
      ["vectordatabases", "Vector Databases"],
      ["similaritymetrics", "Similarity Metrics"],
      ["retrievers", "Retrievers"],
      ["querytransformations", "Query Transformations"],
      ["prompts", "Prompts"],
    ],
  },
  {
    icon: "worker",
    title: <Translate id="diagram.map.internal">Internal components</Translate>,
    categories: [
      ["jobs", "Jobs"],
      ["units", "Units"],
      ["credentials", "Credentials"],
    ],
  },
];

function Group({ icon, color = "blue", title, categories }) {
  return (
    <div className="component-map__group">
      <span className={`diagram-icon diagram-icon--${color}`}>
        <Icon name={icon} />
      </span>
      <strong>{title}</strong>
      <ul>
        {categories.map(([folder, name]) => (
          <li key={folder}>
            <Link to={`/components/${folder}`}>{name}</Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function ComponentMapDiagram() {
  return (
    <Diagram
      className="diagram--map"
      caption={
        <Translate id="diagram.map.caption">
          Where each component type takes part. Each name links to its category.
        </Translate>
      }
    >
      <div className="component-map__workflow">
        <strong>
          <Translate id="diagram.map.workflow">
            Machine learning workflow
          </Translate>
        </strong>
        <div className="component-map__stages">
          {STAGES.map((stage, index) => (
            <Fragment key={stage.icon}>
              {index > 0 && <Arrow direction="right" />}
              <Group {...stage} />
            </Fragment>
          ))}
        </div>
      </div>
      <div className="component-map__others">
        {OTHER_GROUPS.map((group) => (
          <Group key={group.icon} {...group} />
        ))}
      </div>
    </Diagram>
  );
}
