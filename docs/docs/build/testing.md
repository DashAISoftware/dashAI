---
title: Testing
sidebar_label: Testing
sidebar_position: 4
---

# Testing

## Backend Tests

Backend tests use **pytest**.

### Run All Tests

```bash
uv run pytest tests/ -v
```

### Run a Single Test File

```bash
uv run pytest tests/back/api/test_components_api.py -v
```

### Run a Single Test by Name

```bash
uv run pytest tests/back/api/test_components_api.py::test_name -v
```

### Run with Coverage

```bash
uv run pytest tests/ --cov=DashAI --cov-report=html
```

## Frontend Checks

The frontend has no test suite. CI checks it with lint, type checking and a production build:

```bash
cd DashAI/front
yarn lint
yarn typecheck
yarn build
```

## Test Structure

```
tests/
├── back/
│   ├── api/            # API endpoint tests
│   ├── job_queue/      # Job queue and job execution tests
│   ├── models/         # Model component tests
│   ├── converters/     # Converter tests
│   ├── exploration/    # Explorer tests
│   └── ...
└── docs/               # Documentation generator tests
```

## CI

GitHub Actions runs the test suite on Ubuntu, Windows, and macOS:

- **Pull requests**: Python 3.11, 3.12, and 3.13
- **Pushes to `develop` and `production`**: Python 3.12

The same workflow checks the frontend with lint, type checking, and a production build.

Additional CI checks:

- **pre-commit**: Ruff linting, formatting, and other hooks, on every push and PR
- **db-migrations**: Alembic history, upgrade, reversibility, and upgrade from previous releases (see [Database Migrations](/build/migrations))
- **translations**: translation coverage of the frontend and the backend, on PRs
- **frozen smoke test**: checks the packaged (PyInstaller) app still starts its workers, on PRs that change the entry point or the job queue
- **docs**: builds and publishes this site after a merge into `develop` or `production`; it does not run on PRs

## Writing Tests

Backend tests follow pytest conventions:

```python
from fastapi.testclient import TestClient


def test_get_component_by_id_not_found(client: TestClient):
    response = client.get("/api/v1/component/TestTask99/")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Component TestTask99 not found in the registry."
    }
```

A `client` fixture (`tests/back/api/conftest.py`) creates a test FastAPI app per test module. Its data directory is a relative `tmp/` folder, and its SQLite database `tmp/db.sqlite` is copied from a template migrated once per test session.

Other shared fixtures are in `tests/back/conftest.py`: `test_path` and `test_datasets_path` give the test folders, and `test_job_queue` creates a job queue that runs each job right away (`set_test_mode(immediate=True)`).
