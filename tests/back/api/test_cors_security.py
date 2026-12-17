"""Security test for the CORS configuration.

The API used to run with ``allow_origins=["*"]`` and ``allow_credentials=True``.
Starlette answers that by echoing back whatever Origin the caller sent, so any
web page the user visits could call the (unauthenticated) API on their behalf.
The API must only grant CORS to its own known origins.
"""

ENDPOINT = "/api/v1/credential/"


def test_cors_rejects_unknown_origin(client):
    """An untrusted origin must not be granted access."""
    response = client.get(ENDPOINT, headers={"Origin": "https://evil.example"})
    assert response.headers.get("access-control-allow-origin") != "https://evil.example"


def test_cors_allows_dev_frontend_origin(client):
    """The dev frontend origin is still allowed so local development works."""
    origin = "http://localhost:3000"
    response = client.get(ENDPOINT, headers={"Origin": origin})
    assert response.headers.get("access-control-allow-origin") == origin
