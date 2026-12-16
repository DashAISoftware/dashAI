import React from "react";
import Translate from "@docusaurus/Translate";
import { Arrow, Box, Diagram } from "./parts";

const GROUPS = [
  {
    icon: "model",
    title: <Translate id="diagram.registry.models">Models and tasks</Translate>,
    classes: ["BaseModel", "BaseTask"],
  },
  {
    icon: "data",
    color: "amber",
    title: <Translate id="diagram.registry.data">Data</Translate>,
    classes: ["BaseDataLoader", "BaseConverter", "BaseExplorer"],
  },
  {
    icon: "evaluation",
    title: <Translate id="diagram.registry.evaluation">Evaluation</Translate>,
    classes: ["BaseMetric", "BaseOptimizer"],
  },
  {
    icon: "explain",
    color: "purple",
    title: (
      <Translate id="diagram.registry.explainability">Explainability</Translate>
    ),
    classes: ["BaseGlobalExplainer", "BaseLocalExplainer"],
  },
  {
    icon: "generative",
    color: "teal",
    title: <Translate id="diagram.registry.generative">Generative</Translate>,
    classes: ["BaseGenerativeModel", "BaseGenerativeTask"],
  },
  {
    icon: "job",
    color: "teal",
    title: <Translate id="diagram.registry.jobs">Jobs</Translate>,
    classes: ["BaseJob"],
  },
];

export default function ComponentRegistryDiagram() {
  return (
    <Diagram
      className="diagram--registry"
      caption={
        <Translate id="diagram.registry.caption">
          Main component types, their base classes, and the registry that
          catalogs them.
        </Translate>
      }
    >
      <Box
        className="diagram-box--row"
        icon="component"
        title={
          <Translate id="diagram.registry.component.title">
            Component class
          </Translate>
        }
        text={
          <Translate id="diagram.registry.component.text">
            Declares its type, its metadata and, if configurable, its
            parameters:
          </Translate>
        }
        code="TYPE, DISPLAY_NAME, SCHEMA"
      />
      <Arrow direction="down">
        <Translate id="diagram.registry.inherits">
          inherits from the base class of its type
        </Translate>
      </Arrow>
      <div className="registry-types">
        <strong>
          <Translate id="diagram.registry.types">Component types</Translate>
        </strong>
        <div className="registry-types__grid">
          {GROUPS.map(({ icon, color, title, classes }) => (
            <Box
              key={icon}
              className="diagram-box--row"
              icon={icon}
              color={color}
              title={title}
              code={classes.map((name) => (
                <span key={name}>{name}</span>
              ))}
            />
          ))}
        </div>
      </div>
      <Arrow direction="down">
        <Translate id="diagram.registry.registered">is registered</Translate>
      </Arrow>
      <Box
        className="diagram-box--row"
        icon="registry"
        title={
          <Translate id="diagram.registry.registry.title">
            Component registry
          </Translate>
        }
        text={
          <Translate id="diagram.registry.registry.text">
            Catalog by type and name, queried by the API.
          </Translate>
        }
        code={
          <Translate id="diagram.registry.registry.code">
            initial_components.py and dashai.plugins
          </Translate>
        }
      />
    </Diagram>
  );
}
