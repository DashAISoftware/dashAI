---
title: Testing
sidebar_label: Testing
sidebar_position: 4
---

# Testing

## Tests del Backend

dashAI usa **pytest** para los tests del backend.

### Ejecutar Todos los Tests

```bash
pytest -v
```

### Ejecutar un Archivo de Test Específico

```bash
pytest tests/back/api/test_components_api.py -v
```

### Ejecutar un Test por Nombre

```bash
pytest tests/back/api/test_components_api.py::test_name -v
```

### Ejecutar con Cobertura

```bash
pytest --cov=DashAI --cov-report=html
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

GitHub Actions ejecuta la suite completa de tests en cada PR y push sobre:

- **Versiones de Python**: 3.11, 3.12, 3.13
- **Sistemas operativos**: Ubuntu, Windows, macOS

Verificaciones adicionales en CI:

- **pre-commit**: Linting con Ruff, formateo y otros hooks
- **db-migrations**: Verificaciones de upgrade/downgrade/reversibilidad con Alembic
- **docs**: Build de Docusaurus

## Escribir Tests

Los tests del backend siguen las convenciones de pytest:

```python
def test_create_dataset(client, tmp_path):
    # Arrange
    csv_file = tmp_path / "test.csv"
    csv_file.write_text("a,b\n1,2\n3,4")

    # Act
    response = client.post("/api/v1/dataset/", files={"file": open(csv_file)})

    # Assert
    assert response.status_code == 201
    assert response.json()["name"] == "test"
```

Un fixture `client` (`tests/back/api/conftest.py`) crea una aplicación FastAPI de prueba por cada módulo de tests. Su directorio de datos es una carpeta relativa `tmp/`, y su base de datos SQLite `tmp/db.sqlite` se copia desde una plantilla migrada una sola vez por sesión de tests.
