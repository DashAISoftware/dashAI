"""Probe run by test_home_data_folder.py in a pytest subprocess.

Its name keeps pytest from collecting it with the rest of the suite. Every call
below falls back to ``~/.DashAI`` when nothing points it at another data folder.
"""

from DashAI.back.app import create_app
from DashAI.back.dependencies.job_queues import huey_job_queue
from DashAI.back.plugins.environment import activate_plugins_directory


def test_default_data_folder_users_run():
    assert huey_job_queue.huey.name == "job_queue"
    assert activate_plugins_directory().is_dir()

    app = create_app(logging_level="ERROR", enable_seeding=False)
    app.container._services["engine"].dispose()
