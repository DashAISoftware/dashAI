import gzip
import mimetypes
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from kink import di, inject
from starlette.concurrency import run_in_threadpool

from DashAI.back.api.launch_secret import set_launch_cookie

mimetypes.add_type("text/javascript", ".js")

router = APIRouter()

ASSET_CACHE_CONTROL = "public, max-age=31536000, immutable"
COMPRESSIBLE_ASSET_SUFFIXES = (".js", ".css")


@lru_cache(maxsize=512)
def _gzip_asset(path: str, mtime_ns: int) -> bytes:
    """Compress a build asset once per file version.

    Parameters
    ----------
    path : str
        Absolute path of the asset.
    mtime_ns : int
        Modification time of the asset, so a rebuilt file is compressed again.

    Returns
    -------
    bytes
        The gzip compressed content.
    """
    return gzip.compress(Path(path).read_bytes(), compresslevel=6)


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
    request: Request,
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
        stat = os.stat(path)
        if not file.startswith("assets/"):
            return FileResponse(path)
        headers = {"Cache-Control": ASSET_CACHE_CONTROL, "Vary": "Accept-Encoding"}
        accepts_gzip = "gzip" in request.headers.get("accept-encoding", "")
        if accepts_gzip and path.suffix in COMPRESSIBLE_ASSET_SUFFIXES:
            body = await run_in_threadpool(_gzip_asset, str(path), stat.st_mtime_ns)
            headers["Content-Encoding"] = "gzip"
            return Response(
                body,
                media_type=mimetypes.guess_type(path.name)[0],
                headers=headers,
            )
        return FileResponse(path, headers=headers)
    except FileNotFoundError:
        return RedirectResponse(url="/app/")
