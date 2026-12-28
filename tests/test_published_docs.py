"""GitHub Pages helpers, with the GitHub API faked (no network, no real repo)."""

import subprocess

import pytest
import requests

from epythet.tools import published_docs
from epythet.tools.published_docs import enable_pages


def _response(status, body=b""):
    resp = requests.Response()
    resp.status_code = status
    resp._content = body
    resp.url = "https://api.github.com/repos/o/r/pages"
    return resp


@pytest.fixture
def token_api(monkeypatch):
    """Fake ``requests.request`` for the GITHUB_TOKEN path; returns the call log."""
    monkeypatch.setenv("GITHUB_TOKEN", "fake")
    calls, answers = [], {}

    def request(method, url, **kwargs):
        calls.append(method)
        return answers[method]

    monkeypatch.setattr(requests, "request", request)
    monkeypatch.setattr(
        published_docs, "require_public_site_allowed", lambda *a, **k: None
    )
    return calls, answers


@pytest.fixture
def gh_api(monkeypatch):
    """Fake the ``gh`` CLI path; returns the call log."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(published_docs, "_ensure_gh", lambda: None)
    calls, answers = [], {}

    def run(cmd, **kwargs):
        method = cmd[cmd.index("-X") + 1]
        calls.append(method)
        returncode, stdout, stderr = answers[method]
        return subprocess.CompletedProcess(cmd, returncode, stdout, stderr)

    monkeypatch.setattr(published_docs.subprocess, "run", run)
    monkeypatch.setattr(
        published_docs, "require_public_site_allowed", lambda *a, **k: None
    )
    return calls, answers


@pytest.mark.parametrize("status", [409, 422])
def test_enable_pages_updates_existing_pages_with_token(token_api, status):
    calls, answers = token_api
    answers["POST"] = _response(status, b'{"message": "exists"}')
    answers["PUT"] = _response(204)
    assert enable_pages("o/r") == {}
    assert calls == ["POST", "PUT"]


@pytest.mark.parametrize(
    "stdout, stderr",
    [
        (
            '{"message":"GitHub Pages is already enabled.","status":"409"}',
            "gh: GitHub Pages is already enabled. (HTTP 409)\n",
        ),
        ("", "gh: Validation Failed (HTTP 422)\n"),
        ('{"message":"exists","status":"409"}', ""),
    ],
)
def test_enable_pages_updates_existing_pages_with_gh(gh_api, stdout, stderr):
    calls, answers = gh_api
    answers["POST"] = (1, stdout, stderr)
    answers["PUT"] = (0, "", "")
    assert enable_pages("o/r") == {}
    assert calls == ["POST", "PUT"]


def test_enable_pages_creates_without_update(token_api):
    calls, answers = token_api
    answers["POST"] = _response(201, b'{"url": "u"}')
    assert enable_pages("o/r") == {"url": "u"}
    assert calls == ["POST"]


def test_enable_pages_other_errors_still_raise(token_api):
    calls, answers = token_api
    answers["POST"] = _response(403, b'{"message": "forbidden"}')
    with pytest.raises(requests.HTTPError):
        enable_pages("o/r")
    assert calls == ["POST"]


def test_enable_pages_other_gh_errors_still_raise(gh_api):
    calls, answers = gh_api
    answers["POST"] = (1, "", "gh: Forbidden (HTTP 403)\n")
    with pytest.raises(subprocess.CalledProcessError):
        enable_pages("o/r")
    assert calls == ["POST"]


def test_enable_pages_keeps_the_post_error_when_the_update_finds_nothing(token_api):
    calls, answers = token_api
    answers["POST"] = _response(422, b'{"message": "branch gh-pages not found"}')
    answers["PUT"] = _response(404, b'{"message": "Not Found"}')
    with pytest.raises(requests.HTTPError) as excinfo:
        enable_pages("o/r")
    assert excinfo.value.response.status_code == 422
    assert calls == ["POST", "PUT"]


def test_enable_pages_keeps_the_post_error_with_gh(gh_api):
    calls, answers = gh_api
    answers["POST"] = (1, "", "gh: Validation Failed (HTTP 422)\n")
    answers["PUT"] = (1, "", "gh: Not Found (HTTP 404)\n")
    with pytest.raises(subprocess.CalledProcessError) as excinfo:
        enable_pages("o/r")
    assert "422" in excinfo.value.stderr
    assert calls == ["POST", "PUT"]
