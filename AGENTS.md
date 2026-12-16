# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## What is DashAI

DashAI is a desktop/web graphical toolbox for training, evaluating, and deploying ML models. FastAPI backend + React frontend, optionally wrapped in PyWebView for a native desktop window. Python >= 3.11.

## Commands

### Backend

```bash
# Install (uv creates .venv, installs the package editable + the dev dependency group)
uv sync                  # add --extra cpu on machines without NVIDIA GPU
uv run pre-commit install

# Run dev server (if you synced with --extra cpu/cuda, pass the same
# --extra to uv run; a plain uv run re-syncs to the default torch build)
uv run python -m DashAI --no-browser --logging-level DEBUG

# Lint / format (must pass both before committing)
uv run ruff check --fix
uv run ruff format

# Run all tests (no setup needed; run one suite at a time, see Testing)
uv run pytest tests/

# Run a single test
uv run pytest tests/back/api/test_components_api.py -v
uv run pytest tests/back/api/test_components_api.py::test_function_name -v

# Database migrations (auto-runs on startup)
uv run alembic upgrade head
```

Dev dependencies live in `[dependency-groups] dev` in `pyproject.toml`; add or remove a dependency with `uv add <package>` / `uv remove <package>` (updates `pyproject.toml` + `uv.lock`).

### Frontend

```bash
cd DashAI/front

yarn install        # requires Node LTS + Yarn 3.5.0 (enforced by packageManager)
yarn start          # Vite dev server on http://localhost:3000
yarn build          # production build into DashAI/front/build
yarn lint           # runs eslint explicitly (uses eslint.config.js)
yarn typecheck      # tsc --noEmit over the .ts/.tsx files in src/
```

**Important:** there is no frontend test suite. Vite does not lint on `start` or `build`; ESLint only runs via the dedicated `yarn lint` command. Prettier is configured in `DashAI/front/.prettierrc` and runs via pre-commit.

## Architecture

```
Browser / PyWebView
  → React (port 3000 dev / port 8000 prod)
  → FastAPI (/api/v1/...)
  → Service layer → SQLite (SQLAlchemy + Alembic)
  → Huey job queue (async: training, conversion, exploration)
```

The frontend polls `GET /api/v1/job/changes` every second (`DashAI/front/src/utils/jobPoller.js`) for long-running task status; a single job's status is at `GET /api/v1/job/status/{task_id}`.

## Key files

| Path                                                       | Purpose                                                                                                               |
| ---------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `DashAI/__main__.py`                                       | CLI entry point (typer). Starts uvicorn + Huey consumer subprocess                                                    |
| `DashAI/back/app.py`                                       | FastAPI `create_app` factory                                                                                          |
| `DashAI/back/container.py`                                 | DI container (`kink`) — config, DB engine, ComponentRegistry, job queue                                               |
| `DashAI/back/initial_components.py`                        | **Registers all components on startup.** Add new ML components here in `get_initial_components()`                     |
| `DashAI/back/dependencies/config_builder.py`               | Builds config dict (paths, logging, calls `get_initial_components()`)                                                 |
| `DashAI/back/dependencies/registry/component_registry.py`  | `ComponentRegistry` — resolves components by name string                                                              |
| `DashAI/back/api/api_v1/endpoints/`                        | REST endpoints — each file is a FastAPI router                                                                        |
| `DashAI/back/api/api_v1/api.py`                            | Mounts all endpoint routers on `api_router_v1`                                                                        |
| `DashAI/back/core/schema_fields/`                          | Type system driving dynamic frontend forms                                                                            |
| `DashAI/back/units/`                                       | `BaseUnit` steps that jobs are composed of                                                                            |
| `DashAI/back/plugins/`                                     | Plugin system (PyPI packages with `dashai.plugins` entry point)                                                       |
| `DashAI/front/src/components/shared/`                      | `FormSchema*.jsx` auto-generate forms from backend component schemas                                                  |
| `DashAI/front/src/components/configurableObject/`          | Input widgets used by those forms                                                                                     |
| `DashAI/front/src/pages/generative/SessionRouter.jsx`      | Redirects RAG sessions reached at `/app/generative/sessions/:id` to `/app/generative/rag/sessions/:id`                |
| `DashAI/front/src/pages/generative/RAG/`                   | `RAGCreatePage` (`/app/generative/rag`, starts a session) and `RAGPromptsPage` (`/app/generative/rag/prompts`)        |
| `DashAI/front/src/pages/generative/RAGSession/`            | `RAGSessionPage.jsx` (the RAG session view at `/app/generative/rag/sessions/:id`) and `retrieverKinds.js`             |
| `DashAI/front/src/pages/generative/RAGSession/advanced/`   | Advanced configuration: `*AdvancedModal` modals, `*ConfigurationStep` steps, `CompositeRetrieverBuilder`              |
| `DashAI/front/src/pages/generative/RAGSession/components/` | `sectionUtils.jsx`: localized description and prompt template highlighting helpers                                    |
| `DashAI/front/src/components/generative/RAG/`              | RAG UI pieces: `RAGConfigPanel`, documents bar and pickers, prompt editor and library modals, retrieval trace         |

## Key patterns

**ComponentRegistry** — all ML components (models, metrics, converters, dataloaders, explorers, explainers, tasks, optimizers, jobs, units) are registered at startup and resolved by name string. To add a new component: subclass the relevant base, define its schema, and add it to `get_initial_components()` in `DashAI/back/initial_components.py`.

**Schema / type system** — every component declares parameters using `BaseSchema` + field classes (`IntField`, `FloatField`, `ComponentField`, `UnionType`, etc.) with `MultilingualString` labels. The frontend uses these schemas to auto-generate configuration forms.

**Dependency injection (`kink`)** — singletons (config, DB engine, ComponentRegistry, job queue) live in the `di` container. Use `@inject` to receive them. Config is accessed as `di["config"]` and includes `INITIAL_COMPONENTS`.

**Huey job queue** — in dev mode the Huey consumer runs as a subprocess spawned from `__main__.py`; in PyInstaller bundles it runs as a daemon thread due to limitations with frozen executables.

## RAG Module

DashAI includes a **Retrieval-Augmented Generation (RAG)** module — a 4-stage pipeline (Document Loading → Chunking → Retrieval → Generation) for chatting with your documents.

- **Backend:** `DashAI/back/models/RAG/` — pipeline orchestrator (RAGPipeline), abstract factory (RAGModelsFactory), sub-factories for prompts/chunking/retrievers/LLMs, retriever repository (all SQL), document loader, chunk-set caching.
- **Frontend:** `DashAI/front/src/pages/generative/RAG/` (create page, prompt library), `DashAI/front/src/pages/generative/RAGSession/` (`RAGSessionPage` and the advanced configuration modals) and `DashAI/front/src/components/generative/RAG/` (configuration panel, documents, prompts, retrieval trace).
- **Jobs:** `RAGJob` (`DashAI/back/job/RAG_job.py`) extends `BaseJob` to run the RAG pipeline as a background task.
- **Full docs (backend + frontend):** See [`docs/RAG/`](./docs/RAG/) for the overview, backend architecture, frontend architecture, execution flow, known limitations, document processing, future work, and configuration help.

## Testing

- Backend tests need no setup: API test modules build the app on a SQLite file at the relative `tmp/db.sqlite`, copied from a template migrated once per session (`tests/back/conftest.py`).
- Key fixtures in `tests/back/conftest.py`: `test_path`, `test_datasets_path`, `test_job_queue`.
- Job queue tests: `test_job_queue.set_test_mode(immediate=True)` runs tasks synchronously.
- API tests use FastAPI `TestClient` defined in `tests/back/api/conftest.py` (module-scoped).
- **Never run two test processes against the same worktree.** `tests/back/conftest.py` pins `TEST_PATH` to a *relative* `tmp/`, and each client fixture deletes it, so a second suite (or a live `python -m DashAI` started from the same directory) wipes the first one's database mid-run. The symptoms are phantom failures: `WinError 32` on `tmp/db.sqlite`, `table dataset already exists`, `Online migration expected to match one row ... 0 found`, and 409 "must be downloaded first". Run suites one at a time; to run one while another process may be using `tmp/`, start it from an isolated directory with `PYTHONPATH` pointing at the repo root.

## Adding new things

**New ML model or converter:** subclass `BaseModel` / `BaseConverter`, define schema, register in `DashAI/back/initial_components.py::get_initial_components()`.

**New API endpoint:** add file in `DashAI/back/api/api_v1/endpoints/`, include its router in `DashAI/back/api/api_v1/api.py`.

**New async job:** subclass `BaseJob`, dispatch via `job_queue.put(job)` (or `POST /api/v1/job/` with `job_type` and `kwargs`), track status through the `/api/v1/job` API.

## Data at runtime

Default path `~/.DashAI/`; change it with `--local-path` (`python -m DashAI` overwrites `DASHAI_LOCAL_PATH` with that flag's value, so setting the env var has no effect):
`db.sqlite`, `job_queue.db`, `datasets/`, `runs/`, `explanations/`, `notebook/`, `documents/`, `RAG/`, `images/`, `datafiles/`, `preprocessing/`, `components/`, `updates/`, `plugins/`, `.credentials_key`

## CI

Workflows in `.github/workflows/`:

- `build-test.yaml`: on pull requests and pushes to `develop`/`production`, runs `yarn lint`, `yarn typecheck` and `yarn build`, then pytest on Ubuntu, Windows and macOS (Python 3.11, 3.12 and 3.13 on pull requests; 3.12 on pushes).
- `pre-commit.yaml`: runs every pre-commit hook on each push and pull request.
- `db-migrations.yaml`: Alembic upgrade, downgrade and upgrade again, pending autogenerate check, and upgrade of databases created on previous releases.
- `translations.yml`: frontend (`yarn i18next-cli status`) and backend (`scripts/check_translations.py lint`) translation coverage on pull requests.
- `frozen-smoke.yaml`: PyInstaller multiprocessing smoke test on pull requests that touch the entry points or the job queue.
- `docs.yaml`: builds and deploys the Docusaurus site on pushes to `develop`/`production`.
- `publish.yml`: on push to `production`, builds the frontend, publishes to PyPI, builds the Windows, macOS and Linux AppImage installers, and creates the GitHub release.
