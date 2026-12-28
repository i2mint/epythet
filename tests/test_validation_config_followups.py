"""How ``validate``, ``repair`` and the site build read ``ignore`` and the configuration."""

from fnmatch import fnmatch

import pytest

from epythet.config import ConfigError, load_config
from epythet.confgen import sphinx_settings
from epythet.repair import _files_under
from epythet.validation import core
from epythet.validation.build import _tool_settings


def _project(root, tool="", *, project_table=True):
    package = root / "pkg"
    (package / "tests").mkdir(parents=True)
    for folder in (package, package / "tests"):
        (folder / "__init__.py").write_text('"""A module."""\n')
    table = '[project]\nname = "pkg"\nversion = "0.1"\n' if project_table else ""
    (root / "pyproject.toml").write_text(f"{table}[tool.epythet]\n{tool}\n")
    return root


def test_an_absolute_pattern_inside_the_project_still_matches(tmp_path):
    root = _project(tmp_path)
    ignore, problem = core._ignore_for(root, [f"{root.resolve().as_posix()}/pkg/tests/"])
    assert (ignore, problem) == (("pkg/tests/",), None)


def test_a_folder_without_configuration_gets_no_note(tmp_path):
    assert _tool_settings(tmp_path) == ({}, None)


def test_a_tool_table_without_a_project_table_is_reported(tmp_path):
    root = _project(tmp_path, 'ignore = ["x/"]', project_table=False)
    settings, problem = _tool_settings(root)
    assert settings == {} and "[project]" in problem


@pytest.mark.parametrize(
    "setting", ["ignore = 5", "ignore_extra = [1]", "docs_dir = 5"]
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
        _, files = _files_under(tmp_path, ignore=ignore)
        assert [p.name for p in files] == ["keep.py"]


def test_the_site_build_keeps_the_pages_of_a_project_under_an_ignored_name(tmp_path):
    root = _project(tmp_path / "tests" / "here", 'api_generator = "autoapi"')
    patterns = sphinx_settings(load_config(root))["autoapi_ignore"]

    def ignored(path):
        return any(fnmatch(path.resolve().as_posix(), p) for p in patterns)

    assert not ignored(root / "pkg" / "__init__.py")
    assert ignored(root / "pkg" / "tests" / "__init__.py")
