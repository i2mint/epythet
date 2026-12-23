"""The PDF aggregate: made without the .md twin, linked only when it can be written."""

from pathlib import Path

from epythet import agent_outputs
from epythet.scaffold import render_aggregates_block
from epythet.config import DocsConfig


def _site(tmp_path):
    site = tmp_path / "html"
    site.mkdir()
    (site / agent_outputs.LLMS_FULL_TXT).write_text("# pkg\n\nAll of it.\n")
    (site / "llms.txt").write_text(f"- [all]({agent_outputs.LLMS_FULL_TXT})\n")
    return site


def _fake_renderer(monkeypatch):
    seen = []

    def render(md_path, pdf_path):
        seen.append(Path(md_path).name)
        Path(pdf_path).write_bytes(b"%PDF")
        return Path(pdf_path)

    monkeypatch.setattr(agent_outputs, "markdown_to_pdf", render)
    return seen


def test_pdf_alone_is_made_without_publishing_the_md(tmp_path, monkeypatch):
    seen = _fake_renderer(monkeypatch)
    site = _site(tmp_path)
    written = agent_outputs.write_aggregates(site, package_name="pkg", aggregates=("pdf",))
    assert set(written) == {"pdf"} and (site / "pkg.pdf").is_file()
    assert seen == ["pkg.md"]  # the title comes from the package name
    assert not (site / "pkg.md").exists()


def test_both_still_make_both(tmp_path, monkeypatch):
    _fake_renderer(monkeypatch)
    site = _site(tmp_path)
    written = agent_outputs.write_aggregates(site, package_name="pkg", aggregates=("md", "pdf"))
    assert set(written) == {"md", "pdf"} and (site / "pkg.md").is_file()


def test_the_landing_page_links_a_pdf_only_with_a_renderer(tmp_path, monkeypatch):
    config = DocsConfig(name="pkg", project_dir=tmp_path, aggregates=("md", "pdf"))
    monkeypatch.setattr(agent_outputs, "_has_pdf_renderer", lambda: False)
    block = render_aggregates_block(config)
    assert "pkg.md" in block and "pkg.pdf" not in block
    monkeypatch.setattr(agent_outputs, "_has_pdf_renderer", lambda: True)
    assert "pkg.pdf" in render_aggregates_block(config)
