import mimetypes
import os
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, RedirectResponse
from kink import di, inject

from DashAI.back.api.launch_secret import set_launch_cookie

mimetypes.add_type("text/javascript", ".js")

router = APIRouter()


# React router should handle paths under /app, which are defined in index.html
@router.get("/app/{full_path:path}")
@inject
async def read_index(
    config: Dict[str, Any] = Depends(lambda: di["config"]),
):
    front_build_path = config["FRONT_BUILD_PATH"]
    index_path = Path(f"{front_build_path}/index.html").absolute()
    # Avoids caching of index.html (forces reload of front on every request)
    response = FileResponse(index_path)
    response.headers["Cache-Control"] = "no-cache"
    response.headers["Expires"] = "0"
    # Opening the app is what hands the browser this launch's API secret.
    set_launch_cookie(response)
    return response


# Serving static files
@router.get("/{file:path}")
@inject
async def serve_files(
    file: str,
    config: Dict[str, Any] = Depends(lambda: di["config"]),
):
    front_build_path = config["FRONT_BUILD_PATH"]
    try:
        if file == "":
            return RedirectResponse(url="/app/")
        base = Path(front_build_path).resolve()
        # resolve() collapses any ".." so we see the real target; absolute()
        # would leave them in the string and let the OS walk out of base when
        # the file is opened (path traversal). Refuse anything outside base.
        path = (base / file).resolve()
        if not path.is_relative_to(base):
            return RedirectResponse(url="/app/")
        os.stat(path)
        return FileResponse(path)
    except FileNotFoundError:
        return RedirectResponse(url="/app/")
