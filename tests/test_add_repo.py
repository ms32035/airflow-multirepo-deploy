import shlex

import pytest
from git import Repo

from airflow_multirepo_deploy import plugin

KEY = {"ssh_key": ("id_rsa", b"fake key")}


def add_ssh(client, url, folder):
    return client.post("/api/repos/add-ssh", data={"repo_url": url, "folder_name": folder}, files=KEY)


def test_add_ssh(client, dags, origin):
    response = add_ssh(client, str(origin), "new")

    assert response.status_code == 200
    assert (dags / "new" / "main").exists()
    assert (dags / "new.key").read_bytes() == b"fake key"
    assert (dags / "new.key").stat().st_mode & 0o777 == 0o600


def test_add_ssh_existing_folder(client, dags, origin):
    (dags / "taken").mkdir()

    response = add_ssh(client, str(origin), "taken")

    assert response.status_code == 400
    assert not (dags / "taken.key").exists()


def test_add_ssh_clone_failure_cleans_up(client, dags, tmp_path):
    response = add_ssh(client, str(tmp_path / "missing.git"), "broken")

    assert response.status_code == 400
    assert list(dags.iterdir()) == []


BAD_FOLDERS = ["..", "../escaped", "nested/repo", "/tmp/absolute", ".git", "a\\b"]


@pytest.mark.parametrize("folder", BAD_FOLDERS)
def test_add_ssh_rejects_folder_outside_dags(client, dags, origin, folder):
    response = add_ssh(client, str(origin), folder)

    assert response.status_code == 400
    assert "Invalid folder name" in response.json()["error"]
    assert list(dags.iterdir()) == []
    assert list(dags.parent.glob("*.key")) == []


@pytest.mark.parametrize("folder", BAD_FOLDERS)
def test_add_github_rejects_folder_outside_dags(client, dags, folder):
    response = client.post("/api/repos/add-github", data={"repo_full_name": "org/app", "folder_name": folder})

    assert response.status_code == 400
    assert "Invalid folder name" in response.json()["error"]
    assert list(dags.iterdir()) == []


def test_add_ssh_quotes_key_path_for_the_shell(client, dags, monkeypatch):
    commands = []
    monkeypatch.setattr(plugin.Repo, "clone_from", lambda url, path, env: commands.append(env["GIT_SSH_COMMAND"]))
    folder = "a; touch pwned"

    add_ssh(client, "git@example.com:org/app.git", folder)

    assert shlex.split(commands[0])[:3] == ["ssh", "-i", str(dags / f"{folder}.key")]


def test_add_github(client, dags, origin, github_app, token_cache, monkeypatch):
    token_cache.set("tok", 2**40)
    cloned = {}

    def fake_clone(url, path, env):
        cloned.update(url=url, env=env)
        Repo.init(path)

    monkeypatch.setattr(plugin.Repo, "clone_from", fake_clone)
    monkeypatch.setattr(plugin, "_create_github_askpass", lambda token, folder: f"askpass-{token}")

    response = client.post("/api/repos/add-github", data={"repo_full_name": "org/app", "folder_name": "app"})

    assert response.status_code == 200
    assert cloned["url"] == "https://github.com/org/app.git"
    assert cloned["env"]["GIT_ASKPASS"] == "askpass-tok"
    assert (dags / "app.github").exists()


def test_add_github_without_configuration(client, dags, monkeypatch):
    monkeypatch.setattr(plugin, "GH_APP_ID", "")

    response = client.post("/api/repos/add-github", data={"repo_full_name": "org/app", "folder_name": "app"})

    assert response.status_code == 400
    assert "gh_app_id" in response.json()["error"]
    assert list(dags.iterdir()) == []
