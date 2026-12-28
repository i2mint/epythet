"""Pages is turned on for a repository that is not public only when asked for.

The GitHub API is faked (a fake ``gh``, a fake ``requests``): no network, no real repo.
"""

import json
import subprocess
import traceback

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


@pytest.fixture
def fake_rest(monkeypatch):
    """A fake ``requests`` (the token backend); returns the state, as ``fake_gh``."""
    state = {"visibility": "public", "reads": [], "writes": []}

    def answer(status, body):
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(body).encode()
        return response

    def get(url, **kwargs):
        state["reads"].append(url)
        if url.endswith("/repos/o/r"):
            if state["visibility"] is None:
                return answer(404, {})
            return answer(200, {"visibility": state["visibility"]})
        return answer(200, {})  # the branch exists

    def write(method):
        def call(*args, **kwargs):
            state["writes"].append(method)
            return answer(204, {})

        return call

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "put", write("PUT"))
    monkeypatch.setattr(requests, "post", write("POST"))
    monkeypatch.setattr(requests, "request", lambda method, *a, **k: write(method)())
    return state


HEADERS = {"Authorization": "token fake"}


@pytest.mark.parametrize("visibility", NOT_PUBLIC)
def test_token_variant_stops_before_any_write(fake_rest, visibility):
    fake_rest["visibility"] = visibility
    with pytest.raises(PublicSiteNotAllowed, match=visibility or "cannot be read"):
        configure_github_pages("o/r", headers=HEADERS)
    assert fake_rest["reads"] == ["https://api.github.com/repos/o/r"]
    assert fake_rest["writes"] == []


@pytest.mark.parametrize(
    "visibility,public_site", [("public", False), ("private", True)]
)
def test_token_variant_goes_on(fake_rest, visibility, public_site):
    fake_rest["visibility"] = visibility
    configure_github_pages("o/r", headers=HEADERS, public_site=public_site)
    assert fake_rest["writes"] == ["PUT"]


def test_enable_pages_with_a_token_reads_the_visibility(fake_rest, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "fake")
    fake_rest["visibility"] = "private"
    with pytest.raises(PublicSiteNotAllowed, match="private"):
        enable_pages("o/r")
    assert fake_rest["writes"] == []
    fake_rest["visibility"] = "public"
    enable_pages("o/r")
    assert fake_rest["writes"] == ["POST"]


def test_the_batch_passes_public_site_on(monkeypatch):
    seen = []
    monkeypatch.setattr(
        published_docs,
        "configure_github_pages",
        lambda repo_stub, *, public_site=False: seen.append(public_site),
    )
    list(configure_github_pages_for_repo_stubs(["o/r"], public_site=True))
    assert seen == [True]


def test_a_logged_out_gh_is_named_before_the_option(monkeypatch):
    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(4, "gh", "", "please run: gh auth login")

    monkeypatch.setattr(published_docs, "_github_api_get", fail)
    with pytest.raises(PublicSiteNotAllowed) as refused:
        published_docs.require_public_site_allowed("o/r")
    message = str(refused.value)
    assert "gh auth login" in message
    assert message.index("your login") < message.index("--public-site")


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


@pytest.mark.parametrize("token", ["s3cret\n", "s3cret\r"])
def test_a_refusal_never_shows_the_token(monkeypatch, token):
    """``requests`` quotes a malformed header value in its error."""

    def no_network(*args, **kwargs):
        raise AssertionError("an invalid header must fail before any request")

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", no_network)
    monkeypatch.setenv("GITHUB_TOKEN", token)
    with pytest.raises(PublicSiteNotAllowed) as refused:
        enable_pages("o/r")
    shown = "".join(traceback.format_exception(refused.value))
    assert "s3cret" not in shown
    assert "InvalidHeader" in shown
