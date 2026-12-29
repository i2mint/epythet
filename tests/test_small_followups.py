"""Wrapped emphasis in Google entries, PDF messages and links, token whitespace."""

import io

import pytest
from docutils import nodes
from docutils.core import publish_doctree
from sphinx.ext.napoleon.docstring import GoogleDocstring

from epythet import agent_outputs, ai_artifacts
from epythet.config import DocsConfig
from epythet.normalizer import escape_unmatched_stars, normalize_text
from epythet.tools import published_docs


def _norm(text):
    return normalize_text(text, rules=[escape_unmatched_stars])


def test_emphasis_wrapped_into_a_deeper_line_of_an_args_entry_is_kept():
    text = "Args:\n    x: as *args and\n        more* text"
    assert _norm(text) == text


def test_an_indented_definition_outside_a_section_is_its_own_context():
    assert _norm("term: as *args and\n    more* text").startswith("term: as \\*args")


def test_prose_with_two_parentheses_is_not_an_entry():
    text = "This is *really\nvalue (a) b (c): 3* indeed."
    assert _norm(text) == text


def test_a_type_with_one_level_of_parentheses_is_still_an_entry():
    assert _norm("Takes *args\nx (tuple(int)): the *x*").startswith("Takes \\*args")


def _broken(html, pdf_path):
    raise RuntimeError("Executable doesn't exist\n+-----+\n| run install |")


def _missing(html, pdf_path):
    raise ImportError


def test_a_renderer_that_cannot_run_is_not_called_missing(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(agent_outputs, "_pdf_via_playwright", _broken)
    monkeypatch.setattr(agent_outputs, "_pdf_via_weasyprint", _missing)
    md = tmp_path / "pkg.md"
    md.write_text("# pkg\n")
    assert agent_outputs.markdown_to_pdf(md, tmp_path / "pkg.pdf") is None
    out = capsys.readouterr().out
    assert "no PDF renderer could run" in out and "installed." not in out
    assert "Executable doesn't exist" in out and "run install" not in out


def test_a_pdf_left_by_an_earlier_build_is_not_served(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_outputs, "markdown_to_pdf", lambda md, pdf: None)
    (tmp_path / agent_outputs.LLMS_FULL_TXT).write_text("# pkg\n")
    (tmp_path / "pkg.pdf").write_bytes(b"old")
    written = agent_outputs.write_aggregates(
        tmp_path, package_name="pkg", aggregates=("md", "pdf")
    )
    assert "pdf" not in written and not (tmp_path / "pkg.pdf").exists()


def test_the_agents_page_lists_a_pdf_only_with_a_renderer(tmp_path, monkeypatch):
    config = DocsConfig(name="pkg", project_dir=tmp_path, aggregates=("md", "pdf"))
    artifacts = ai_artifacts.discover_artifacts(tmp_path)
    monkeypatch.setattr(agent_outputs, "_has_pdf_renderer", lambda: False)
    assert "pkg.pdf" not in ai_artifacts.render_ai_artifacts_page(artifacts, config)
    monkeypatch.setattr(agent_outputs, "_has_pdf_renderer", lambda: True)
    assert "pkg.pdf" in ai_artifacts.render_ai_artifacts_page(artifacts, config)


def test_whitespace_around_the_token_is_ignored():
    headers = published_docs.dflt_headers("tok\n")
    assert headers["Authorization"] == "token tok"


@pytest.mark.parametrize(
    "entry",
    [
        # uneven continuation: napoleon makes a definition list of it
        "    x: as *args and\n            more* text\n        rest here.",
        # the star is in the type, which napoleon moves to its own field
        "    x (*args): the thing\n        more* text",
        "    x (*int):\n        more* text",
        # the next line is at body indent: a new field, whatever it looks like
        "    a: takes *args and\n    b (int) (optional): see note* below.",
        "    a: takes *args and\n    b.c: see note* below.",
    ],
)
def test_a_star_that_cannot_be_closed_is_escaped(entry):
    assert "\\*" in _norm("Args:\n" + entry)


def test_an_evenly_wrapped_entry_keeps_its_emphasis():
    text = "Args:\n    x: the *very\n        important* one\n        here.\n    y: z"
    assert _norm(text) == text


def test_a_playwright_box_still_names_the_reason(tmp_path, monkeypatch, capsys):
    def boxed(html, pdf_path):
        raise RuntimeError("BrowserType.launch: \n╔═══╗\n║ Missing libraries ║")

    monkeypatch.setattr(agent_outputs, "_pdf_via_playwright", boxed)
    monkeypatch.setattr(agent_outputs, "_pdf_via_weasyprint", _missing)
    md = tmp_path / "pkg.md"
    md.write_text("# pkg\n")
    agent_outputs.markdown_to_pdf(md, tmp_path / "pkg.pdf")
    assert "Missing libraries" in capsys.readouterr().out


@pytest.mark.parametrize(
    "entry",
    [
        "    x: extra *args for ``pip install\n        foo*`` calls",
        "    x: applied to *args before\n        n*=2 runs",
        "    cmd: joined with *args, as in `ls\n        foo*` in a shell",
    ],
)
def test_a_star_docutils_would_not_close_on_does_not_close(entry):
    rendered = _norm("Args:\n" + entry)
    assert "\\*args" in rendered
    warnings = io.StringIO()
    publish_doctree(
        str(GoogleDocstring(rendered)), settings_overrides={"warning_stream": warnings}
    )
    assert "emphasis start-string" not in warnings.getvalue()


@pytest.mark.parametrize("delim", ["*", "**"])
def test_wrapped_closer_followed_by_a_literal_is_rejected(delim):
    text = f"Args:\n    x: t {delim}a\n        b{delim}``x`` end"
    escaped = "\\" + "\\".join(delim)
    rendered = _norm(text)
    assert rendered == text.replace(f"t {delim}a", f"t {escaped}a")
    warnings = io.StringIO()
    publish_doctree(
        str(GoogleDocstring(rendered)), settings_overrides={"warning_stream": warnings}
    )
    assert "start-string" not in warnings.getvalue()


@pytest.mark.parametrize("delim", ["*", "**"])
def test_search_continues_past_an_invalid_wrapped_closer(delim):
    text = f"Text {delim}a\nb{delim}=c d{delim} end"
    assert _norm(text) == text
    warnings = io.StringIO()
    tree = publish_doctree(text, settings_overrides={"warning_stream": warnings})
    assert "start-string" not in warnings.getvalue()
    kind = nodes.emphasis if delim == "*" else nodes.strong
    assert [node.astext() for node in tree.findall(kind)] == [f"a\nb{delim}=c d"]
