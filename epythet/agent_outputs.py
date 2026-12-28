"""Agent-facing outputs: ``llms.txt``, Markdown twins, link relations, aggregates.

Humans get the rendered HTML. Agents get, from the same build:

- ``llms.txt``: an index of every page with a one-line description, and
  ``<page>.md`` twins of every page, both produced by the ``sphinx_llm.txt``
  extension (which drives a second, Markdown build).
- ``<link rel="alternate" type="text/markdown">`` and
  ``<link rel="describedby" href="llms.txt">`` in every HTML page's ``<head>``,
  the llms.txt discovery contract. The plugin does not add these; the
  ``html-page-context`` hook here does.
- ``objects.inv``: the Sphinx inventory, already a machine-readable symbol index.
- Aggregates: one flat document with the whole site, at a stable URL at the
  site root: ``<package>.md`` (from the Markdown build's concatenation) and,
  when a renderer is available, ``<package>.pdf``. See :func:`write_aggregates`.

The ``aggregates`` seam is the ``aggregates`` key of the configuration:
``["md"]`` by default, ``["md", "pdf"]`` when a PDF is wanted.
"""

from __future__ import annotations

import shutil
import tempfile
from importlib.util import find_spec
from pathlib import Path

#: File the Markdown build writes when ``llms_txt_full_build`` is on.
LLMS_FULL_TXT = "llms-full.txt"


def sphinx_settings(*, description: str = "") -> dict:
    """The Sphinx configuration values for the agent outputs.

    ``llms_txt_full_build`` stays on because its concatenation is the ``<pkg>.md``
    aggregate; :func:`write_aggregates` renames it after the build.

    ``llms_txt_suffix_mode`` is pinned to ``"append"`` (``<page>.html.md``), the
    spelling :func:`link_relation_tags` and :func:`inject_link_relations_into_site`
    reference. sphinx-llm's default, ``"auto"``, also publishes the ``replace``
    spelling (``<page>.md``), which collides with the twin of a sibling page
    whenever a module is named ``html`` and aborts the build.
    """
    return {
        "llms_txt_enabled": True,
        "llms_txt_suffix_mode": "append",
        "llms_txt_full_build": True,
        "llms_txt_description": description,
        "llms_txt_summary_enabled": False,
    }


def inject_link_relations(app, pagename, templatename, context, doctree):
    """``html-page-context`` hook: advertise the Markdown twin and ``llms.txt``."""
    context["metatags"] = context.get("metatags", "") + link_relation_tags(pagename)


def link_relation_tags(pagename: str) -> str:
    """The two ``<link>`` tags for a page, with hrefs relative to that page.

    >>> print(link_relation_tags("_autosummary/pkg.mod"))
    <BLANKLINE>
    <link rel="alternate" type="text/markdown" href="pkg.mod.html.md">
    <link rel="describedby" href="../llms.txt" type="text/markdown">
    """
    depth = pagename.count("/")
    root = "../" * depth
    basename = pagename.rsplit("/", 1)[-1]
    return (
        f'\n<link rel="alternate" type="text/markdown" href="{basename}.html.md">'
        f'\n<link rel="describedby" href="{root}llms.txt" type="text/markdown">'
    )


def inject_link_relations_into_site(html_dir: str | Path) -> int:
    """Add the link relations to every built page that has a Markdown twin but no tag.

    Themes that do not render Sphinx's ``metatags`` block (shibuya) get nothing
    from the ``html-page-context`` hook; this post-build pass covers them.
    Returns the number of files changed.
    """
    html_dir = Path(html_dir)
    changed = 0
    for page in html_dir.rglob("*.html"):
        if not page.with_name(page.name + ".md").is_file():
            continue
        text = page.read_text(encoding="utf-8")
        if 'type="text/markdown"' in text or "</head>" not in text:
            continue
        pagename = page.relative_to(html_dir).with_suffix("").as_posix()
        text = text.replace("</head>", link_relation_tags(pagename) + "\n</head>", 1)
        page.write_text(text, encoding="utf-8")
        changed += 1
    return changed


def write_aggregates(
    html_dir: str | Path, *, package_name: str, aggregates: tuple[str, ...] = ("md",)
) -> dict[str, Path]:
    """Produce the flat single-document twins at the root of a built site.

    :param html_dir: the built site (``docsrc/_build/html``)
    :param package_name: names the files: ``<package_name>.md`` / ``.pdf``
    :param aggregates: which of ``"md"``, ``"pdf"`` to produce
    :return: the files written, keyed by kind

    The ``.md`` aggregate is the Markdown build's ``llms-full.txt`` renamed, and
    ``llms.txt`` is rewritten to point at it. The ``.pdf`` aggregate is rendered
    from the same text by :func:`markdown_to_pdf` (with or without the ``.md``
    one), which needs an optional renderer; when none is installed the PDF is
    skipped with a notice.
    """
    html_dir = Path(html_dir)
    written: dict[str, Path] = {}
    md_target = html_dir / f"{package_name}.md"
    full = html_dir / LLMS_FULL_TXT
    if "md" in aggregates and full.is_file():
        shutil.move(str(full), str(md_target))
        _point_llms_txt_at(html_dir / "llms.txt", LLMS_FULL_TXT, md_target.name)
        written["md"] = md_target
    source_md = "md" in written  # else an .md left by an earlier build may be stale
    if "pdf" in aggregates and (source_md or full.is_file()):
        pdf_target = html_dir / f"{package_name}.pdf"
        if source_md:
            pdf = markdown_to_pdf(md_target, pdf_target)
        else:  # no .md twin asked for: render from a copy named like it (the title)
            with tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / md_target.name
                shutil.copyfile(full, source)
                pdf = markdown_to_pdf(source, pdf_target)
        if pdf is None:  # do not serve the one an earlier build left
            if pdf_target.is_file():
                print(f"Removing {pdf_target.name}, which this build could not remake.")
                pdf_target.unlink()
        else:
            written["pdf"] = pdf
    return written


def _has_pdf_renderer() -> bool:
    """Whether a renderer :func:`markdown_to_pdf` can use is installed."""
    return any(find_spec(name) is not None for name in ("playwright", "weasyprint"))


def markdown_to_pdf(md_path: Path, pdf_path: Path) -> Path | None:
    """Render a Markdown file to PDF, without LaTeX.

    Tries, in order: Playwright (Chromium print-to-PDF, best fidelity) and
    WeasyPrint. Returns ``None``, with a printed notice, when neither is installed
    or neither can run (Playwright without its browser, WeasyPrint without its
    system libraries): a missing PDF does not fail the build.
    """
    html = _markdown_to_html(md_path)
    could_not_run = False
    for renderer in (_pdf_via_playwright, _pdf_via_weasyprint):
        try:
            renderer(html, pdf_path)
            return pdf_path
        except ImportError:
            continue
        except Exception as error:  # installed but cannot run
            could_not_run = True
            why = _first_telling_line(error)
            print(
                f"{renderer.__name__.removeprefix('_pdf_via_')} could not render "
                f"{pdf_path.name}: {why}"
            )
            continue
    reason = "could run" if could_not_run else "installed"
    print(
        f"Skipping {pdf_path.name}: no PDF renderer {reason}. "
        "Install one with `pip install playwright && "
        "playwright install --with-deps chromium` "
        "or `pip install weasyprint`."
    )
    return None


def _first_telling_line(error: Exception) -> str:
    """One line of an error that says something: Playwright draws a multi-line box,
    and may put only ``BrowserType.launch:`` before it.

    >>> _first_telling_line(RuntimeError("Type.launch: \\n╔════╗\\n║ Missing libraries ║"))
    'Missing libraries'
    """
    lines = (line.strip(" \t║│╔╗╚╝═─|+-") for line in str(error).splitlines())
    return next(
        (s for s in lines if any(map(str.isalnum, s)) and not s.endswith(":")),
        type(error).__name__,
    )


def _markdown_to_html(md_path: Path) -> str:
    try:
        import markdown_it  # noqa: F401  (a myst-parser dependency)
        from markdown_it import MarkdownIt

        body = (
            MarkdownIt("commonmark", {"html": False})
            .enable("table")
            .render(md_path.read_text(encoding="utf-8"))
        )
    except ImportError:
        body = f"<pre>{md_path.read_text(encoding='utf-8')}</pre>"
    return (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "body{font-family:system-ui,sans-serif;max-width:52em;margin:2em auto;line-height:1.45}"
        "pre,code{font-family:ui-monospace,monospace;font-size:.9em}"
        "pre{background:#f4f4f4;padding:.6em;overflow-x:auto;white-space:pre-wrap}"
        "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.2em .5em}"
        f"</style><title>{md_path.stem}</title></head><body>{body}</body></html>"
    )


def _pdf_via_playwright(html: str, pdf_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html)
        page.pdf(path=str(pdf_path), format="A4", print_background=True)
        browser.close()


def _pdf_via_weasyprint(html: str, pdf_path: Path) -> None:
    from weasyprint import HTML

    HTML(string=html).write_pdf(str(pdf_path))


def _point_llms_txt_at(llms_txt: Path, old_name: str, new_name: str) -> None:
    if llms_txt.is_file():
        text = llms_txt.read_text(encoding="utf-8")
        llms_txt.write_text(text.replace(old_name, new_name), encoding="utf-8")
