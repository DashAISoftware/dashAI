import React, { lazy, Suspense } from "react";

import {
  BrowserRouter,
  Navigate,
  Outlet,
  Route,
  Routes,
} from "react-router-dom";
import { TourRegistryProvider } from "./contexts/TourRegistryContext";

import "./App.css";
import AppShell from "./components/shell/AppShell";
import RouteFallback from "./components/shell/RouteFallback";
import { GenerativeProvider } from "./components/generative/GenerativeContext";
import { DatasetsAndNotebooksProvider } from "./components/custom/contexts/DatasetsAndNotebooksContext";
import { DatasetsProvider } from "./contexts/DatasetsContext";
import { ModelsProvider } from "./components/models/ModelsContext";
import { RAG_WORKFLOW_NAME } from "./constants/generativeWorkflows";

const Home = lazy(() => import("./pages/home/Home"));
const DatasetsPage = lazy(() => import("./pages/datasets/Datasets"));
const HubContent = lazy(() => import("./pages/hub/HubContent"));
const HubImportPage = lazy(() => import("./pages/hub/HubImportPage"));
const ModelsPage = lazy(() => import("./pages/models/Models"));
const Generative = lazy(() => import("./pages/generative/Generative"));
const SessionRouter = lazy(() => import("./pages/generative/SessionRouter"));
const RAGCreatePage = lazy(
  () => import("./pages/generative/RAG/RAGCreatePage"),
);
const RAGPromptsPage = lazy(
  () => import("./pages/generative/RAG/RAGPromptsPage"),
);
const RAGSessionPage = lazy(
  () => import("./pages/generative/RAGSession/RAGSessionPage"),
);
const PluginsPage = lazy(() => import("./pages/plugins/Plugins"));

/**
 * Scopes a RAG route to its own session list.
 *
 * The app-level provider serves the shared session list; RAG routes get a
 * provider of their own asking the backend for exactly the RAG workflow's
 * sessions. It also provides the Data module documents,
 * which RAG sessions attach, upload and preview.
 *
 * @param {object} props
 * @param {JSX.Element} props.children - The RAG page to render.
 * @returns {JSX.Element} The scoped subtree.
 */
function RAGScope({ children }) {
  return (
    <GenerativeProvider sessionFilter={{ workflowName: RAG_WORKFLOW_NAME }}>
      <DatasetsAndNotebooksProvider>
        <Suspense fallback={<RouteFallback />}>{children}</Suspense>
      </DatasetsAndNotebooksProvider>
    </GenerativeProvider>
  );
}

function DataSectionLayout() {
  return (
    <DatasetsAndNotebooksProvider>
      <Suspense fallback={<RouteFallback />}>
        <Outlet />
      </Suspense>
    </DatasetsAndNotebooksProvider>
  );
}

function App() {
  return (
    <TourRegistryProvider>
      <BrowserRouter
        future={{ v7_relativeSplatPath: true, v7_startTransition: true }}
      >
        <DatasetsProvider>
          <ModelsProvider>
            <GenerativeProvider>
              <AppShell>
                <Suspense fallback={<RouteFallback />}>
                  <Routes>
                    <Route path="/" element={<Home />} />
                    <Route path="/app" element={<Home />} />
                    <Route path="/app/data" element={<DataSectionLayout />}>
                      <Route index element={<DatasetsPage />} />
                      <Route path="new" element={<DatasetsPage />} />
                      <Route
                        path="new/:dataloaderName"
                        element={<DatasetsPage />}
                      />
                      <Route
                        path="datasets/new/*"
                        element={<Navigate to="/app/data/new" replace />}
                      />
                      <Route path="datasets/:id" element={<DatasetsPage />} />
                      <Route
                        path="documents/new/*"
                        element={<Navigate to="/app/data/new" replace />}
                      />
                      <Route path="documents/:id" element={<DatasetsPage />} />
                      <Route path="notebooks/new" element={<DatasetsPage />} />
                      <Route path="notebooks/:id" element={<DatasetsPage />} />
                      <Route path="hub" element={<HubContent />} />
                      <Route
                        path="hub/import/:datafileId/*"
                        element={<HubImportPage />}
                      />
                      <Route
                        path="hub/:sourceName/*"
                        element={<HubContent />}
                      />
                    </Route>
                    <Route path="/app/models" element={<ModelsPage />} />
                    <Route
                      path="/app/models/datasets/:id"
                      element={<ModelsPage />}
                    />
                    <Route
                      path="/app/models/sessions/:id"
                      element={<ModelsPage />}
                    />
                    <Route
                      path="/app/models/sessions/new/:taskName"
                      element={<ModelsPage />}
                    />
                    <Route
                      path="/app/models/sessions/:id/model/:runId"
                      element={<ModelsPage />}
                    />
                    <Route path="/app/generative" element={<Generative />} />
                    {/* RAG is an entry point of the Generative module, not a step
                    inside session creation, and the entry point *is* creating a
                    session: picking RAG used to land on a menu whose only card
                    was "new session", so starting one took two clicks. Existing
                    sessions are one click away in the left panel, which its own
                    provider scopes to RAG so the shared list stays separate.
                    Route matching is case-insensitive, so the previous
                    /app/generative/RAG/... links keep working. */}
                    <Route
                      path="/app/generative/rag"
                      element={
                        <RAGScope>
                          <RAGCreatePage />
                        </RAGScope>
                      }
                    />
                    <Route
                      path="/app/generative/rag/new"
                      element={<Navigate to="/app/generative/rag" replace />}
                    />
                    <Route
                      path="/app/generative/rag/sessions/:id"
                      element={
                        <RAGScope>
                          <RAGSessionPage />
                        </RAGScope>
                      }
                    />
                    {/* Documents belong to a session now, so that page is gone.
                    Prompts are shared templates again, with their own library
                    where create/delete and dependent sessions are explicit. */}
                    <Route
                      path="/app/generative/rag/documents"
                      element={<Navigate to="/app/generative/rag" replace />}
                    />
                    <Route
                      path="/app/generative/rag/prompts"
                      element={
                        <RAGScope>
                          <RAGPromptsPage />
                        </RAGScope>
                      }
                    />
                    <Route
                      path="/app/generative/sessions/new"
                      element={<Generative />}
                    />
                    <Route
                      path="/app/generative/sessions/new/:modelName"
                      element={<Generative />}
                    />
                    <Route
                      path="/app/generative/sessions/:id"
                      element={<SessionRouter />}
                    />
                    <Route path="/app/plugins/*" element={<PluginsPage />} />
                  </Routes>
                </Suspense>
              </AppShell>
            </GenerativeProvider>
          </ModelsProvider>
        </DatasetsProvider>
      </BrowserRouter>
    </TourRegistryProvider>
  );
}
export default App;
