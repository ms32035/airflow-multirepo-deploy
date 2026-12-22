import jwt
import pytest
from fastapi.testclient import TestClient

from airflow_multirepo_deploy import plugin


class FakeAuthManager:
    def __init__(self, allowed=True, token_error=None):
        self.allowed = allowed
        self.token_error = token_error
        self.checked = None

    async def get_user_from_token(self, token):
        if self.token_error:
            raise self.token_error
        return f"user-for-{token}"

    def is_authorized_custom_view(self, *, method, resource_name, user):
        self.checked = (method, resource_name, user)
        return self.allowed


def get_repos(monkeypatch, manager, headers=None):
    monkeypatch.setattr(plugin, "get_auth_manager", lambda: manager)
    return TestClient(plugin.app).get("/api/repos", headers=headers or {})


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer "}])
def test_rejects_missing_bearer_token(monkeypatch, dags, headers):
    response = get_repos(monkeypatch, FakeAuthManager(), headers)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_rejects_invalid_token(monkeypatch, dags):
    manager = FakeAuthManager(token_error=jwt.InvalidTokenError())

    response = get_repos(monkeypatch, manager, {"Authorization": "Bearer bad"})

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid token"}


def test_rejects_unauthorized_user(monkeypatch, dags):
    response = get_repos(monkeypatch, FakeAuthManager(allowed=False), {"Authorization": "Bearer abc"})

    assert response.status_code == 403


def test_allows_authorized_user(monkeypatch, dags):
    manager = FakeAuthManager()

    response = get_repos(monkeypatch, manager, {"Authorization": "Bearer abc"})

    assert response.status_code == 200
    assert manager.checked == ("GET", "multirepo-deploy", "user-for-abc")
