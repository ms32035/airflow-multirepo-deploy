import os
import tempfile
from pathlib import Path

# Airflow and the plugin read configuration at import time, so set it up before either is imported.
_home = Path(tempfile.mkdtemp(prefix="multirepo-tests-"))
(_home / "dags").mkdir()
(_home / "ui").mkdir()
os.environ["AIRFLOW_HOME"] = str(_home)
os.environ["AIRFLOW__CORE__DAGS_FOLDER"] = str(_home / "dags")
os.environ["AIRFLOW__MULTIREPO_DEPLOY__REACT_APP_DIR"] = str(_home / "ui")

import pytest
from fastapi.testclient import TestClient
from git import Repo

from airflow_multirepo_deploy import plugin


def commit(repo: Repo, name: str) -> None:
    Path(repo.working_dir, name).write_text(name)
    repo.index.add([name])
    repo.index.commit(f"{name} commit")


@pytest.fixture(autouse=True)
def git_identity(monkeypatch):
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test User")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


@pytest.fixture
def dags(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "dags"
    folder.mkdir()
    monkeypatch.setattr(plugin, "DAGS_FOLDER", str(folder))
    return folder


@pytest.fixture
def origin(tmp_path) -> Path:
    """Bare remote with a `main` and a `feature` branch."""
    bare = tmp_path / "origin.git"
    Repo.init(bare, bare=True, initial_branch="main")
    work = Repo.init(tmp_path / "work", initial_branch="main")
    work.create_remote("origin", str(bare))
    commit(work, "main")
    work.git.push("origin", "main")
    work.git.checkout("-b", "feature")
    commit(work, "feature")
    work.git.push("origin", "feature")
    return bare


@pytest.fixture
def demo(dags, origin) -> Repo:
    return Repo.clone_from(str(origin), dags / "demo")


@pytest.fixture
def client():
    plugin.app.dependency_overrides[plugin._check_auth] = lambda: None
    yield TestClient(plugin.app)
    plugin.app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def token_cache(monkeypatch):
    cache = plugin._GitHubTokenCache()
    monkeypatch.setattr(plugin, "_token_cache", cache)
    return cache


@pytest.fixture
def github_app(monkeypatch):
    monkeypatch.setattr(plugin, "GH_APP_ID", "123")
    monkeypatch.setattr(plugin, "GH_APP_PRIVATE_KEY", "private-key")
    monkeypatch.setattr(plugin, "GH_APP_INSTALLATION_ID", 456)
