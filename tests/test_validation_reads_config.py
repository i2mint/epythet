"""``validate`` reads ``docs_dir`` and ``ignore`` from ``[tool.epythet]``, as the
site build does; explicit options still win."""

import textwrap
from pathlib import Path

from epythet.validation import validate
from epythet.validation.build import SphinxBackend


def _project(tmp_path: Path, tool: str) -> Path:
    project = tmp_path / "cfgpkg"
    (project / "cfgpkg" / "tests").mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        textwrap.dedent(
            f"""
            [project]
            name = "cfgpkg"
            version = "0.0.1"

            [tool.epythet]
            {tool}
            """
        )
    )
    (project / "cfgpkg" / "__init__.py").write_text('"""The package."""\n')
    (project / "cfgpkg" / "mod.py").write_text(
        'def f(x):\n    """Do.\n\n    >>> f(1)\n    """\n'
    )
    (project / "cfgpkg" / "tests" / "__init__.py").write_text("")
    (project / "cfgpkg" / "tests" / "test_x.py").write_text(
        'def g():\n    """Do it.\n    :param y: glued, renders badly\n    """\n'
    )
    return project


def test_the_configured_docs_dir_is_the_one_built(tmp_path):
    project = _project(tmp_path, 'docs_dir = "docs"')
    (project / "docs").mkdir()
    (project / "docs" / "conf.py").write_text("")
    assert SphinxBackend().resolve_docsrc(project) == project / "docs"
    assert SphinxBackend(docsrc=str(project / "elsewhere")).resolve_docsrc(project) is None


def test_the_configured_ignore_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setenv("EPYTHET_DATA_DIR", str(tmp_path / "data"))
    unconfigured = _project(tmp_path / "a", "")
    configured = _project(tmp_path / "b", 'ignore = ["tests/"]')
    seen = validate(unconfigured, level=1, observe=False, linters=False)
    skipped = validate(configured, level=1, observe=False, linters=False)
    assert any("tests/" in f.file for f in seen.findings), "the fixture must bite"
    assert not any("tests/" in f.file for f in skipped.findings)
    explicit = validate(configured, level=1, observe=False, linters=False, ignore=["nothing/"])
    assert any("tests/" in f.file for f in explicit.findings)  # explicit wins
