"""Smoke test: a small package with every documented convention builds end to end.

This is the one-command test in code form: ``quickstart`` on a fresh project with
no per-repo configuration must produce the landing page from the README (badge,
relative image, GitHub alert), a nested API tree, both docstring styles rendered,
normalized doctests, the agent outputs and the aggregate. It runs Sphinx twice
(HTML, then the Markdown pass for the twins), so it takes a few seconds.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from epythet import PageSpec, quickstart
from epythet.build import BuildError, build, make
from epythet.config import ConfigError, load_config
from epythet.scaffold import make_docsrc, scaffold
from epythet.templates import CONF_SHIM_MARKER

README = """\
# demo

[![PyPI](https://img.shields.io/pypi/v/demo.svg)](https://pypi.org/project/demo/)

![logo](misc/logo.png)

> [!NOTE]
> A GitHub alert.

```mermaid
graph LR; a --> b
```

## Install

```bash
pip install demo
```

See [the design notes](misc/design.md), [the examples](examples/) and [a gone file](nope.md).
"""

PYPROJECT = """\
[project]
name = "demo"
version = "0.1.0"
description = "A demo package."
authors = [{name = "Jane Doe"}]
[project.urls]
Homepage = "https://github.com/org/demo"
"""

INIT = '''"""The demo package: top-level docstring."""

from demo.core import add  # facade re-export
'''

CORE = '''"""Core functions, with the docstring habits epythet normalizes."""


def add(x: int, y: int) -> int:
    """Add two numbers.

    Args:
        x: the first number
        y: the second number

    Returns: the sum of both, which is
    an integer.

    Works with *args and **kwargs too. Example:
    >>> add(1, 2)
    3
    """
    return x + y


def sub(x, y):
    """Subtract.

    :param x: the first number
    :param y: the second number
    :return: x minus y

    ```python
    sub(3, 1)
    ```
    """
    return x - y
'''

DEEP = '''"""A module in a subpackage, to prove the tree nests."""


def deep():
    """Return the string ``deep``.

    >>> deep()
    'deep'
    """
    return "deep"
'''

TEST_MODULE = (
    '"""Should be ignored: it lives under tests/."""\n\ndef helper():\n    return 1\n'
)


@pytest.fixture(scope="module")
def project(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("demo")
    (root / "pyproject.toml").write_text(PYPROJECT)
    (root / "README.md").write_text(README)
    (root / "misc").mkdir()
    (root / "misc" / "logo.png").write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x01\x01\x01\x00\x18\xdd\x8d\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    (root / "misc" / "design.md").write_text("# Design\n")
    (root / "examples").mkdir()
    (root / "examples" / "a.py").write_text("x = 1\n")
    pkg = root / "demo"
    pkg.mkdir()
    (pkg / "__init__.py").write_text(INIT)
    (pkg / "core.py").write_text(CORE)
    (pkg / "sub").mkdir()
    (pkg / "sub" / "__init__.py").write_text('"""Subpackage."""\n')
    (pkg / "sub" / "deep.py").write_text(DEEP)
    (pkg / "tests").mkdir()
    (pkg / "tests" / "__init__.py").write_text("")
    (pkg / "tests" / "test_x.py").write_text(TEST_MODULE)
    _git_init(root, remote="https://github.com/org/demo.git", tag="v0.1.0")
    if PIPE_TAG_ALLOWED:  # a legal ref name, except on Windows
        subprocess.run(["git", "tag", PIPE_TAG], cwd=root, check=True)
    (pkg / "core.py").write_text(CORE + "\n# uncommitted change: the tree is dirty\n")
    return root


#: A tag with a Markdown table delimiter; Windows git refuses ``|`` in ref names.
PIPE_TAG = "t|pipe"
PIPE_TAG_ALLOWED = sys.platform != "win32"


def _git_init(root: Path, *, remote: str, tag: str) -> None:
    git = ["git", "-c", "user.email=jane@example.com", "-c", "user.name=Jane"]
    for args in (
        ["init", "-q", "-b", "main"],
        ["add", "-A"],
        ["commit", "-qm", "init"],
        ["remote", "add", "origin", remote],
        ["tag", tag],
    ):
        subprocess.run([*git, *args], cwd=root, check=True, capture_output=True)


@pytest.fixture(scope="module")
def site(project) -> Path:
    html = quickstart(project, ignore=["tests/"])
    assert html == project / "docsrc" / "_build" / "html"
    return html


def test_docsrc_is_a_thin_shim(project, site):
    conf = (project / "docsrc" / "conf.py").read_text()
    assert CONF_SHIM_MARKER in conf
    assert "extensions" not in conf  # nothing generated inline: the module is the SSOT
    index = (project / "docsrc" / "index.md").read_text()
    assert "{include} ../README.md" in index
    assert "demo.md" in index


def test_repo_relative_readme_links_point_at_the_repository(site):
    """A README link to a repo file is dead on the site unless it goes to the repo."""
    index = (site / "index.html").read_text()
    assert 'href="https://github.com/org/demo/blob/HEAD/misc/design.md"' in index
    assert 'href="https://github.com/org/demo/tree/HEAD/examples"' in index
    # a path that does not exist is left alone: how myst renders that dead link
    # ("#nope.md" in 5.1, "nope.md" from 5.2) is not epythet's business
    assert re.search(r'href="#?nope\.md"', index)
    assert "HEAD/nope.md" not in index


def test_landing_page_is_the_readme(site):
    index = (site / "index.html").read_text()
    assert "<h1>demo" in index
    assert 'src="https://img.shields.io/pypi/v/demo.svg"' in index
    assert "_images/logo.png" in index and (site / "_images" / "logo.png").is_file()
    assert 'class="admonition note"' in index
    assert 'class="mermaid"' in index
    assert '<link rel="alternate" type="text/markdown" href="index.html.md">' in index
    assert 'href="demo.md"' in index


def test_api_tree_is_nested_and_ignores_tests(site):
    pages = {p.name for p in (site / "_autosummary").glob("*.html")}
    assert {
        "demo.html",
        "demo.core.html",
        "demo.sub.html",
        "demo.sub.deep.html",
    } <= pages
    assert not any("tests" in p for p in pages)
    assert "tests" not in (site / "_autosummary" / "demo.html").read_text()
    core = (site / "_autosummary" / "demo.core.html").read_text()
    assert (
        '<link rel="alternate" type="text/markdown" href="demo.core.html.md">' in core
    )
    assert '<link rel="describedby" href="../llms.txt"' in core
    index = (site / "index.html").read_text()
    assert "toctree-l3" in index  # api -> demo -> demo.core / demo.sub -> ...


def test_both_docstring_styles_render_as_field_lists(site):
    core = (site / "_autosummary" / "demo.core.html").read_text()
    assert core.count('class="field-list') >= 2
    assert "Parameters" in core and "Returns" in core
    assert "the sum of both" in core  # the one-liner Returns became a section


def test_normalizer_effects(site):
    core = (site / "_autosummary" / "demo.core.html").read_text()
    assert 'class="doctest' in core  # doctest after prose is a doctest block
    assert "problematic" not in core  # no *args emphasis error
    assert 'class="highlight-python' in core  # the fence became a code block
    assert "```" not in core


def test_agent_outputs_and_aggregate(site):
    assert (site / "llms.txt").is_file()
    assert (site / "index.html.md").is_file()
    assert (site / "_autosummary" / "demo.core.html.md").is_file()
    assert (site / "objects.inv").is_file()
    aggregate = (site / "demo.md").read_text()
    assert "Add two numbers" in aggregate and "deep" in aggregate
    assert not (site / "llms-full.txt").exists()
    assert "demo.md" in (site / "llms.txt").read_text()


def test_provenance_footer_page_and_json(project, site):
    """WP7: the landing line, the orphan about page and build_info.json agree."""
    info = json.loads((site / "build_info.json").read_text(encoding="utf-8"))
    git = info["git"]
    assert info["schema_version"] == 1 and info["package"]["version"] == "0.1.0"
    assert (
        git["branch"] == "main"
        and git["tags"] == ([PIPE_TAG] if PIPE_TAG_ALLOWED else []) + ["v0.1.0"]
        and git["dirty"] is True
    )
    assert git["commit_url"] == f"https://github.com/org/demo/commit/{git['commit']}"
    assert info["site"]["modules_documented"] >= 4
    assert info["site"]["objects_documented"] >= 2
    assert info["pypi"]["checked"] is False  # conftest turns the lookup off
    assert info["built_at"] == "2026-09-15T12:00:00Z"  # SOURCE_DATE_EPOCH from conftest
    assert (
        info["alignment"]["aligned"] is False
        and "uncommitted" in info["alignment"]["notes"][0]
    )

    index = (site / "index.html").read_text(encoding="utf-8")
    assert index.count('class="epythet-provenance"') == 1
    assert f">{git['short_commit']}+dirty</a> (main) · demo 0.1.0 · " in index
    assert '<a href="about-this-build.html">about this build</a>' in index
    assert 'class="epythet-provenance"' not in (
        site / "_autosummary" / "demo.core.html"
    ).read_text(encoding="utf-8")

    about = (site / "about-this-build.html").read_text(encoding="utf-8")
    assert "may be misaligned" in about and git["commit"] in about
    # A "|" in a ref name must not split the table row (rendered HTML, not the source).
    row = about[about.index("Tags at this commit") :]
    row = row[: row.index("</tr>")]
    assert row.count("<td") == 1
    if PIPE_TAG_ALLOWED:
        assert f"<code>{PIPE_TAG}</code>" in row
    assert "Modules documented" in about and about.index(
        "Modules documented"
    ) < about.index('id="reproduce"')
    assert (
        "about-this-build" not in index.split('class="epythet-provenance"')[0]
    )  # not in the nav
    assert (site / "about-this-build.html.md").is_file()
    assert "build_info.json" in (site / "llms.txt").read_text(encoding="utf-8")
    assert (site / "demo.md").read_text(encoding="utf-8").startswith("> built ")
    assert "about-this-build.md" in (project / "docsrc" / ".gitignore").read_text(
        encoding="utf-8"
    )


def test_provenance_off_and_minimal(project):
    other = project.parent / "noprov"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    quickstart(other)  # provenance on: the page source exists
    assert (other / "docsrc" / "about-this-build.md").is_file()
    docs = build(load_config(other), "github")
    assert (docs / "about-this-build.html").is_file()

    (other / "pyproject.toml").write_text(
        PYPROJECT + "[tool.epythet]\nprovenance = false\n"
    )
    html = quickstart(other)
    assert not (other / "docsrc" / "about-this-build.md").exists()  # no stale page
    assert not (html / "build_info.json").exists()
    assert not (html / "about-this-build.html").exists()
    docs = build(load_config(other), "github")
    assert not (docs / "about-this-build.html").exists()  # copy target pruned too
    assert not (docs / "build_info.json").exists()
    assert not (html / "about-this-build.html").exists()
    assert "epythet-provenance" not in (html / "index.html").read_text()

    (other / "pyproject.toml").write_text(
        PYPROJECT + '[tool.epythet]\nprovenance = "minimal"\n'
    )
    html = quickstart(other)
    assert (html / "build_info.json").is_file()
    assert not (other / "docsrc" / "about-this-build.md").exists()
    assert not (html / "about-this-build.html").exists()
    index = (html / "index.html").read_text()
    assert (
        "epythet-provenance" in index
        and '<a href="build_info.json">build info</a>' in index
    )


def test_provenance_template_override(project):
    other = project.parent / "provtemplate"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    (other / "misc" / "about.md").write_text(
        "# Build\n\n{summary}\n\nCommit: {commit_cell}\n"
    )
    (other / "pyproject.toml").write_text(
        PYPROJECT + '[tool.epythet]\nprovenance_template = "misc/about.md"\n'
    )
    html = quickstart(other)
    about = (html / "about-this-build.html").read_text()
    assert "<h1>Build" in about and "demo 0.1.0" in about and "Reproduce" not in about
    # Front matter in the template stays front matter (the marker goes after it).
    (other / "misc" / "about.md").write_text(
        "---\ntitle: Custom\n---\n# Build\n\n{summary}\n"
    )
    about = (quickstart(other) / "about-this-build.html").read_text()
    assert "<h1>Build" in about and "title: Custom" not in about
    assert "orphan" not in about
    (other / "misc" / "about.md").write_text("{no_such_field}\n")
    with pytest.raises(ConfigError, match="no_such_field"):
        quickstart(other)
    (other / "misc" / "about.md").write_text("{summary.foo}\n")
    with pytest.raises(ConfigError, match="foo"):
        quickstart(other)


def test_hand_written_about_page_survives_provenance_off(project):
    other = project.parent / "handabout"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    (other / "pyproject.toml").write_text(
        PYPROJECT + "[tool.epythet]\nprovenance = false\n"
    )
    (other / "docsrc").mkdir()
    (other / "docsrc" / "about-this-build.md").write_text(
        "---\norphan: true\n---\n# Our build notes\n"
    )
    html = quickstart(other)
    assert "Our build notes" in (html / "about-this-build.html").read_text()


def test_dirhtml_carries_provenance_with_the_right_link(project):
    out = build(load_config(project), "dirhtml")
    assert (out / "about-this-build" / "index.html").is_file()
    assert (out / "build_info.json").is_file()
    assert (
        'href="about-this-build/">about this build</a>'
        in (out / "index.html").read_text()
    )


def test_docsrc_gitignore_refresh(make_project):
    from epythet.scaffold import refresh_docsrc_gitignore
    from epythet.templates import (
        DOCSRC_GITIGNORE_HEADER,
        PREVIOUS_DOCSRC_GITIGNORES,
        docsrc_gitignore,
    )

    project = make_project("gi", {})
    target = project / ".gitignore"
    target.write_text(PREVIOUS_DOCSRC_GITIGNORES[0])
    refresh_docsrc_gitignore(target)
    assert target.read_text() == docsrc_gitignore  # an earlier version: replaced
    target.write_text(DOCSRC_GITIGNORE_HEADER + "\n_build/\n\n# mine\nscratch/\n")
    refresh_docsrc_gitignore(target)
    text = target.read_text()
    assert "scratch/" in text and "about-this-build.md" in text  # edited: appended to
    target.write_text("_build/\nmine/\n")
    refresh_docsrc_gitignore(target)
    assert target.read_text() == "_build/\nmine/\n"  # hand-written: kept


def test_theme_is_deterministic_and_rebuild_is_stable(project, site):
    first = (site / "index.html").read_text()
    make(project, "html")
    assert (site / "index.html").read_text() == first


def test_shibuya_gets_link_relations_from_the_post_build_pass(project):
    other = project.parent / "shibuya"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    (other / "pyproject.toml").write_text(
        PYPROJECT + '[tool.epythet]\ntheme = "shibuya"\n'
    )
    html = quickstart(other)
    for page in ("index.html", "_autosummary/demo.core.html"):
        assert 'type="text/markdown"' in (html / page).read_text()


def test_extra_pages_seam(project):
    other = project.parent / "pages"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    cfg = load_config(other)
    page = PageSpec(
        "agents.md", "<!-- generated by epythet -->\n\n# For AI agents\n\nHello.\n"
    )
    scaffold(cfg, verbose=False, pages=[page])
    assert (other / "docsrc" / "agents.md").is_file()
    index = (other / "docsrc" / "index.md").read_text()
    assert "\napi\nagents\n" in index
    html = build(cfg, "html")
    assert "For AI agents" in (html / "agents.html").read_text()


def test_missing_package_dir_is_a_config_error_before_sphinx(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "nothing-here"\n')
    with pytest.raises(ConfigError, match="package_dir"):
        quickstart(tmp_path)


def test_tool_epythet_theme_and_accent(project):
    """A second project with explicit theme settings builds with them applied."""
    other = project.parent / "themed"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    (other / "pyproject.toml").write_text(
        PYPROJECT + '[tool.epythet]\ntheme = "pydata"\naccent = "#3661ac"\n'
        'copyright = "2026, Jane"\n[tool.epythet.theme_options]\nnavigation_depth = 2\n'
    )
    html = quickstart(other)
    index = (html / "index.html").read_text()
    assert "pydata-sphinx-theme" in index
    assert "2026, Jane" in index
    css = (html / "_static" / "epythet.css").read_text()
    assert "--pst-color-primary: #3661ac" in css


def test_make_docsrc_keeps_a_hand_written_conf(project):
    other = project.parent / "handwritten"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    (other / "docsrc").mkdir()
    (other / "docsrc" / "conf.py").write_text("project = 'mine'\n")
    make_docsrc(other, verbose=False)
    assert (other / "docsrc" / "conf.py").read_text() == "project = 'mine'\n"


def test_build_failure_raises(project):
    other = project.parent / "broken"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    (other / "docsrc").mkdir()
    (other / "docsrc" / "conf.py").write_text("raise RuntimeError('boom')\n")
    with pytest.raises(BuildError):
        make(other, "html")


def test_load_config_sees_the_demo_project(project):
    cfg = load_config(project)
    assert cfg.package_dir == project / "demo"
    assert cfg.repo_url == "https://github.com/org/demo"


# ---------------------------------------------------------------------------
# Fleet robustness (WP5): __all__ of objects, __main__ with argparse, comma ignore
# ---------------------------------------------------------------------------

ALL_INIT = '''"""A package whose __all__ lists objects, not submodules (a third of the fleet)."""

from allpkg.core import thing

__all__ = ["thing", "_listed"]
'''

ARGPARSE_MAIN = '''"""Command line: importing this module parses sys.argv (and exits)."""

import argparse

parser = argparse.ArgumentParser()
parser.add_argument("required")
ARGS = parser.parse_args()
'''


@pytest.fixture(scope="module")
def all_project(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("allpkg")
    (root / "pyproject.toml").write_text(PYPROJECT.replace("demo", "allpkg"))
    (root / "README.md").write_text("# allpkg\n")
    pkg = root / "allpkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text(ALL_INIT)
    (pkg / "core.py").write_text('"""Core."""\n\n\ndef thing():\n    """A thing."""\n')
    (pkg / "extra.py").write_text('"""Not in __all__, still a public module."""\n')
    (pkg / "_private.py").write_text('"""Private: never a page."""\n')
    (pkg / "_listed.py").write_text(
        '"""Private but named in __all__: keeps its page."""\n'
    )
    (pkg / "__main__.py").write_text(ARGPARSE_MAIN)
    (pkg / "tests").mkdir()
    (pkg / "tests" / "__init__.py").write_text("")
    (pkg / "tests" / "test_x.py").write_text(TEST_MODULE)
    (pkg / "scrap").mkdir()
    (pkg / "scrap" / "__init__.py").write_text('"""Scrap."""\n')
    return root


@pytest.fixture(scope="module")
def all_site(all_project) -> Path:
    # The action passes its `ignore` input as ONE comma-joined argument.
    return quickstart(all_project, ignore=["tests/,scrap/"])


def test_comma_joined_ignore_is_split(all_project):
    assert load_config(all_project, ignore=["tests/,scrap/"]).ignore == (
        "tests/",
        "scrap/",
    )


def test_all_of_objects_still_yields_every_public_submodule(all_site):
    pages = {p.name for p in (all_site / "_autosummary").glob("*.html")}
    assert {"allpkg.html", "allpkg.core.html", "allpkg.extra.html"} <= pages
    assert "allpkg._private.html" not in pages
    assert "allpkg._listed.html" in pages  # __all__ publishes it (0.2.3 behaviour kept)


def test_main_and_ignored_modules_get_no_page(all_site):
    pages = {p.name for p in (all_site / "_autosummary").glob("*.html")}
    assert "allpkg.__main__.html" not in pages
    assert not any(".tests." in p or ".scrap." in p for p in pages)


def test_conf_py_extended_below_the_shim_is_kept(tmp_path):
    """Overrides appended under the generated import survive a rebuild (#36)."""
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    markers = (templates.CONF_SHIM_MARKER, templates.LEGACY_CONF_MARKER)
    write_generated_file(conf, templates.conf_py_shim, markers=markers)
    mine = templates.conf_py_shim + "\nllms_txt_suffix_mode = 'auto'\n"
    conf.write_text(mine)
    write_generated_file(conf, templates.conf_py_shim, markers=markers, keep_extended=True)
    assert conf.read_text() == mine
    # a stale shim (marker present, not an extension of the template) is still refreshed
    conf.write_text("from epythet.sphinx_conf import *\n# old\n")
    write_generated_file(conf, templates.conf_py_shim, markers=markers, keep_extended=True)
    assert conf.read_text() == templates.conf_py_shim


def test_conf_py_extended_with_bom_is_kept(tmp_path):
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    mine = "\ufeff" + templates.conf_py_shim + "\nhtml_title = 'x'\n"
    conf.write_text(mine, encoding="utf-8")
    write_generated_file(
        conf, templates.conf_py_shim, markers=(templates.CONF_SHIM_MARKER,), keep_extended=True
    )
    assert conf.read_text(encoding="utf-8") == mine


_OLD_SHIM = '"""Old shim."""\n\nfrom epythet.sphinx_conf import *  # noqa\n'


def test_conf_py_extended_below_an_older_shim_is_refreshed_keeping_the_tail(tmp_path):
    """A user-extended conf.py of an earlier template version gets the current
    template, and keeps their text (#38)."""
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    markers = (templates.CONF_SHIM_MARKER,)
    kwargs = dict(markers=markers, keep_extended=True, previous_versions=(_OLD_SHIM,))
    conf.write_text("﻿" + _OLD_SHIM + "\nhtml_title = 'x'\n", encoding="utf-8")
    write_generated_file(conf, templates.conf_py_shim, **kwargs)
    assert conf.read_text(encoding="utf-8") == (
        "﻿" + templates.conf_py_shim + "\nhtml_title = 'x'\n"
    )
    # an untouched old shim becomes the current template
    conf.write_text(_OLD_SHIM)
    write_generated_file(conf, templates.conf_py_shim, **kwargs)
    assert conf.read_text() == templates.conf_py_shim


def test_a_conf_py_matching_no_template_is_backed_up(tmp_path):
    """The user's settings are never lost with the rewrite (#42)."""
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    kw = dict(markers=templates.CONF_MARKERS, keep_extended=True)
    said = []
    legacy = "from epythet.config_parser import parse_config\nhtml_title = 'mine'\n"
    conf.write_text(legacy)
    write_generated_file(conf, templates.conf_py_shim, say=said.append, **kw)
    assert conf.read_text() == templates.conf_py_shim
    assert (tmp_path / "conf.py.bak").read_text() == legacy
    assert any("conf.py.bak" in line and "Warning" in line for line in said)
    # the same stale text again reuses the identical backup; a different one gets a new name
    conf.write_text(legacy)
    write_generated_file(conf, templates.conf_py_shim, **kw)
    conf.write_text(legacy.replace("mine", "other"))
    write_generated_file(conf, templates.conf_py_shim, **kw)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["conf.py", "conf.py.bak", "conf.py.bak1"]
    assert "other" in (tmp_path / "conf.py.bak1").read_text()
    # a file that is already the template, or extends it, leaves no further backup
    write_generated_file(conf, templates.conf_py_shim, **kw)
    assert len(list(tmp_path.iterdir())) == 3


def test_a_customised_v2_shim_is_kept_where_asked(tmp_path):
    """#42: settings below (or above) the import survive; nothing is rewritten."""
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    mine = "from epythet.sphinx_conf import *\nhtml_title = 'mine'\n"
    conf.write_text(mine)
    write_generated_file(
        conf, templates.conf_py_shim, markers=templates.CONF_MARKERS, keep_extended=True,
        keep_if_marked=(templates.CONF_SHIM_MARKER,),
    )
    assert conf.read_text() == mine and [p.name for p in tmp_path.iterdir()] == ["conf.py"]


def test_make_docsrc_keeps_a_customised_shim_and_migrates_a_legacy_conf(project):
    other = project.parent / "customised"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc"))
    docsrc = other / "docsrc"
    docsrc.mkdir()
    mine = "from epythet.sphinx_conf import *\nhtml_title = 'mine'\n"
    (docsrc / "conf.py").write_text(mine)
    make_docsrc(other, verbose=False)
    assert (docsrc / "conf.py").read_text() == mine and not (docsrc / "conf.py.bak").exists()
    legacy = "from epythet.config_parser import parse_config\nx = 1\n"
    (docsrc / "conf.py").write_text(legacy)
    make_docsrc(other, verbose=False)
    assert CONF_SHIM_MARKER in (docsrc / "conf.py").read_text()
    assert (docsrc / "conf.py.bak").read_text() == legacy
    assert "conf.py.bak*" in (docsrc / ".gitignore").read_text()


def test_a_missing_final_newline_is_not_a_reason_for_a_backup(tmp_path):
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    conf.write_text(templates.conf_py_shim.rstrip("\n"))
    write_generated_file(
        conf, templates.conf_py_shim, markers=templates.CONF_MARKERS, keep_extended=True,
        keep_if_marked=(templates.CONF_SHIM_MARKER,),
    )
    assert conf.read_text() == templates.conf_py_shim and len(list(tmp_path.iterdir())) == 1


def test_an_earlier_template_missing_its_final_newline_is_still_refreshed(tmp_path):
    """Review of #42: the keep path must not strand a file on an old template."""
    from epythet.scaffold import write_generated_file

    old = _OLD_SHIM
    new = old + "from epythet.sphinx_conf import setup  # noqa\n"
    kw = dict(markers=("epythet",), keep_extended=True, previous_versions=(old,),
              keep_if_marked=("epythet",))
    conf = tmp_path / "conf.py"
    conf.write_text(old.rstrip("\n"))
    write_generated_file(conf, new, **kw)
    assert conf.read_text() == new and len(list(tmp_path.iterdir())) == 1


def test_a_backup_that_is_a_symlink_to_the_file_is_not_reused(tmp_path):
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    legacy = "from epythet.config_parser import parse_config\nx = 1\n"
    conf.write_text(legacy)
    (tmp_path / "conf.py.bak").symlink_to(conf)
    write_generated_file(conf, templates.conf_py_shim, markers=templates.CONF_MARKERS, keep_extended=True)
    assert (tmp_path / "conf.py.bak1").read_text() == legacy


def test_every_recorded_conf_template_carries_a_recognised_marker():
    """A template edit that dropped the marker would orphan its files (#42)."""
    from epythet import templates

    for text in (templates.conf_py_shim, *templates.CONF_SHIM_PREVIOUS_VERSIONS):
        assert any(m in text for m in templates.CONF_MARKERS)


def test_the_docsrc_gitignore_ignores_conf_backups():
    from epythet import templates

    assert "conf.py.bak*" in templates.docsrc_gitignore.splitlines()
    assert any("conf.py.bak" not in t for t in templates.PREVIOUS_DOCSRC_GITIGNORES)


def test_a_previous_version_that_is_a_prefix_of_the_template_does_not_win(tmp_path):
    from epythet import templates
    from epythet.scaffold import write_generated_file

    conf = tmp_path / "conf.py"
    new = _OLD_SHIM + "# more\n"  # the old text is a prefix of the new template
    conf.write_text(new + "x = 1\n")
    write_generated_file(
        conf, new, markers=("epythet",), keep_extended=True, previous_versions=(_OLD_SHIM,)
    )
    assert conf.read_text() == new + "x = 1\n"  # extends the NEW template: kept as is


def test_editing_the_conf_shim_template_must_record_the_old_text():
    """If this fails, you changed ``templates.conf_py_shim``: append its previous text
    to ``CONF_SHIM_PREVIOUS_VERSIONS`` (so extended conf.py files are refreshed, not
    overwritten), then update the hash below."""
    import hashlib

    from epythet import templates

    digest = hashlib.sha256(templates.conf_py_shim.encode()).hexdigest()
    assert digest == "d9db3757017d3a193221b6cfc932185457d9fb676d9e3708116549cb54631b2c"


def test_write_generated_file_review_cases(tmp_path):
    """Repeated runs leave a user's extension alone; CRLF and bad input are handled."""
    from epythet.scaffold import write_generated_file

    C = _OLD_SHIM + "# new\n"
    kw = dict(markers=("epythet",), keep_extended=True)
    p = tmp_path / "conf.py"
    # an earlier version that is the template plus "\n" must not eat the user's text
    p.write_text(C + "\n\n\nx=1\n")
    for _ in range(3):
        write_generated_file(p, C, previous_versions=(C + "\n",), **kw)
    assert p.read_text() == C + "\n\n\nx=1\n"
    # an untouched earlier version that starts with the new template is refreshed
    p.write_text(C + "\n")
    write_generated_file(p, C, previous_versions=(C + "\n",), **kw)
    assert p.read_text() == C
    # CRLF files stay CRLF; a file that is not UTF-8 is left untouched
    p.write_bytes(_OLD_SHIM.replace("\n", "\r\n").encode() + b"x = 1\r\n")
    write_generated_file(p, C, previous_versions=(_OLD_SHIM,), **kw)
    assert p.read_bytes() == C.replace("\n", "\r\n").encode() + b"x = 1\r\n"
    odd = _OLD_SHIM.encode() + b"# caf\xe9\n"
    p.write_bytes(odd)
    write_generated_file(p, C, previous_versions=(_OLD_SHIM,), **kw)
    assert p.read_bytes() == odd
    for bad in ("", (""), ("a", "")):
        with pytest.raises(TypeError):
            write_generated_file(p, C, previous_versions=bad, **kw)


def test_clean_and_github_spare_a_handwritten_docs_dir(project):
    """#45: ``docs/`` without a Sphinx ``.buildinfo`` is hand-written; neither target may touch it."""
    docs = project / "docs"
    docs.mkdir()
    page = docs / "guide.md"
    page.write_text("hand-written")
    with pytest.warns(UserWarning, match="kept"):
        build(load_config(project), "clean")
    assert page.read_text() == "hand-written"
    with pytest.raises(BuildError, match="hand-written"):
        build(load_config(project), "github")
    assert page.read_text() == "hand-written"
    shutil.rmtree(docs)  # the project fixture is shared


def test_clean_still_removes_a_built_site(project):
    quickstart(project)
    site = build(load_config(project), "github")
    assert (site / ".buildinfo").is_file()
    build(load_config(project), "github")  # a built site is overwritten, not refused
    build(load_config(project), "clean")
    assert not site.exists() and not (project / "docsrc" / "_build").exists()


def test_is_built_site_markers_and_odd_targets(tmp_path):
    from epythet.build import is_built_site

    assert is_built_site(tmp_path / "absent")
    (tmp_path / "empty").mkdir()
    assert is_built_site(tmp_path / "empty")
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "build_info.json").write_text("{}")
    assert is_built_site(tmp_path / "a")  # survives a gitignore that strips dotfiles
    (tmp_path / "file").write_text("x")
    assert not is_built_site(tmp_path / "file")
    (tmp_path / "link").symlink_to(tmp_path / "a")
    assert not is_built_site(tmp_path / "link")


def test_clean_keeps_handwritten_files_beside_a_built_site(project):
    """#47: a hand-written file inside a built ``docs/`` survives ``clean`` and a rebuild."""
    quickstart(project)
    site = build(load_config(project), "github")
    mine = site / "CNAME"
    mine.write_text("example.org")
    (site / "notes").mkdir()
    (site / "notes" / "todo.md").write_text("mine")
    build(load_config(project), "github")  # rebuild: nothing of mine is touched
    assert mine.read_text() == "example.org"
    build(load_config(project), "clean")
    assert mine.read_text() == "example.org"
    assert (site / "notes" / "todo.md").read_text() == "mine"
    assert not (site / ".buildinfo").exists() and not (site / "index.html").exists()
    assert not (site / ".epythet-manifest.json").exists()
    shutil.rmtree(site)  # the project fixture is shared


def test_github_refuses_to_overwrite_a_handwritten_file_it_did_not_write(project):
    quickstart(project)
    site = build(load_config(project), "github")
    (site / "index.html").unlink()  # now index.html is "not ours" only if recreated by hand
    manifest = json.loads((site / ".epythet-manifest.json").read_text())
    manifest["files"].remove("index.html")
    (site / ".epythet-manifest.json").write_text(json.dumps(manifest))
    (site / "index.html").write_text("hand-written landing page")
    with pytest.raises(BuildError, match="index.html"):
        build(load_config(project), "github")
    assert (site / "index.html").read_text() == "hand-written landing page"
    shutil.rmtree(site)


def test_clean_without_a_manifest_still_removes_a_legacy_built_site(project):
    quickstart(project)
    site = build(load_config(project), "github")
    (site / ".epythet-manifest.json").unlink()
    build(load_config(project), "clean")
    assert not site.exists()


@pytest.mark.parametrize(
    "manifest", ["{not json", '{"files": null}', '{"files": ["../escape.txt"]}', '{"files": "x"}']
)
def test_an_unusable_manifest_deletes_and_overwrites_nothing(project, manifest):
    quickstart(project)
    site = build(load_config(project), "github")
    (site / "mine.txt").write_text("hand-written")
    (site / ".epythet-manifest.json").write_text(manifest)
    with pytest.warns(UserWarning, match="kept"):
        build(load_config(project), "clean")
    assert (site / "mine.txt").read_text() == "hand-written"
    with pytest.raises(BuildError, match="manifest"):
        build(load_config(project), "github")
    shutil.rmtree(site)


def test_clean_leaves_handmade_empty_directories(project):
    quickstart(project)
    site = build(load_config(project), "github")
    (site / "keepme").mkdir()
    build(load_config(project), "clean")
    assert (site / "keepme").is_dir() and not (site / "index.html").exists()
    shutil.rmtree(site)


def _case_insensitive_fs(path: Path) -> bool:
    probe = path / "CaseProbe"
    probe.write_text("")
    try:
        return (path / "caseprobe").exists()
    finally:
        probe.unlink()


def test_case_aliases_follow_every_path_component(tmp_path):
    """#49: a listed name the filesystem resolves to another case is an alias."""
    from epythet.build import case_aliases

    listing = {
        str(tmp_path): ["Static", "index.html"],
        str(tmp_path / "Static"): ["app.css"],
    }
    aliases = case_aliases(
        tmp_path,
        ["static/app.css", "index.html"],
        exists=lambda p: True,
        listdir=lambda d: listing[str(d)],
    )
    assert aliases == {"static/app.css": "Static/app.css"}
    # case-sensitive filesystem: the other case does not exist, so nothing aliases
    (tmp_path / "Index.html").write_text("mine")
    if not _case_insensitive_fs(tmp_path):
        assert case_aliases(tmp_path, ["index.html"]) == {}


def test_clean_and_github_spare_a_file_differing_only_by_case(project, monkeypatch):
    """#49: on a case-insensitive filesystem a hand-written ``Index.html`` *is* the
    manifest's ``index.html``; clean keeps it and github refuses to overwrite it."""
    build_module = sys.modules["epythet.build"]  # epythet.build is also the function

    quickstart(project)
    site = build(load_config(project), "github")
    (site / "index.html").rename(site / "Index.html")  # stands for a hand-written file
    (site / "Index.html").write_text("hand-written")
    real = build_module.case_aliases

    def insensitive(destination, names, **_):
        return real(destination, names, exists=lambda p: p.parent.is_dir() and any(
            e.casefold() == p.name.casefold() for e in os.listdir(p.parent)
        ))

    monkeypatch.setattr(build_module, "case_aliases", insensitive)
    with pytest.raises(BuildError, match="Index.html"):
        build(load_config(project), "github")
    with pytest.warns(UserWarning, match="Index.html"):
        build(load_config(project), "clean")
    assert (site / "Index.html").read_text() == "hand-written"
    shutil.rmtree(site)


def test_site_extra_copies_directories_into_the_site(project):
    """``site_extra`` publishes a hand-written directory beside the API docs, on every build."""
    other = project.parent / "extra"
    shutil.copytree(project, other, ignore=shutil.ignore_patterns("docsrc", ".git"))
    (other / "docs" / "explainer").mkdir(parents=True)
    (other / "docs" / "explainer" / "index.html").write_text("<title>Explainer</title>")
    (other / "docs" / "adr").mkdir()
    (other / "docs" / "adr" / "0001.md").write_text("# private notes\n")
    (other / "pyproject.toml").write_text(
        PYPROJECT
        + '[tool.epythet]\nsite_extra = ["docs/explainer", "docs/adr:_static"]\n'
    )
    _git_init(other, remote="https://github.com/org/demo.git", tag="v0.1.0")
    html = quickstart(other, ignore=["tests/"])
    assert (html / "explainer" / "index.html").read_text() == "<title>Explainer</title>"
    assert (html / "index.html").is_file()  # the API docs stay at the root
    assert not (html / "adr").exists()  # only what is listed is published
    # a destination the build already holds is never overwritten
    assert not (html / "_static" / "0001.md").exists()
    # a rebuild keeps it (the CI publishes on every run)
    html = quickstart(other, ignore=["tests/"])
    assert (html / "explainer" / "index.html").is_file()


def test_ignored_names_match_whole_module_parts(tmp_path):
    """``scrap/`` and ``tests/`` leave out those modules only, not ``scraped`` or ``contests``."""
    root = tmp_path / "scraped"
    root.mkdir()
    (root / "pyproject.toml").write_text(PYPROJECT.replace("demo", "scraped"))
    (root / "README.md").write_text("# scraped\n")
    pkg = root / "scraped"
    pkg.mkdir()
    (pkg / "__init__.py").write_text('"""Scraped: its name starts with scrap."""\n')
    (pkg / "contests.py").write_text('"""Contests: its name ends with tests."""\n')
    (pkg / "tests").mkdir()
    (pkg / "tests" / "__init__.py").write_text("")
    (pkg / "tests" / "test_x.py").write_text(TEST_MODULE)
    site = quickstart(root, ignore=["tests/", "scrap/"])
    pages = {p.name for p in (site / "_autosummary").glob("*.html")}
    assert {"scraped.html", "scraped.contests.html"} <= pages
    assert not any(".tests" in p for p in pages)
