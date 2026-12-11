import os
import pathlib
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).parents[2]
PROBE = pathlib.Path(__file__).with_name("data_folder_probe.py")
DATA_FOLDER_VARIABLES = ("DASHAI_LOCAL_PATH", "LOCAL_PATH", "DATABASE_URL")


def _scratch_home_env(home: pathlib.Path) -> dict:
    env = {
        name: value
        for name, value in os.environ.items()
        if name.upper() not in DATA_FOLDER_VARIABLES
    }
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    return env


def test_a_test_run_leaves_the_home_data_folder_alone(tmp_path):
    """Regression for 2026-12-10, when pytest wrote into a real ~/.DashAI.

    The run gets a scratch home and no data folder variable, so anything that
    falls back to the default data folder would create ``.DashAI`` there.
    """
    home = tmp_path / "home"
    home.mkdir()
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    env = _scratch_home_env(home)

    resolved_home = subprocess.run(
        [sys.executable, "-c", "import pathlib; print(pathlib.Path.home())"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert pathlib.Path(resolved_home) == home

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--rootdir",
            str(REPO_ROOT),
            str(PROBE),
        ],
        cwd=run_dir,
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )

    assert result.returncode == 0, result.stdout[-5000:] + result.stderr[-5000:]
    assert not (home / ".DashAI").exists()
