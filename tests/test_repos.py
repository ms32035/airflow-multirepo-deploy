import asyncio

import pytest
from conftest import commit
from git import Repo

from airflow_multirepo_deploy import plugin


def test_list_repos_sorted_and_skips_plain_folders(client, dags, origin):
    Repo.clone_from(str(origin), dags / "zeta")
    Repo.clone_from(str(origin), dags / "Alpha")
    (dags / "not-a-repo").mkdir()
    (dags / "file.py").write_text("")

    repos = client.get("/api/repos").json()["repos"]

    assert [r["folder"] for r in repos] == ["Alpha", "zeta"]
    assert set(repos[0]) == {"folder", "active_branch", "committed_date_str", "sha", "author"}
    assert repos[0]["active_branch"] == "main"
    assert repos[0]["author"] == "Test User"


def test_list_repos_with_detached_head(client, demo):
    demo.git.checkout(demo.head.commit.hexsha)

    repo = client.get("/api/repos").json()["repos"][0]

    assert repo["active_branch"] is None
    assert repo["sha"] == demo.head.commit.hexsha


def test_list_repos_without_commits(client, dags):
    Repo.init(dags / "empty", initial_branch="main")

    assert client.get("/api/repos").json()["repos"] == [
        {"folder": "empty", "active_branch": "main", "committed_date_str": None, "sha": None, "author": None}
    ]


def test_repo_without_commits(dags):
    Repo.init(dags / "empty", initial_branch="main")

    meta = plugin._load_repo(dags / "empty", "empty")

    assert (meta.sha, meta.author, meta.commit_message, meta.committed_date_str) == (None, None, None, None)
    assert meta.remote_branches == []


def test_repo_with_detached_head(demo, dags):
    demo.git.checkout(demo.head.commit.hexsha)

    assert plugin._load_repo(dags / "demo", "demo").active_branch is None


def test_status(client, demo):
    body = client.get("/api/status/demo").json()

    assert body["form"] == {"branches": ["origin/feature", "origin/main"], "selected": "origin/main"}
    assert body["errors"] is None


def test_status_filters_allowed_branches(client, demo, monkeypatch):
    monkeypatch.setenv("AIRFLOW__MULTIREPO_DEPLOY__ALLOWED_BRANCHES", "origin/main")

    assert client.get("/api/status/demo").json()["form"]["branches"] == ["origin/main"]


def test_status_reports_fetch_errors(client, demo, tmp_path):
    demo.remotes.origin.set_url(str(tmp_path / "missing.git"))

    response = client.get("/api/status/demo")

    assert response.status_code == 200
    assert len(response.json()["errors"]) == 1


def test_status_of_plain_folder(client, dags):
    (dags / "plain").mkdir()

    assert client.get("/api/status/plain").status_code == 404


def test_status_of_missing_folder(client, dags):
    assert client.get("/api/status/missing").status_code == 404


def test_deploy(client, demo):
    response = client.post("/deploy/demo", data={"branches": "origin/main"})

    assert response.status_code == 200
    assert response.json()["success"] == "Deployment successful"
    assert response.json()["output"] is None


def test_deploy_switches_branch_and_takes_remote_state(client, demo):
    demo.git.checkout("feature")
    demo.git.checkout("main")
    commit(demo, "local-only")

    body = client.post("/deploy/demo", data={"branches": "origin/feature"}).json()
    assert body["repo"]["active_branch"] == "feature"
    assert body["repo"]["commit_message"] == "feature commit"

    body = client.post("/deploy/demo", data={"branches": "origin/main"}).json()
    assert body["repo"]["commit_message"] == "main commit"


def test_deploy_unknown_branch(client, demo):
    response = client.post("/deploy/demo", data={"branches": "origin/nope"})

    assert response.status_code == 400
    assert response.json()["repo"] is None


def test_deploy_rejects_branch_outside_allow_list(client, demo, monkeypatch):
    monkeypatch.setenv("AIRFLOW__MULTIREPO_DEPLOY__ALLOWED_BRANCHES", "origin/main")

    response = client.post("/deploy/demo", data={"branches": "origin/feature"})

    assert response.status_code == 403
    assert demo.active_branch.name == "main"


def test_deploy_accepts_allowed_branch(client, demo, monkeypatch):
    monkeypatch.setenv("AIRFLOW__MULTIREPO_DEPLOY__ALLOWED_BRANCHES", "origin/main, origin/feature")
    demo.git.branch("feature", "origin/feature")

    assert client.post("/deploy/demo", data={"branches": "origin/feature"}).status_code == 200


@pytest.mark.parametrize("folder", ["missing", "plain"])
def test_deploy_without_repository(client, dags, folder):
    (dags / "plain").mkdir()

    assert client.post(f"/deploy/{folder}", data={"branches": "origin/main"}).status_code == 404


# Dots are percent-encoded so the client does not normalise the URL before sending it
@pytest.mark.parametrize("folder", ["%2E%2E", "%2E%2E%2Foutside", "nested/repo", ".git"])
@pytest.mark.parametrize(
    ("method", "url", "data"),
    [
        ("GET", "/api/status/{}", None),
        ("POST", "/deploy/{}", {"branches": "origin/main"}),
        ("POST", "/api/cleanup-branches/{}", None),
    ],
)
def test_rejects_folder_outside_dags(client, dags, folder, method, url, data):
    response = client.request(method, url.format(folder), data=data)

    assert response.status_code == 400
    assert "Invalid folder name" in response.json()["error"]


def sync_hook(path):
    return f"synced {path.name}"


async def async_hook(path):
    return f"awaited {path.name}"


def failing_hook(path):
    raise ValueError("hook boom")


@pytest.mark.parametrize(("hook", "output"), [("sync_hook", "synced demo"), ("async_hook", "awaited demo")])
def test_deploy_runs_post_hook(client, demo, monkeypatch, hook, output):
    monkeypatch.setenv("AIRFLOW__MULTIREPO_DEPLOY__POST_HOOK", f"{__name__}.{hook}")

    assert client.post("/deploy/demo", data={"branches": "origin/main"}).json()["output"] == output


def loop_probe_hook(path):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return "off the event loop"
    return "on the event loop"


def test_deploy_runs_sync_post_hook_off_the_event_loop(client, demo, monkeypatch):
    monkeypatch.setenv("AIRFLOW__MULTIREPO_DEPLOY__POST_HOOK", f"{__name__}.loop_probe_hook")

    assert client.post("/deploy/demo", data={"branches": "origin/main"}).json()["output"] == "off the event loop"


def test_deploy_post_hook_failure_still_returns_repo(client, demo, monkeypatch):
    monkeypatch.setenv("AIRFLOW__MULTIREPO_DEPLOY__POST_HOOK", f"{__name__}.failing_hook")

    response = client.post("/deploy/demo", data={"branches": "origin/main"})

    assert response.status_code == 400
    assert "hook boom" in "".join(response.json()["error"])
    assert response.json()["repo"]["active_branch"] == "main"


def test_cleanup_branches(client, demo):
    demo.git.branch("old")

    body = client.post("/api/cleanup-branches/demo").json()

    assert body == {"success": True, "active_branch": "main", "deleted_branches": ["old"], "errors": None}
    assert [b.name for b in demo.branches] == ["main"]


def test_cleanup_branches_refuses_detached_head(client, demo):
    demo.git.checkout(demo.head.commit.hexsha)

    assert client.post("/api/cleanup-branches/demo").status_code == 400


def test_cleanup_branches_of_plain_folder(client, dags):
    (dags / "plain").mkdir()

    assert client.post("/api/cleanup-branches/plain").status_code == 404
