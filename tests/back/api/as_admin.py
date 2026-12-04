"""Single requests made as the instance administrator.

Some routes are administrators' only, such as the RAG prompt templates.
Tests that need one of them send that request as the administrator and keep
the rest of the test as whoever was logged in.
"""


class _AsAdmin:
    def __init__(self, client):
        self._client = client

    def request(self, method, url, **kwargs):
        client = self._client
        saved = dict(client.cookies)
        config = client.app.container["config"]
        password = config["ADMIN_PASSWORD_PATH"].read_text(encoding="utf-8").strip()
        client.cookies.clear()
        response = client.post(
            "/api/v1/auth/login",
            json={"identifier": config["ADMIN_USERNAME"], "password": password},
        )
        assert response.status_code == 200, response.text
        try:
            return client.request(method, url, **kwargs)
        finally:
            client.cookies.clear()
            client.cookies.update(saved)

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self.request("POST", url, **kwargs)


def as_admin(client) -> _AsAdmin:
    """Send the next request as the administrator, e.g.
    ``as_admin(client).get("/api/v1/prompt/")``."""
    return _AsAdmin(client)
