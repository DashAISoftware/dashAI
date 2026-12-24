"""Downloads of files whose address was written by whoever published them."""

import ipaddress
import socket
from typing import Dict, Optional
from urllib.request import getproxies, proxy_bypass

import httpx

_IPV4_INSIDE_IPV6 = tuple(
    ipaddress.ip_network(text) for text in ("64:ff9b::/96", "::ffff:0:0:0/96", "::/96")
)


def save_public_file(
    url: str, path: str, headers: Optional[Dict[str, str]] = None
) -> None:
    """Download a file from the internet, never from a private network.

    Parameters
    ----------
    url : str
        Where the file is.
    path : str
        Where to save it.
    headers : Optional[Dict[str, str]]
        Headers to send with the request.

    Raises
    ------
    ValueError
        If the address, or one it redirects to, is not on the internet.
    httpx.HTTPError
        If the server does not send the file.
    """
    with (
        httpx.Client(
            transport=_PublicTransport(), timeout=120, follow_redirects=True
        ) as client,
        client.stream("GET", url, headers=headers) as answer,
    ):
        answer.raise_for_status()
        with open(path, "wb") as file:
            for piece in answer.iter_bytes():
                file.write(piece)


def _is_public(text: str) -> bool:
    """Tell whether an IP address is on the internet.

    Parameters
    ----------
    text : str
        An IPv4 or IPv6 address. One that holds an IPv4 address inside is judged
        by the latter.

    Returns
    -------
    bool
        False for this computer, private networks and groups of computers.
    """
    address = ipaddress.ip_address(text.partition("%")[0])
    if address.version == 6 and any(address in net for net in _IPV4_INSIDE_IPV6):
        address = ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)
    return (
        address.is_global
        and not address.is_multicast
        and not getattr(address, "is_site_local", False)
    )


class _PublicTransport(httpx.BaseTransport):
    """Transport that checks where each request goes, redirects included.

    The connection is opened to the address that was checked, so a name cannot
    lead to another one afterwards. A proxy looks names up by itself: with one,
    what this computer knows about the name is checked and the proxy decides
    the rest. No connection is reused, because two names can share an address.
    """

    def __init__(self) -> None:
        context = httpx.create_ssl_context()
        self._direct = httpx.HTTPTransport(
            verify=context, limits=httpx.Limits(max_keepalive_connections=0)
        )
        self._proxies = {
            scheme: httpx.HTTPTransport(
                verify=context, proxy=proxy if "://" in proxy else f"http://{proxy}"
            )
            for scheme, proxy in getproxies().items()
            if scheme in ("http", "https", "all") and proxy
        }

    def close(self) -> None:
        """Close the connections."""
        for transport in (self._direct, *self._proxies.values()):
            transport.close()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Send a request if it goes to the internet.

        Parameters
        ----------
        request : httpx.Request
            The request, with the name of the server.

        Returns
        -------
        httpx.Response
            The answer of the server.

        Raises
        ------
        ValueError
            If the server does not exist or is in a private network.
        httpx.UnsupportedProtocol
            If the address is not an ``http`` or ``https`` one.
        """
        url = request.url
        if url.scheme not in ("http", "https"):
            raise httpx.UnsupportedProtocol(
                f"The address of the file is not a web address: {url}"
            )
        host = url.raw_host.decode("ascii")
        proxy = None
        if not proxy_bypass(url.netloc.decode("ascii")):
            proxy = self._proxies.get(url.scheme) or self._proxies.get("all")
        try:
            found = socket.getaddrinfo(
                host,
                url.port or (443 if url.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        except OSError as error:
            if proxy is not None:
                return proxy.handle_request(request)
            raise ValueError(
                f"The server {host} was not found. Check the internet connection."
            ) from error
        addresses = [
            address
            for address in dict.fromkeys(place[0] for *_, place in found)
            if _is_public(address)
        ]
        if not addresses:
            raise ValueError(
                f"The file is on {host}, which is in a private network. "
                "Only files on the internet can be downloaded."
            )
        if proxy is not None:
            return proxy.handle_request(request)
        failure = None
        for address in addresses:
            try:
                return self._direct.handle_request(
                    httpx.Request(
                        request.method,
                        url.copy_with(host=address),
                        headers=request.headers,
                        stream=request.stream,
                        extensions={**request.extensions, "sni_hostname": host},
                    )
                )
            except (httpx.ConnectError, httpx.ConnectTimeout) as error:
                failure = error
        raise failure
