import json
import logging
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from kink import di

from DashAI.back.dependencies.database.models import Dataset, Folder

logger = logging.getLogger(__name__)

_SEED_ZIP = Path(__file__).parent / "seed_datasets.zip"
_MANIFEST = Path(__file__).parent / "manifest.json"
# Names of the example datasets this install was already given. Seeding only
# adds the manifest entries missing from it, so a new example reaches existing
# installs while one the user deleted, renamed or moved does not come back.
_SEED_RECORD = ".seeded_datasets.json"
# Installs seeded before the record existed carry this marker, and were given
# exactly these datasets.
_LEGACY_SENTINEL = ".seeded_v2"
_LEGACY_SEEDED = (
    "languages",
    "students",
    "spanish-mnist",
    "energy",
    "auditory-skills",
    "cifar10-subset",
)


def seed_datasets_if_first_run() -> None:
    """Seed the example datasets this install has not been given yet.

    Seeding never deletes: datasets in the example folder may hold the user's
    sessions, runs and notebooks, or be the user's own datasets moved there.
    """
    config = di["config"]
    session_factory = di["session_factory"]

    local_path = Path(config["LOCAL_PATH"])
    record_path = local_path / _SEED_RECORD
    seeded = _read_seed_record(record_path, local_path)

    if not _SEED_ZIP.exists():
        logger.warning("Seed zip not found at %s - skipping seeding.", _SEED_ZIP)
        return

    if not _MANIFEST.exists():
        logger.error("manifest.json not found at %s - aborting seeding.", _MANIFEST)
        return

    with _MANIFEST.open() as f:
        raw = "\n".join(line for line in f if not line.lstrip().startswith("//"))
        manifest: dict = json.loads(raw)

    pending = [name for name in manifest if name not in seeded]
    if not pending:
        if not record_path.exists():
            _write_seed_record(record_path, seeded)
        return

    logger.info("Seeding example datasets %s from %s.", pending, _SEED_ZIP)

    datasets_path = Path(config["DATASETS_PATH"])
    folder_id = _get_or_create_example_folder(session_factory)

    tmp_dir = Path(tempfile.mkdtemp())
    try:
        with zipfile.ZipFile(_SEED_ZIP) as zf:
            zf.extractall(tmp_dir)

        for dataset_name in pending:
            meta = manifest[dataset_name]
            dataset_dir = tmp_dir / dataset_name
            if not dataset_dir.is_dir():
                logger.warning("Folder '%s' not found in zip - skipping.", dataset_name)
                continue
            if _seed_one(
                dataset_dir,
                dataset_name,
                meta.get("total_rows"),
                meta.get("total_columns"),
                datasets_path,
                session_factory,
                folder_id,
            ):
                seeded.add(dataset_name)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    _write_seed_record(record_path, seeded)
    logger.info("Dataset seeding complete.")


def _read_seed_record(record_path: Path, local_path: Path) -> set:
    """Return the example dataset names this install was already given."""
    if record_path.exists():
        try:
            return set(json.loads(record_path.read_text()))
        except (OSError, ValueError, TypeError):
            logger.exception("Unreadable seed record %s - rebuilding it.", record_path)
    if (local_path / _LEGACY_SENTINEL).exists():
        return set(_LEGACY_SEEDED)
    return set()


def _write_seed_record(record_path: Path, seeded: set) -> None:
    """Persist the example dataset names this install was given."""
    try:
        record_path.write_text(json.dumps(sorted(seeded), indent=2))
    except OSError:
        logger.exception("Could not write the seed record %s.", record_path)


def _get_or_create_example_folder(session_factory) -> int | None:
    """Get or create the 'Example datasets' folder and return its id."""
    folder_name = "Example datasets"
    try:
        with session_factory() as db:
            existing = db.query(Folder).filter(Folder.name == folder_name).first()
            if existing:
                return existing.id
            folder = Folder(name=folder_name)
            db.add(folder)
            db.commit()
            db.refresh(folder)
            logger.info("Created folder '%s'.", folder_name)
            return folder.id
    except Exception:
        logger.exception("Failed to get or create folder '%s'.", folder_name)
        return None


def _seed_one(
    src_dir: Path,
    dataset_name: str,
    total_rows: int,
    total_columns: int,
    datasets_path: Path,
    session_factory,
    folder_id: int = None,
) -> bool:
    """Copy a single pre-processed dataset folder and register it in the DB.

    Returns
    -------
    bool
        True when a dataset with this name exists afterwards (seeded now or
        already there), False when seeding it failed and should be retried.
    """
    try:
        with session_factory() as db:
            if db.query(Dataset).filter(Dataset.name == dataset_name).first():
                logger.debug("Dataset '%s' already in DB - skipping.", dataset_name)
                return True
    except Exception:
        logger.exception("DB check failed for dataset '%s'.", dataset_name)
        return False

    dest = datasets_path / dataset_name
    try:
        shutil.copytree(src_dir, dest)
    except FileExistsError:
        logger.warning(
            "Dataset folder '%s' already exists without its row - skipping.",
            dataset_name,
        )
        return False
    except Exception:
        logger.exception("Failed to copy dataset '%s'.", dataset_name)
        return False

    try:
        with session_factory() as db:
            entry = Dataset(
                name=dataset_name,
                file_path=os.path.realpath(dest),
                total_rows=total_rows,
                total_columns=total_columns,
                folder_id=folder_id,
            )
            entry.set_status_as_finished()
            db.add(entry)
            db.commit()
            logger.info("Seeded dataset '%s'.", dataset_name)
            return True
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        logger.exception("DB insert failed for dataset '%s'.", dataset_name)
        return False
