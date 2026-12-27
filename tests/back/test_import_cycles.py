"""Importing the container first must not hit an import cycle.

The Huey worker imports ``DashAI.back.container`` before anything else. A cycle
on that path leaves every job failing at worker start while the API, which
imports the modules in another order, keeps working, so the rest of the suite
does not notice it.
"""

import subprocess
import sys


def test_the_container_imports_first_in_a_fresh_interpreter():
    result = subprocess.run(
        [sys.executable, "-c", "import DashAI.back.container"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
