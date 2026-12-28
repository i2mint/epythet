"""Pages is turned on for a repository that is not public only when asked for.

The GitHub API is faked (a fake ``gh``, a fake ``requests``): no network, no real repo.
"""

import json
import subprocess

import pytest
import requests

from epythet import cli
from epythet.tools import published_docs
from epythet.tools.published_docs import (
    PublicSiteNotAllowed,
    configure_github_pages,
    configure_github_pages_for_repo_stubs,
    enable_pages,
)

NOT_PUBLIC = ["private", "internal", None]  # None: visibility cannot be read


@pytest.fixture
def fake_gh(monkeypatch):
    """A fake ``gh``; set ``state["visibility"]``; ``state["writes"]`` logs writes."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(published_docs, "_ensure_gh", lambda: None)
    state = {"visibility": "public", "writes": []}

    def run(cmd, **kwargs):
        endpoint, method = cmd[2], cmd[cmd.index("-X") + 1]
        if method != "GET":
            state["writes"].append((method, endpoint))
            return subprocess.CompletedProcess(cmd, 0, "{}", "")
        if state["visibility"] is None:
            return subprocess.CompletedProcess(cmd, 1, "", "gh: Not Found (HTTP 404)")
        body = json.dumps({"visibility": state["visibility"]})
        return subprocess.CompletedProcess(cmd, 0, body, "")

    monkeypatch.setattr(published_docs.subprocess, "run", run)
    return state


def test_public_repository_is_configured(fake_gh):
    assert enable_pages("o/r") == {}
    assert fake_gh["writes"] == [("POST", "repos/o/r/pages")]


@pytest.mark.parametrize("visibility", NOT_PUBLIC)
def test_not_public_stops_before_any_write(fake_gh, visibility):
    fake_gh["visibility"] = visibility
    with pytest.raises(PublicSiteNotAllowed, match="anybody can read"):
        enable_pages("o/r")
    assert fake_gh["writes"] == []


@pytest.mark.parametrize("visibility", NOT_PUBLIC)
def test_not_public_goes_on_when_asked(fake_gh, visibility):
    fake_gh["visibility"] = visibility
    assert enable_pages("o/r", public_site=True) == {}
    assert fake_gh["writes"] == [("POST", "repos/o/r/pages")]


@pytest.mark.parametrize("answer", [{"private": False}, {}])
def test_an_answer_without_visibility_is_not_public(monkeypatch, answer):
    monkeypatch.setattr(published_docs, "_github_api_get", lambda *a, **k: answer)
    with pytest.raises(PublicSiteNotAllowed):
        published_docs.require_public_site_allowed("o/r")


def test_a_failing_lookup_stops_and_says_why(monkeypatch):
    def boom(*args, **kwargs):
        raise EnvironmentError("no gh here")

    monkeypatch.setattr(published_docs, "_github_api_get", boom)
    with pytest.raises(PublicSiteNotAllowed, match="no gh here"):
        published_docs.require_public_site_allowed("o/r")


@pytest.mark.parametrize("visibility", NOT_PUBLIC)
def test_token_variant_stops_before_any_write(monkeypatch, visibility):
    def get(url, **kwargs):
        response = requests.Response()
        response.status_code = 404 if visibility is None else 200
        response._content = json.dumps({"visibility": visibility}).encode()
        return response

    def write(*args, **kwargs):
        raise AssertionError("wrote to a repository that is not public")

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "put", write)
    monkeypatch.setattr(requests, "post", write)
    with pytest.raises(PublicSiteNotAllowed):
        configure_github_pages("o/r", headers={})


def test_the_batch_reports_a_refusal_and_goes_on(monkeypatch):
    def configure(repo_stub, *, public_site=False):
        if repo_stub == "o/closed" and not public_site:
            raise PublicSiteNotAllowed("no")

    monkeypatch.setattr(published_docs, "configure_github_pages", configure)
    results = dict(configure_github_pages_for_repo_stubs(["o/closed", "o/open"]))
    assert isinstance(results["o/closed"], PublicSiteNotAllowed)
    assert results["o/open"] is None


@pytest.mark.parametrize("visibility", NOT_PUBLIC)
def test_command_stops_unless_asked(fake_gh, capsys, visibility):
    fake_gh["visibility"] = visibility
    with pytest.raises(SystemExit) as stopped:
        cli.epythet_cli(["configure-pages", "o/r"])
    assert stopped.value.code
    assert "--public-site" in capsys.readouterr().err
    assert fake_gh["writes"] == []
    with pytest.raises(SystemExit) as done:
        cli.epythet_cli(["configure-pages", "o/r", "--public-site"])
    assert not done.value.code
    assert fake_gh["writes"] == [("POST", "repos/o/r/pages")]


@pytest.mark.parametrize("flag", ["-p", "--path"])
def test_path_keeps_its_short_flag(flag):
    args = cli.mk_epythet_parser().parse_args(["configure-pages", "o/r", flag, "/d"])
    assert args.path == "/d"
