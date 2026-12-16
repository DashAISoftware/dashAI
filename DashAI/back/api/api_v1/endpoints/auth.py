from typing import Dict

from fastapi import APIRouter, Response

from DashAI.back.api.launch_secret import set_launch_cookie

router = APIRouter()


@router.get("/launch")
async def start_launch_session(response: Response) -> Dict[str, bool]:
    """Hand the browser this launch's secret cookie.

    The backend sets the cookie itself when it serves the app at ``/app/``.
    The dev frontend is served by Vite instead, so it calls this endpoint once
    on start (and again after a backend restart) to get the cookie.

    This endpoint is open on purpose: the cookie is ``HttpOnly`` and
    ``SameSite=Strict``, so a foreign page that calls it can neither read the
    secret nor make the browser attach it to its own requests.

    Parameters
    ----------
    response : Response
        The response that carries the ``Set-Cookie`` header.

    Returns
    -------
    dict
        ``{"ok": True}``.
    """
    set_launch_cookie(response)
    return {"ok": True}
