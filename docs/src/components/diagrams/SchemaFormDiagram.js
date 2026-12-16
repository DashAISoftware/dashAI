import React from "react";
import Translate from "@docusaurus/Translate";
import { Arrow, Box, Diagram } from "./parts";

// Parameters of DecisionTreeClassifier, with their default values.
const FIELDS = [
  {
    name: "max_depth",
    type: "int",
    label: <Translate id="diagram.schemaForm.maxDepth">Max depth</Translate>,
    value: "1",
    input: "IntegerInputOptimize",
  },
  {
    name: "criterion",
    type: "enum",
    label: <Translate id="diagram.schemaForm.criterion">Criterion</Translate>,
    value: "entropy",
    input: "SelectInputOptimize",
  },
  {
    name: "min_samples_leaf",
    type: "int",
    label: (
      <Translate id="diagram.schemaForm.minSamplesLeaf">
        Min samples leaf
      </Translate>
    ),
    value: "1",
    input: "IntegerInputOptimize",
  },
];

export default function SchemaFormDiagram() {
  return (
    <Diagram
      className="diagram--schema-form"
      caption={
        <Translate id="diagram.schemaForm.caption">
          From the schema of a decision tree to its form. Only three of its
          parameters are shown.
        </Translate>
      }
    >
      <div className="schema-form">
        <div className="schema-form__panel">
          <Box
            className="diagram-box--plain"
            icon="registry"
            title={<Translate id="diagram.schemaForm.schema">Schema</Translate>}
            code="SCHEMA (Pydantic)"
          />
          <div className="schema-form__fields">
            <strong>DecisionTreeClassifier</strong>
            {FIELDS.map(({ name, type }) => (
              <code key={name}>
                {name}: <b>{type}</b>
              </code>
            ))}
          </div>
          <span className="schema-form__hint">
            <Translate id="diagram.schemaForm.hint">
              Each field declares its type, range, default value, and
              description.
            </Translate>
          </span>
        </div>
        <div className="schema-form__link">
          <Arrow direction="right">JSON Schema</Arrow>
          <code>GET /api/v1/component/</code>
        </div>
        <div className="schema-form__panel">
          <Box
            className="diagram-box--plain"
            icon="form"
            color="purple"
            title={<Translate id="diagram.schemaForm.form">Form</Translate>}
            code="FormSchema (React)"
          />
          {FIELDS.map(({ name, label, value, input }) => (
            <div key={name} className="schema-form__input">
              <span>{label}</span>
              <span className="schema-form__value">{value}</span>
              <code>{input}</code>
            </div>
          ))}
          <span className="schema-form__button">
            <Translate id="diagram.schemaForm.save">Save</Translate>
          </span>
        </div>
      </div>
    </Diagram>
  );
}
