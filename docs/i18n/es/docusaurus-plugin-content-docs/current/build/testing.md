---
title: Testing
sidebar_label: Testing
sidebar_position: 4
---

# Testing

## Tests del Backend

Los tests del backend usan **pytest**.

### Ejecutar Todos los Tests

```bash
uv run pytest tests/ -v
```

### Ejecutar un Archivo de Test Específico

```bash
uv run pytest tests/back/api/test_components_api.py -v
```

### Ejecutar un Test por Nombre

```bash
uv run pytest tests/back/api/test_components_api.py::test_name -v
```

### Ejecutar con Cobertura

```bash
uv run pytest tests/ --cov=DashAI --cov-report=html
```

## Verificaciones del Frontend

El frontend no tiene suite de tests. CI lo verifica con lint, chequeo de tipos y un build de producción:

```bash
cd DashAI/front
yarn lint
yarn typecheck
yarn build
```

## Estructura de Tests

```
tests/
├── back/
│   ├── api/            # Tests de endpoints de la API
│   ├── job_queue/      # Tests de la cola y de ejecución de jobs
│   ├── models/         # Tests de componentes de modelos
│   ├── converters/     # Tests de converters
│   ├── exploration/    # Tests de explorers
│   └── ...
└── docs/               # Tests del generador de documentación
```

## CI

GitHub Actions ejecuta la suite de tests en Ubuntu, Windows y macOS:

- **Pull requests**: Python 3.11, 3.12 y 3.13
- **Push a `develop` y `production`**: Python 3.12

El mismo workflow revisa el frontend con lint, verificación de tipos y un build de producción.

Verificaciones adicionales en CI:

- **pre-commit**: linting con Ruff, formateo y otros hooks, en cada push y PR
- **db-migrations**: historial de Alembic, upgrade, reversibilidad y actualización desde versiones anteriores (ver [Migraciones de Base de Datos](/build/migrations))
- **translations**: cobertura de traducciones del frontend y del backend, en los PR
- **frozen smoke test**: verifica que la app empaquetada (PyInstaller) siga iniciando sus procesos, en los PR que cambian el punto de entrada o la cola de jobs
- **docs**: construye y publica este sitio después de un merge a `develop` o `production`; no corre en los PR

## Escribir Tests

Los tests del backend siguen las convenciones de pytest:

```python
from fastapi.testclient import TestClient


def test_get_component_by_id_not_found(client: TestClient):
    response = client.get("/api/v1/component/TestTask99/")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Component TestTask99 not found in the registry."
    }
```

Un fixture `client` (`tests/back/api/conftest.py`) crea una aplicación FastAPI de prueba por cada módulo de tests. Su directorio de datos es una carpeta relativa `tmp/`, y su base de datos SQLite `tmp/db.sqlite` se copia desde una plantilla migrada una sola vez por sesión de tests.

Otros fixtures compartidos están en `tests/back/conftest.py`: `test_path` y `test_datasets_path` entregan las carpetas de prueba, y `test_job_queue` crea una cola de jobs que ejecuta cada job de inmediato (`set_test_mode(immediate=True)`).
