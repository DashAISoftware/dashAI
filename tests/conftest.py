"""Keep every test run off the user's real dashAI data folder.

Importing DashAI modules can resolve the data folder from ``DASHAI_LOCAL_PATH``
or from the ``LOCAL_PATH`` setting, and both fall back to ``~/.DashAI``. This
module is the first conftest pytest loads for any test under ``tests/``, so it
points both at a fresh temporary folder before any DashAI import, unless
``DASHAI_LOCAL_PATH`` is already set, and removes that folder at the end.
"""

import os
import shutil
import tempfile

_SCRATCH_LOCAL_PATH = None

if not os.environ.get("DASHAI_LOCAL_PATH"):
    _SCRATCH_LOCAL_PATH = tempfile.mkdtemp(prefix="dashai-tests-")
    os.environ["DASHAI_LOCAL_PATH"] = _SCRATCH_LOCAL_PATH

os.environ.setdefault("LOCAL_PATH", os.environ["DASHAI_LOCAL_PATH"])


def pytest_unconfigure():
    if _SCRATCH_LOCAL_PATH is not None:
        shutil.rmtree(_SCRATCH_LOCAL_PATH, ignore_errors=True)
