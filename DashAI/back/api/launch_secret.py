"""Per-launch secret that ties API requests to dashAI's own frontend.

The API has no login, and CORS only hides responses: a foreign page can still
send simple requests (form posts, uploads, plain GETs) that take effect. To
tell dashAI's own frontend apart, every launch generates a random secret that
the backend hands to the browser in an ``HttpOnly`` + ``SameSite=Strict``
cookie when it serves the app (or through the bootstrap endpoint the dev
frontend calls). Script code cannot read that cookie, and the browser only
attaches it to requests that come from dashAI itself, so requests started by a
foreign page arrive without it and are refused.

Non-browser clients (scripts, server deployments) can send the secret in an
``Authorization: Bearer`` header; set ``API_TOKEN`` to make it a known, fixed
value instead of a random one.
"""

import secrets
from typing import Iterable

from kink import di
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

COOKIE_NAME = "dashai_launch"
ERROR_CODE = "launch_secret_required"


def new_launch_secret(configured: str = "") -> str:
    """Return the configured API token, or a fresh random secret.

    Parameters
    ----------
    configured : str
        The ``API_TOKEN`` setting. Empty means "generate one for this launch".

    Returns
    -------
    str
        The secret every protected request must carry.
    """
    return configured or secrets.token_urlsafe(32)


def set_launch_cookie(response: Response) -> None:
    """Hand the current launch secret to the browser.

    Parameters
    ----------
    response : Response
        The response that will carry the ``Set-Cookie`` header.
    """
    response.set_cookie(
        COOKIE_NAME,
        di["launch_secret"],
        httponly=True,
        samesite="strict",
        path="/",
    )


def has_launch_secret(connection: HTTPConnection) -> bool:
    """Tell whether a request carries the current launch secret.

    The secret is read from the launch cookie, or from an
    ``Authorization: Bearer`` header for non-browser clients.

    Parameters
    ----------
    connection : HTTPConnection
        The incoming HTTP request or websocket handshake.

    Returns
    -------
    bool
        True when the supplied secret matches the current one.
    """
    supplied = connection.cookies.get(COOKIE_NAME)
    if not supplied:
        scheme, _, token = connection.headers.get("authorization", "").partition(" ")
        if scheme.lower() == "bearer":
            supplied = token.strip()
    if not supplied:
        return False
    return secrets.compare_digest(
        supplied.encode("utf-8"), di["launch_secret"].encode("utf-8")
    )


class LaunchSecretMiddleware:
    """Refuse API requests that do not carry the launch secret.

    Parameters
    ----------
    app : ASGIApp
        The wrapped application.
    protected_prefix : str
        Requests whose path starts with this prefix need the secret.
    exempt_paths : Iterable[str]
        Exact paths under the prefix that stay open (the bootstrap endpoint
        that hands the cookie out).
    """

    def __init__(
        self, app: ASGIApp, protected_prefix: str, exempt_paths: Iterable[str]
    ) -> None:
        self.app = app
        self.protected_prefix = protected_prefix
        self.exempt_paths = frozenset(exempt_paths)

    def _needs_secret(self, scope: Scope) -> bool:
        if scope["type"] not in ("http", "websocket"):
            return False
        path = scope["path"]
        if not path.startswith(self.protected_prefix) or path in self.exempt_paths:
            return False
        # CORS preflights never carry cookies; CORSMiddleware answers them.
        return not (scope["type"] == "http" and scope["method"] == "OPTIONS")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._needs_secret(scope) or has_launch_secret(HTTPConnection(scope)):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await WebSocketClose(code=1008)(scope, receive, send)
            return
        response = JSONResponse(
            {
                "detail": "This request did not come from the dashAI app.",
                "code": ERROR_CODE,
            },
            status_code=401,
        )
        await response(scope, receive, send)
