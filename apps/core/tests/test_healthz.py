import pytest
from django.db import OperationalError


@pytest.mark.django_db
def test_healthz_returns_ok_when_database_is_reachable(client):
    response = client.get("/healthz/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_healthz_returns_503_when_database_is_unreachable(client, monkeypatch):
    class BrokenConnection:
        def cursor(self):
            raise OperationalError("could not connect to server")

    monkeypatch.setattr("apps.core.views.connection", BrokenConnection())

    response = client.get("/healthz/")

    assert response.status_code == 503
    assert response.json() == {"status": "error"}


def test_healthz_does_not_leak_database_error_details(client, monkeypatch):
    class BrokenConnection:
        def cursor(self):
            raise OperationalError(
                'password authentication failed for user "ticketdesk"'
            )

    monkeypatch.setattr("apps.core.views.connection", BrokenConnection())

    response = client.get("/healthz/")

    assert response.status_code == 503
    assert "ticketdesk" not in response.content.decode()


def test_healthz_rejects_post(client):
    response = client.post("/healthz/")

    assert response.status_code == 405
