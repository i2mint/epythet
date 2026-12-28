"""How ``validate``, ``repair`` and the site build read ``ignore`` and the configuration."""

from fnmatch import fnmatch

import pytest

from epythet.config import ConfigError, load_config
from epythet.confgen import _autoapi_ignore, sphinx_settings
from epythet.repair import _files_under
from epythet.validation import core
from epythet.validation.build import _tool_settings
from epythet.validation.docstrings import is_ignored


def _project(root, tool="", *, project_table=True):
    package = root / "pkg"
    (package / "tests").mkdir(parents=True)
    for folder in (package, package / "tests"):
        (folder / "__init__.py").write_text('"""A module."""\n')
    table = '[project]\nname = "pkg"\nversion = "0.1"\n' if project_table else ""
    (root / "pyproject.toml").write_text(f"{table}[tool.epythet]\n{tool}\n")
    return root


def test_an_absolute_pattern_matches_only_what_is_under_it(tmp_path):
    root = _project(tmp_path / "[proj]")
    for folder in (root / "tests", root / "pkg" / "contests"):
        folder.mkdir()
        (folder / "__init__.py").write_text('"""A module."""\n')
    absolute = f"{root.resolve().as_posix()}/tests/"

    def ignored(relative):
        return is_ignored(relative, [absolute], location=root / relative)

    assert ignored("tests/__init__.py")
    assert not ignored("pkg/tests/__init__.py")
    assert not ignored("pkg/contests/__init__.py")


def test_an_absolute_pattern_applies_to_repair_and_through_a_symlink(tmp_path):
    root = _project(tmp_path / "real")
    link = tmp_path / "link"
    try:
        link.symlink_to(root, target_is_directory=True)
    except OSError:
        pytest.skip("no symlinks here")
    for base in (root, link):
        _, files = _files_under(root, ignore=[f"{base.as_posix()}/pkg/tests/"])
        assert [p.parent.name for p in files] == ["pkg"]


def test_a_pyproject_with_nothing_for_epythet_gets_no_note(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.black]\n")
    assert _tool_settings(tmp_path) == ({}, None)


def test_a_bypassed_tool_table_is_reported_beside_a_setup_cfg(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[tool.epythet]\nignore = ["x/"]\n')
    (tmp_path / "setup.cfg").write_text("[metadata]\nname = pkg\n")
    settings, problem = _tool_settings(tmp_path)
    assert settings["name"] == "pkg" and "[project]" in problem


def test_a_file_in_site_packages_configures_nothing(tmp_path):
    site = tmp_path / "site-packages"
    site.mkdir()
    (site / "pyproject.toml").write_text('[project]\nname = "stray"\n')
    assert _tool_settings(site) == ({}, None)


def test_a_folder_without_configuration_gets_no_note(tmp_path):
    assert _tool_settings(tmp_path) == ({}, None)


def test_a_tool_table_without_a_project_table_is_reported(tmp_path):
    root = _project(tmp_path, 'ignore = ["x/"]', project_table=False)
    settings, problem = _tool_settings(root)
    assert settings == {} and "[project]" in problem


@pytest.mark.parametrize(
    "setting", ["ignore = 5", "ignore_extra = [1]", "docs_dir = 5", "package_dir = 5"]
)
def test_a_wrongly_typed_setting_is_a_config_error(tmp_path, setting):
    root = _project(tmp_path, setting)
    key = setting.split()[0]
    with pytest.raises(ConfigError, match=key):
        load_config(root)
    assert key in _tool_settings(root)[1]


@pytest.mark.parametrize("installed", ["site-packages", "dist-packages"])
def test_an_installed_package_does_not_take_the_enclosing_project(tmp_path, installed):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "outer"\n')
    site = tmp_path / ".venv" / "lib" / installed
    (site / "inner").mkdir(parents=True)
    assert core._find_project_dir(site) == site
    assert core._find_project_dir(site / "inner") == site


def test_the_jsonl_format_shows_the_notes_on_stderr(tmp_path, capsys):
    from epythet.cli import epythet_cli

    root = _project(tmp_path, "ignore = 5")
    args = ["validate", str(root), "--level", "0", "--no-linters", "--format", "jsonl", "--no-observe"]
    with pytest.raises(SystemExit):
        epythet_cli(args)
    out, err = capsys.readouterr()
    assert "could not be read" in err and "could not be read" not in out
    assert "defaults" not in err


def test_repair_of_a_plain_folder_applies_ignore(tmp_path):
    (tmp_path / "keep.py").write_text("x = 1\n")
    (tmp_path / "scrap").mkdir()
    (tmp_path / "scrap" / "drop.py").write_text("x = 1\n")
    for ignore in (["scrap/"], [f"{tmp_path.resolve().as_posix()}/scrap/"]):
        # (both forms reach the plain-folder matching)
        _, files = _files_under(tmp_path, ignore=ignore)
        assert [p.name for p in files] == ["keep.py"]


def test_the_site_build_keeps_the_pages_of_a_project_under_an_ignored_name(tmp_path):
    root = _project(tmp_path / "[x]" / "tests" / "here", 'api_generator = "autoapi"')
    patterns = sphinx_settings(load_config(root))["autoapi_ignore"]

    def ignored(path):
        return any(fnmatch(path.resolve().as_posix(), p) for p in patterns)

    assert not ignored(root / "pkg" / "__init__.py")
    assert ignored(root / "pkg" / "tests" / "__init__.py")


@pytest.mark.parametrize(
    "ignore", [["pkg/tests/,scrap/"], [" pkg/tests/ ", ""], "pkg/tests/"]
)
def test_repair_reads_ignore_as_validate_does(tmp_path, ignore):
    _, files = _files_under(_project(tmp_path), ignore=ignore)
    assert [p.parent.name for p in files] == ["pkg"]


def test_a_file_symlinked_into_an_ignored_folder_stays_ignored(tmp_path):
    root = _project(tmp_path / "proj")
    shared = tmp_path / "shared.py"
    shared.write_text('"""Shared."""\n')
    link = root / "pkg" / "tests" / "link.py"
    try:
        link.symlink_to(shared)
    except OSError:
        pytest.skip("no symlinks here")
    absolute = f"{root.as_posix()}/pkg/tests/"
    assert is_ignored("pkg/tests/link.py", [absolute], location=link)


def test_a_folder_the_checkout_sits_in_does_not_ignore_the_project(tmp_path):
    root = _project(tmp_path / "src" / "proj")
    above = f"{(tmp_path / 'src').resolve().as_posix()}/"
    for token in (above, f"{root.resolve().as_posix()}/"):
        assert not is_ignored(
            "pkg/__init__.py", [token], location=root / "pkg" / "__init__.py"
        )


def test_lint_findings_under_an_absolute_pattern_are_dropped(tmp_path, monkeypatch):
    from epythet.validation import lint
    from epythet.validation.model import Finding

    root = _project(tmp_path)

    def runner(package_dir, **kwargs):
        found = [
            Finding(rule="x", level=0, severity="info", message="m", file=f)
            for f in ("pkg/__init__.py", "pkg/tests/__init__.py")
        ]
        return found, []

    monkeypatch.setattr(lint, "run_ruff", runner)
    monkeypatch.setattr(lint, "run_pydoclint", lambda *a, **k: ([], []))
    findings, _ = lint.run_lint_level(
        root / "pkg",
        project_dir=root,
        ignore=[f"{root.resolve().as_posix()}/pkg/tests/"],
    )
    assert [f.file for f in findings] == ["pkg/__init__.py"]


def test_a_nonsense_tool_key_is_a_note_not_a_crash(tmp_path):
    (tmp_path / "pyproject.toml").write_text("tool = 5\n")
    assert _tool_settings(tmp_path)[1]


def test_the_autoapi_globs_are_normalised(tmp_path):
    spelled = f"{tmp_path.as_posix()}/tests/docs/.."
    (pattern,) = _autoapi_ignore(["tests/"], spelled)
    assert "/.." not in pattern
