import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from airflow_multirepo_deploy import plugin


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body
        self.text = str(body)

    def json(self):
        return self.body


def test_token_cache_expiry_buffer(token_cache, monkeypatch):
    monkeypatch.setattr(plugin.time, "time", lambda: 1000)

    assert token_cache.get() is None
    token_cache.set("fresh", 1301)
    assert token_cache.get() == "fresh"
    token_cache.set("stale", 1300)
    assert token_cache.get() is None


def test_installation_token_is_requested_once(github_app, monkeypatch):
    calls = []

    def fake_post(url, headers, timeout):
        calls.append(url)
        return FakeResponse(201, {"token": "tok", "expires_at": "2999-01-01T00:00:00Z"})

    monkeypatch.setattr(plugin.jwt, "encode", lambda payload, key, algorithm: "signed")
    monkeypatch.setattr(plugin.requests, "post", fake_post)

    assert plugin._get_github_app_token() == "tok"
    assert plugin._get_github_app_token() == "tok"
    assert calls == ["https://api.github.com/app/installations/456/access_tokens"]


def test_installation_token_failure(github_app, monkeypatch):
    monkeypatch.setattr(plugin.jwt, "encode", lambda payload, key, algorithm: "signed")
    monkeypatch.setattr(plugin.requests, "post", lambda url, headers, timeout: FakeResponse(401, "nope"))

    with pytest.raises(RuntimeError, match="status 401"):
        plugin._get_github_app_token()


@pytest.mark.parametrize(("app_id", "available"), [("123", True), ("", False)])
def test_github_available(client, github_app, monkeypatch, app_id, available):
    monkeypatch.setattr(plugin, "GH_APP_ID", app_id)

    body = client.get("/api/repos/github-available").json()

    assert body["available"] is available
    assert "private-key" not in str(body)


def test_github_list_paginates_and_hides_cloned(client, demo, token_cache, monkeypatch):
    token_cache.set("tok", 2**40)

    def fake_get(url, headers, params, timeout):
        name = {1: "demo", 2: "other"}[params["page"]]
        repo = {"name": name, "full_name": f"org/{name}", "clone_url": "url", "description": None}
        return FakeResponse(200, {"total_count": 2, "repositories": [repo]})

    monkeypatch.setattr(plugin.requests, "get", fake_get)

    body = client.get("/api/repos/github-list").json()

    assert [r["name"] for r in body["repos"]] == ["other"]
    assert body["total_repos"] == 2


def test_github_list_passes_through_api_errors(client, dags, token_cache, monkeypatch):
    token_cache.set("tok", 2**40)
    monkeypatch.setattr(plugin.requests, "get", lambda url, headers, params, timeout: FakeResponse(403, "denied"))

    assert client.get("/api/repos/github-list").status_code == 403


def test_git_env_with_ssh_key(tmp_path):
    (tmp_path / "demo.key").write_text("key")

    assert str(tmp_path / "demo.key") in plugin._git_env(tmp_path, "demo")["GIT_SSH_COMMAND"]


def test_git_env_quotes_key_path_for_the_shell(tmp_path):
    (tmp_path / "a; touch pwned.key").write_text("key")

    command = plugin._git_env(tmp_path, "a; touch pwned")["GIT_SSH_COMMAND"]

    assert shlex.split(command)[2] == str(tmp_path / "a; touch pwned.key")


def test_git_env_without_credentials(tmp_path):
    assert plugin._git_env(tmp_path, "demo") == {}


def test_git_env_with_github_marker(tmp_path, token_cache):
    token_cache.set("tok", 2**40)
    folder = f"pytest-{tmp_path.name}"
    (tmp_path / f"{folder}.github").touch()

    env = plugin._git_env(tmp_path, folder)

    script = Path(env["GIT_ASKPASS"])
    try:
        assert subprocess.check_output([sys.executable, script], text=True).strip() == "tok"
        assert env["GIT_TERMINAL_PROMPT"] == "0"
    finally:
        script.unlink()


def test_git_env_logs_token_failure(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(plugin, "GH_APP_ID", "")
    (tmp_path / "demo.github").touch()

    assert plugin._git_env(tmp_path, "demo") == {}
    assert "Failed to set up GitHub App authentication" in caplog.text
