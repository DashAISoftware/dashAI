from pathlib import Path

import pytest

from DashAI.back.core.stored_paths import (
    StoredPathError,
    copy_stored_entry,
    copy_stored_tree,
)

UNCOPYABLE_SOURCES = {
    "empty_string": lambda root: "",
    "none": lambda root: None,
    "empty_path": lambda root: Path(""),
    "dot": lambda root: ".",
    "relative_under_empty_base": lambda root: Path("") / "dataset",
    "missing_absolute": lambda root: root / "gone",
}


@pytest.fixture(name="working_directory")
def a_working_directory_with_a_dataset_folder(tmp_path, monkeypatch):
    cwd = tmp_path / "cwd"
    (cwd / "dataset").mkdir(parents=True)
    (cwd / "dataset" / "data.arrow").write_bytes(b"arrow")
    (cwd / "pyproject.toml").write_text("[project]", encoding="utf-8")
    monkeypatch.chdir(cwd)
    return cwd


@pytest.mark.parametrize("copy", [copy_stored_tree, copy_stored_entry])
@pytest.mark.parametrize("source", UNCOPYABLE_SOURCES.values(), ids=UNCOPYABLE_SOURCES)
def test_failed_dataset_path_never_copies_the_working_directory(
    working_directory, tmp_path, copy, source
):
    destination = tmp_path / "datasets" / "b196c4c6"

    with pytest.raises(StoredPathError):
        copy(source(tmp_path), destination)

    assert not destination.exists()
