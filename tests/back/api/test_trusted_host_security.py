"""Security test for the Host header check.

The API used to answer any Host header, which let a foreign site use DNS
rebinding (pointing its own name at 127.0.0.1) to talk to the API as if it
were same-origin. Requests for an unknown host must now be refused.
"""

ENDPOINT = "/api/v1/credential/"


def test_unknown_host_is_rejected(client):
    """A request addressed to a foreign host name is refused."""
    response = client.get(ENDPOINT, headers={"Host": "attacker.example"})
    assert response.status_code == 400


def test_localhost_hosts_are_accepted(client):
    """The hosts the desktop app and dev frontend use keep working."""
    for host in ("localhost", "127.0.0.1", "localhost:8000", "127.0.0.1:8000"):
        response = client.get(ENDPOINT, headers={"Host": host})
        assert response.status_code == 200, host
