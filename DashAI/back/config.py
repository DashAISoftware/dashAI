import os

from pydantic_settings import BaseSettings

curr_path = os.path.dirname(os.path.realpath(__file__))
dashai_path = os.path.dirname(curr_path)


class DefaultSettings(BaseSettings):
    """Default settings for DashAI."""

    FRONT_BUILD_PATH: str = os.path.join(dashai_path, "front/build")
    BACK_PATH: str = os.path.join(dashai_path, "back")
    API_V0_STR: str = "/api/v0"
    API_V1_STR: str = "/api/v1"

    LOCAL_PATH: str = "~/.DashAI"
    SQLITE_DB_PATH: str = "db.sqlite"
    DATASETS_PATH: str = "datasets"
    IMAGES_PATH: str = "images"
    RUNS_PATH: str = "runs"
    PREPROCESSING_PATH: str = "preprocessing"
    EXPLANATIONS_PATH: str = "explanations"
    EXPLORATIONS_PATH: str = "explorations"
    DOCUMENTS_PATH: str = "documents"
    RAG_PATH: str = "RAG"
    NOTEBOOK_PATH: str = "notebook"
    DATAFILE_PATH: str = "datafiles"
    CREDENTIALS_KEY_PATH: str = ".credentials_key"
    COMPONENT_PATH: str = "components"
    UPDATES_PATH: str = "updates"

    # Ask GitHub whether a newer release exists. Turned off with the
    # UPDATE_CHECK_ENABLED=false environment variable.
    UPDATE_CHECK_ENABLED: bool = True
    # GitHub repository ("owner/name") whose releases are checked. Pointing it
    # at a fork with test releases (UPDATE_CHECK_REPOSITORY=me/DashAI) lets the
    # updater be tried end to end without touching the official releases.
    UPDATE_CHECK_REPOSITORY: str = "DashAISoftware/DashAI"

    # Browser origins allowed to call the API with credentials (CORS), as a
    # comma-separated list. Defaults to the dev frontend (Vite on port 3000).
    # Production is served from the same origin as the API, so it needs no
    # entry here unless a proxy changes the Host header. Set
    # CORS_ALLOWED_ORIGINS to add others (e.g. a remote host serving the
    # frontend). Never set it to "*": that, with credentials, lets any web page
    # the user visits call the API on their behalf.
    CORS_ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Host names the API answers to, as a comma-separated list (checked
    # against the request's Host header). Rejecting unknown hosts blocks DNS
    # rebinding, where a foreign site points its own name at 127.0.0.1 to talk
    # to the API as if it were same-origin. Add the name or IP you use to reach
    # a Docker or server deployment (e.g. ALLOWED_HOSTS=localhost,10.0.0.5).
    ALLOWED_HOSTS: str = "localhost,127.0.0.1"

    # Secret every API request must carry (see DashAI/back/api/launch_secret).
    # Empty means a new random secret per launch, handed to the browser in a
    # cookie when it opens the app. Set API_TOKEN to a fixed value for Docker or
    # server setups whose scripts call the API with "Authorization: Bearer".
    API_TOKEN: str = ""

    # Keep generative models loaded in the job worker between chat messages.
    MODEL_CACHE_ENABLED: bool = True
    # Seconds a cached model may stay unused before it is unloaded.
    MODEL_CACHE_IDLE_SECONDS: int = 300
