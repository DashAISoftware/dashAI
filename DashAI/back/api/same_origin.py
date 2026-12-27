"""Refuses the writes and websockets that another page asks of dashAI.

Browsers take every port of a host as the same site, so the launch cookie also
travels with the requests of a page that another program serves on another port
of this computer. The browser says in the ``Origin`` header which page sends a
request, and page code cannot change it: that tells those requests apart.

Programs that are not a browser send no origin and only need the launch
secret. Reads stay open because the browser already hides their response from
other origins. It does not hide what arrives through a websocket, so opening
one is checked like a write.
"""

from typing import Iterable

from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from DashAI.back.core.utils import MultilingualString

ERROR_CODE = "other_origin"
READ_METHODS = frozenset(("GET", "HEAD", "OPTIONS"))
DEFAULT_PORTS = {"http": ":80", "https": ":443"}
REFUSED = MultilingualString(
    en="dashAI did not accept this request because it comes from {origin}, and "
    "dashAI answers at {host}. If you open dashAI through a proxy, whoever manages "
    "it has to add {origin} to CORS_ALLOWED_ORIGINS, or make the proxy keep the "
    "Host header.",
    es="dashAI no aceptó esta solicitud porque viene de {origin} y dashAI responde "
    "en {host}. Si abres dashAI a través de un proxy, quien lo administra debe "
    "agregar {origin} a CORS_ALLOWED_ORIGINS, o hacer que el proxy conserve el "
    "encabezado Host.",
    pt="O dashAI não aceitou esta solicitação porque ela vem de {origin} e o dashAI "
    "responde em {host}. Se você abre o dashAI por um proxy, quem o administra deve "
    "adicionar {origin} a CORS_ALLOWED_ORIGINS, ou fazer o proxy manter o cabeçalho "
    "Host.",
    de="dashAI hat diese Anfrage nicht angenommen, weil sie von {origin} kommt und "
    "dashAI unter {host} antwortet. Wenn du dashAI über einen Proxy öffnest, muss "
    "dessen Verwaltung {origin} zu CORS_ALLOWED_ORIGINS hinzufügen oder den Proxy "
    "so einstellen, dass er den Host-Header beibehält.",
    zh="dashAI 没有接受此请求，因为它来自 {origin}，而 dashAI 的地址是 {host}。"
    "如果您通过代理打开 dashAI，代理的管理员需要把 {origin} 添加到 "
    "CORS_ALLOWED_ORIGINS，或让代理保留 Host 请求头。",
)


def is_same_origin(origin: str, host: str) -> bool:
    """Tell whether an origin is the address that a request was sent to.

    Parameters
    ----------
    origin : str
        The ``Origin`` header, such as ``http://localhost:8000``.
    host : str
        The ``Host`` header, with or without the default port of the scheme.

    Returns
    -------
    bool
        True when both name the same host and port.
    """
    scheme, _, address = origin.partition("://")
    if not address or scheme not in DEFAULT_PORTS:
        return False
    return address == host.lower().removesuffix(DEFAULT_PORTS[scheme])


class SameOriginMiddleware:
    """Refuse writes and websockets that come from a page that is not ours.

    Parameters
    ----------
    app : ASGIApp
        The wrapped application.
    allowed_origins : Iterable[str]
        Other origins that may write, those of ``CORS_ALLOWED_ORIGINS``.
    """

    def __init__(self, app: ASGIApp, allowed_origins: Iterable[str]) -> None:
        self.app = app
        self.allowed_origins = frozenset(allowed_origins)

    def _is_refused(self, scope: Scope) -> bool:
        if scope["type"] not in ("http", "websocket"):
            return False
        if scope["type"] == "http" and scope["method"] in READ_METHODS:
            return False
        headers = HTTPConnection(scope).headers
        origin = headers.get("origin")
        if origin is None or origin in self.allowed_origins:
            return False
        return not is_same_origin(origin, headers.get("host", ""))

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._is_refused(scope):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await WebSocketClose(code=1008)(scope, receive, send)
            return
        headers = HTTPConnection(scope).headers
        reason = REFUSED.get(headers.get("accept-language", "en"))
        response = JSONResponse(
            {
                "detail": reason.format(
                    origin=headers["origin"], host=headers.get("host", "")
                ),
                "code": ERROR_CODE,
            },
            status_code=403,
        )
        await response(scope, receive, send)
