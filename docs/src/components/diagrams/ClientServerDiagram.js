import React from "react";
import Translate from "@docusaurus/Translate";
import { Arrow, Box, Diagram, Icon } from "./parts";

export default function ClientServerDiagram() {
  return (
    <Diagram
      className="diagram--client-server"
      caption={
        <Translate id="diagram.clientServer.caption">
          Processes that run on the user's computer and how they communicate.
        </Translate>
      }
    >
      <div className="client-server">
        <div className="client-server__place">
          <Icon name="computer" />
          <Translate id="diagram.clientServer.place">User's computer</Translate>
        </div>

        <Box
          className="client-server__web"
          icon="screen"
          title={
            <Translate id="diagram.clientServer.web.title">
              Web interface
            </Translate>
          }
          text={
            <Translate id="diagram.clientServer.web.text">
              Local web application.
            </Translate>
          }
          code="React"
        />
        <div className="client-server__link client-server__link--http">
          <Arrow direction="right">HTTP</Arrow>
          <Arrow direction="left">JSON</Arrow>
        </div>
        <Box
          className="client-server__api"
          icon="server"
          color="teal"
          title={
            <Translate id="diagram.clientServer.api.title">
              Local server
            </Translate>
          }
          text={
            <Translate id="diagram.clientServer.api.text">REST API.</Translate>
          }
          code="FastAPI, localhost:8000"
        />
        <div className="client-server__link client-server__link--jobs">
          <Arrow direction="right">
            <Translate id="diagram.clientServer.enqueues">enqueues</Translate>
          </Arrow>
          <Arrow direction="left">
            <Translate id="diagram.clientServer.status">status</Translate>
          </Arrow>
        </div>
        <Box
          className="client-server__queue"
          icon="worker"
          color="amber"
          title={
            <Translate id="diagram.clientServer.queue.title">
              Job queue
            </Translate>
          }
          text={
            <Translate id="diagram.clientServer.queue.text">
              Background process.
            </Translate>
          }
          code="Huey, job_queue.db"
        />

        <ul className="client-server__web-tasks">
          <li>
            <Translate id="diagram.clientServer.web.forms">
              Generated forms
            </Translate>
          </li>
          <li>
            <Translate id="diagram.clientServer.web.tables">
              Tables and charts
            </Translate>
          </li>
          <li>
            <Translate id="diagram.clientServer.web.jobs">
              Job tracking
            </Translate>
          </li>
        </ul>
        <ul className="client-server__api-tasks">
          <li>
            <Translate id="diagram.clientServer.api.validates">
              Validates parameters
            </Translate>
          </li>
          <li>
            <Translate id="diagram.clientServer.api.components">
              Exposes components
            </Translate>
          </li>
          <li>
            <Translate id="diagram.clientServer.api.enqueues">
              Enqueues jobs
            </Translate>
          </li>
        </ul>
        <ul className="client-server__queue-tasks">
          <li>
            <Translate id="diagram.clientServer.queue.trains">
              Trains and evaluates models
            </Translate>
          </li>
          <li>
            <Translate id="diagram.clientServer.queue.explores">
              Explores and transforms data
            </Translate>
          </li>
          <li>
            <Translate id="diagram.clientServer.queue.explains">
              Explains and predicts
            </Translate>
          </li>
        </ul>

        <div className="client-server__reads">
          <Arrow direction="down">
            <Translate id="diagram.clientServer.readsWrites">
              reads and writes
            </Translate>
          </Arrow>
        </div>
        <div className="client-server__saves">
          <Arrow direction="down">
            <Translate id="diagram.clientServer.saves">saves</Translate>
          </Arrow>
        </div>

        <div className="client-server__note">
          <Translate id="diagram.clientServer.network">
            The network is only used to install or update dashAI and its
            plugins, download models, and import remote datasets.
          </Translate>
        </div>
        <Box
          className="client-server__storage diagram-box--row"
          icon="database"
          color="purple"
          title={
            <Translate id="diagram.clientServer.storage.title">
              Local storage
            </Translate>
          }
          text={
            <Translate id="diagram.clientServer.storage.text">
              Datasets, trained models, and results.
            </Translate>
          }
          code={
            <Translate id="diagram.clientServer.storage.code">
              SQLite and files in ~/.DashAI
            </Translate>
          }
        />
      </div>
    </Diagram>
  );
}
