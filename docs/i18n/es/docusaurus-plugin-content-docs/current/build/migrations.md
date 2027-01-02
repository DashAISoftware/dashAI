---
title: Migraciones de Base de Datos
sidebar_label: Migraciones de Base de Datos
sidebar_position: 3
---

# Migraciones de Base de Datos

Las migraciones del esquema de base de datos de dashAI se hacen con **Alembic** y se ejecutan automáticamente al iniciar la aplicación.

## Aplicar Migraciones

Para ejecutar todas las migraciones pendientes manualmente (desde la raíz del repositorio, donde está `alembic.ini`):

```bash
uv run alembic upgrade head
```

## Crear una Nueva Migración

Después de modificar los modelos SQLAlchemy en `DashAI/back/dependencies/database/models.py`:

```bash
uv run alembic revision --autogenerate -m "description of changes"
```

El archivo de migración generado se guarda en `DashAI/alembic/versions/` y debe ser incluido en el repositorio.

:::tip
Siempre revisa el archivo de migración generado automáticamente antes de aplicarlo. Alembic no siempre detecta correctamente cambios complejos (como renombrado de columnas o cambios en restricciones).
:::

## Revertir

Revertir la migración más reciente:

```bash
uv run alembic downgrade -1
```

Revertir a una revisión específica:

```bash
uv run alembic downgrade <revision_id>
```

## Verificar Estado

```bash
# Migración aplicada actualmente
uv run alembic current

# Historial completo de migraciones
uv run alembic history
```

## Verificaciones en CI

El pipeline de CI ejecuta verificaciones de migraciones en cada PR y en cada push a `develop`:

- Las migraciones publicadas conservan sus revisiones padre, para no reescribir el historial
- `alembic upgrade head`: verificar que las migraciones se aplican correctamente
- `alembic downgrade base` / `alembic upgrade head`: verificar reversibilidad
- Verificación de consistencia del esquema: verificar que el esquema final coincide con los modelos SQLAlchemy
- Actualizar bases de datos creadas con las últimas ocho versiones publicadas

## Ubicación de la Base de Datos

La base de datos principal se almacena en `~/.DashAI/db.sqlite`. La cola de jobs usa una base de datos separada en `~/.DashAI/job_queue.db`. Para usar otra carpeta de datos, inicia dashAI con `--local-path`.

Alembic elige la base de datos en este orden:

1. `-x url=...` en la línea de comandos, por ejemplo `uv run alembic -x url=sqlite:///ruta/db.sqlite upgrade head`
2. La variable de entorno `DATABASE_URL`
3. `db.sqlite` en la carpeta indicada por `DASHAI_LOCAL_PATH`, o si no, `~/.DashAI`
