"""Paths built from outside input stay inside the folder they belong to."""

import sys

import pytest

from DashAI.back.core.safe_paths import resolve_inside


def test_a_path_inside_the_folder_is_kept(tmp_path):
    assert resolve_inside(tmp_path, "a/b.png") == (tmp_path / "a" / "b.png").resolve()


@pytest.mark.parametrize("escape", ["../secret.txt", "a/../../secret.txt"])
def test_dot_dot_that_leaves_the_folder_is_refused(tmp_path, escape):
    assert resolve_inside(tmp_path / "images", escape) is None


def test_an_absolute_path_is_refused(tmp_path):
    outside = tmp_path / "secret.txt"

    assert resolve_inside(tmp_path / "images", str(outside)) is None


def test_a_symlink_out_of_the_folder_is_refused(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    (tmp_path / "secret.txt").write_text("x")
    try:
        (images / "link.txt").symlink_to(tmp_path / "secret.txt")
    except OSError:
        pytest.skip("symlinks are not available here")

    assert resolve_inside(images, "link.txt") is None


@pytest.mark.skipif(sys.platform != "win32", reason="backslash is a separator")
def test_a_backslash_that_climbs_out_is_refused_on_windows(tmp_path):
    assert resolve_inside(tmp_path / "images", "..\\secret.txt") is None
