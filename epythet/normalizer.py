"""Build-time docstring normalizer: fix the markup artifacts people actually write.

Docstrings in the wild mix reStructuredText, Google sections and Markdown
habits. Sphinx renders the RST and napoleon handles the Google sections, but a
handful of recurring slips render wrongly, mostly *silently*: a doctest glued
to the prose above it becomes a paragraph starting with ``>>>``; a Markdown
fence is printed literally; ``Returns: text`` on one line is just a sentence;
``*args`` opens an emphasis that never closes.

This module rewrites those cases on the fly, in the ``autodoc-process-docstring``
event, so the rendered site is right without editing any source. Each rule is a
pure function ``list[str] -> list[str]`` and :data:`DEFAULT_RULES` is the
ordered tuple that runs by default. The rules only touch prose: lines inside
doctest blocks, literal blocks, directive bodies and ASCII-art drawings are
left byte-for-byte alone, because doctests are executed and code is code.

**The principle: rewrite only what is unambiguous; otherwise report.** A rule
fires when the line can mean one thing (a ``>>>`` glued to prose is a doctest;
a ```` ``` ```` fence is a fence) and stays out when the author's intent has two
readings. So a ``#`` line becomes a rubric only when it is shaped like a
Markdown heading and stands alone between blank lines, never when it could be
a code comment; ``text:`` followed by an indented block becomes a literal
block only when the block reads as code, never when it reads as a paragraph or
a definition; a section one-liner folds in the prose that wraps it, never a
field list that follows it; and nothing at all is rewritten inside the body of
a Google section (an argument called ``x:`` is not a literal block marker, an
argument called ``error:`` is not a section) or inside a drawing. What the
rules leave alone, ``epythet validate`` reports (DR014 for the accidental
definition list, DR002 for the bare section header, DR031 for the commented
doctest), so nothing is silently dropped: the same fixture that pins a rule's
silence pins the finding that replaces it.

The rules, in order:

1. ``fences_to_code_blocks``: ```` ```lang ```` fences become ``.. code-block:: lang``.
2. ``fix_short_underlines``: a section underline shorter than its title is extended.
3. ``google_one_liners``: ``Returns: text`` becomes a real ``Returns:`` section.
4. ``bare_headers_to_rubrics``: ``Examples:`` with unindented content becomes a rubric.
5. ``markdown_headings_to_rubrics``: ``## Title`` becomes ``.. rubric:: Title``.
6. ``literal_block_after_colon``: prose ending in ``:`` followed by an indented
   block gets the ``::`` that makes it a literal block.
7. ``reflow_list_continuations``: a wrapped list or field line at the marker's
   own indentation is indented under it.
8. ``blank_lines_between_blocks``: a blank line is inserted before a doctest,
   list or field list that follows prose, and after an indented block ends;
   not when the block sits directly under its own section header.
9. ``markdown_links_to_rst``: ``[text](url)`` becomes ```text <url>`_``.
10. ``escape_unmatched_stars``: ``*args`` / ``**kwargs`` in prose are escaped.

>>> print(normalize_text('''Do the thing.
... Options are:
... - fast
... - slow
... Returns: the answer, which may
... span lines.
... '''))
Do the thing.
Options are:
<BLANKLINE>
- fast
- slow
<BLANKLINE>
Returns:
    the answer, which may
    span lines.
<BLANKLINE>
>>> normalize_docstring(["Text", "    >>> f(1)", "    3"])
['Text', '', '    >>> f(1)', '    3']
"""

from __future__ import annotations

import re
from typing import Callable, Iterable, Sequence

from docutils.utils import punctuation_chars

Rule = Callable[[list[str]], list[str]]

#: Section names napoleon recognises (Google style), lowercase.
GOOGLE_SECTIONS = frozenset(
    {
        "args", "arguments", "attention", "attributes", "caution", "danger", "error",
        "example", "examples", "hint", "important", "keyword args", "keyword arguments",
        "methods", "note", "notes", "other parameters", "parameters", "receive",
        "receives", "return", "returns", "raise", "raises", "references", "see also",
        "tip", "todo", "warning", "warnings", "warn", "warns", "yield", "yields",
    }
)  # fmt: skip

_DOCTEST_RE = re.compile(r"^\s*>>>( |$)")
_DOCTEST_CONT_RE = re.compile(r"^\s*\.\.\.( |$)")
_BULLET_RE = re.compile(r"^\s*([-*+•]|\d+[.)]|#\.)\s+\S")
_FIELD_RE = re.compile(r"^\s*:[A-Za-z_][^:]*:(\s|$)")
_DIRECTIVE_RE = re.compile(r"^\s*\.\.\s+[\w:-]+::")
_FENCE_RE = re.compile(r"^(\s*)```+\s*([\w+.-]*)\s*$")
_MD_HEADING_RE = re.compile(r"^(\s*)#{1,6}\s+(\S.*?)\s*#*\s*$")
_MD_LINK_RE = re.compile(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)")
_UNDERLINE_RE = re.compile(r"""^\s*([=\-~^"'*+#`:.])\1{2,}\s*$""")
_SECTION_HEADER_RE = re.compile(r"^(\s*)([A-Z][A-Za-z ]+):\s*$")
_SECTION_ONE_LINER_RE = re.compile(r"^(\s*)([A-Z][A-Za-z ]+):\s+(\S.*)$")
_LITERAL_SPAN_RE = re.compile(r"``.+?``|`[^`]+`")
_STAR_WORD_RE = re.compile(r"(?<![\w\\*])(\*\*?)(?=\w)")
#: A token that is a plain word (optionally followed by punctuation): what prose is made of.
_PLAIN_WORD_RE = re.compile(r"^[A-Za-z]+[,.;:!?)]*$")
#: Box-drawing, block and arrow characters: a line with one is part of a drawing.
_BOX_CHAR_RE = re.compile(r"[─-◿←-⇿]")
#: ASCII arrows and box edges that mark a drawing made of plain characters.
_ASCII_ART_RE = re.compile(
    r"-{2,}>|<-{2,}|={2,}>|<={2,}|\+-{2,}|-{2,}\+|^\s*[|+]\s*$|\|\s{2,}\|"
)

BLANK, PROSE, DOCTEST, LITERAL, LIST, FIELD, FENCE, ART = (
    "blank", "prose", "doctest", "literal", "list", "field", "fence", "art",
)  # fmt: skip
_CODE_CONTEXTS = frozenset({DOCTEST, LITERAL, FENCE, ART})
_PROSE_LIKE = frozenset({PROSE, LIST, FIELD})
#: How many plain words make a line read as prose rather than code.
PROSE_WORDS = 4
#: How many lines of a run must be drawing lines for the run to be a drawing.
ART_MIN_LINES = 2


def indent_of(line: str) -> int:
    """Number of leading spaces (tabs count as one).

    >>> indent_of("    x"), indent_of("x"), indent_of("")
    (4, 0, 0)
    """
    return len(line) - len(line.lstrip())


def line_contexts(lines: Sequence[str]) -> list[str]:
    """Classify every line as blank, prose, doctest, literal, list, field, fence or art.

    The classification is what keeps every rule away from code: a line inside a
    doctest block, a ``::`` literal block, a directive body, a Markdown fence or
    an ASCII-art drawing is never rewritten.

    >>> line_contexts(["Text:", "", "    >>> 1", "    1", "", "- a", "  b", "", ":param x: y"])
    ['prose', 'blank', 'doctest', 'doctest', 'blank', 'list', 'list', 'blank', 'field']
    >>> line_contexts(["    >>> 1", "    1", "back to prose"])
    ['doctest', 'doctest', 'prose']
    >>> line_contexts(["a --> b", "  |", "  v", "- c"])
    ['art', 'art', 'art', 'list']
    """
    contexts = _line_contexts(lines)
    for start, end in _art_runs(lines):
        contexts[start:end] = [ART] * (end - start)
    return contexts


def is_art_line(line: str) -> bool:
    """Whether ``line`` is a piece of a drawing: box characters, arrows, or mostly strokes.

    >>> is_art_line("│ 0 │ ──▶ │ 2 │"), is_art_line("  +----+"), is_art_line("- a bullet")
    (True, True, False)
    >>> is_art_line("func1 --> merge"), is_art_line("x = 1  # comment")
    (True, False)
    """
    if _DOCTEST_RE.match(line):
        return False  # a bare ``>>>`` prompt is all strokes, and never a drawing
    return _is_stroke_line(line) or bool(_ASCII_ART_RE.search(line))


def _is_stroke_line(line: str) -> bool:
    """A line drawn with box characters or made at least half of strokes: art beyond doubt."""
    stripped = line.strip()
    if not stripped:
        return False
    if _BOX_CHAR_RE.search(stripped):
        return True
    strokes = sum(ch in "-+|/\\_<>^v" for ch in stripped)
    return len(stripped) >= 3 and strokes / len(stripped) >= 0.5


def _art_runs(lines: Sequence[str]) -> list[tuple[int, int]]:
    """``(start, end)`` of every drawing: a run of non-blank lines that is mostly art.

    Short label lines inside the run (``a``, ``v``, ``merge``) belong to the
    drawing; a run with fewer than :data:`ART_MIN_LINES` art lines is prose. A
    doctest, bullet or field line ends a run (``- a --> b`` is a list item that
    happens to hold an arrow), unless it is itself drawn in strokes.
    """
    runs: list[tuple[int, int]] = []
    i = 0
    while i < len(lines):
        if not lines[i].strip() or _breaks_art(lines[i]):
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].strip() and not _breaks_art(lines[j]):
            j += 1
        art = [is_art_line(line) for line in lines[i:j]]
        labels = [_is_label(line) for line in lines[i:j]]
        if sum(art) >= ART_MIN_LINES and all(a or l for a, l in zip(art, labels)):
            runs.append((i, j))
        i = j
    return runs


def _breaks_art(line: str) -> bool:
    if _DOCTEST_RE.match(line):
        return True
    return bool(
        (_BULLET_RE.match(line) or _FIELD_RE.match(line)) and not _is_stroke_line(line)
    )


def _is_label(line: str) -> bool:
    """A short caption inside a drawing: up to three tokens, no sentence punctuation."""
    tokens = line.split()
    return 0 < len(tokens) <= 3 and not line.rstrip().endswith((".", "!", "?", ":"))


def google_section_bodies(lines: Sequence[str]) -> list[int | None]:
    """For every line, the indentation of the Google section body it is in, else ``None``.

    A section is a known header (``Args:``, ``Returns:``, ...) on its own line
    with an indented body below; the body ends at the first non-blank line
    that is not deeper than the header. Rules use this to stay out of section
    bodies, where ``x:`` is an argument and not a literal-block lead-in.

    >>> google_section_bodies(["Args:", "    x: the x", "        more", "", "Text."])
    [None, 4, 4, 4, None]
    """
    bodies: list[int | None] = [None] * len(lines)
    i = 0
    while i < len(lines):
        if not _is_section_header(lines[i]):
            i += 1
            continue
        header_indent = indent_of(lines[i])
        first = _next_nonblank(lines, i + 1)
        if first is None or indent_of(lines[first]) <= header_indent:
            i += 1
            continue
        body_indent = indent_of(lines[first])
        j = i + 1
        while j < len(lines) and (
            not lines[j].strip() or indent_of(lines[j]) > header_indent
        ):
            bodies[j] = body_indent
            j += 1
        i = j
    return bodies


def _looks_like_prose(line: str) -> bool:
    """Whether a line reads as a sentence rather than a command or an expression.

    At least :data:`PROSE_WORDS` plain words and a sentence's punctuation at the
    end (a wrapped line ends in a comma as often as a period), or half again
    as many plain words with no punctuation at all.

    >>> _looks_like_prose("which will just return the (args,"), _looks_like_prose("x = f(a, b)")
    (True, False)
    >>> _looks_like_prose("pip install foo bar"), _looks_like_prose("the name of the thing to do")
    (False, True)
    """
    words = sum(bool(_PLAIN_WORD_RE.match(t)) for t in line.split())
    punctuated = line.rstrip().endswith((".", ",", ";", ":", "!", "?"))
    return words >= PROSE_WORDS and (punctuated or words >= PROSE_WORDS * 3 // 2)


_CODE_SIGNAL_RE = re.compile(r"[=(){}\[\]<>$@#|/\\*]|::|--|\.py\b")


def _looks_like_code(block: Sequence[str]) -> bool:
    """Whether an indented block is unmistakably code: no prose line, and a code signal somewhere.

    >>> _looks_like_code(["python run.py  # top 12"]), _looks_like_code(["the thing to do."])
    (True, False)
    >>> _looks_like_code(["fast"]), _looks_like_code(["{'a': 1}"])
    (False, True)
    """
    nonblank = [line for line in block if line.strip()]
    return (
        bool(nonblank)
        and not any(_looks_like_prose(line) for line in nonblank)
        and any(_CODE_SIGNAL_RE.search(line) for line in nonblank)
    )


def _line_contexts(lines: Sequence[str]) -> list[str]:
    contexts: list[str] = []
    block: str | None = None  # doctest / list / field, reset on a blank line
    block_indent = 0  # indentation of the >>> that opened a doctest block
    literal_indent: int | None = None  # inside a :: or directive block
    in_fence = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if block is not None and stripped and indent_of(line) < block_indent:
            block = None  # a line shallower than the block's marker ends the block
        if in_fence:
            contexts.append(FENCE)
            if stripped.startswith("```"):
                in_fence = False
            continue
        if literal_indent is not None:
            if not stripped:
                contexts.append(BLANK)
                continue
            if indent_of(line) > literal_indent:
                contexts.append(LITERAL)
                continue
            literal_indent = None
        if not stripped:
            contexts.append(BLANK)
            block = None
            continue
        if stripped.startswith("```"):
            contexts.append(FENCE)
            in_fence = True
            block = None
            continue
        if block == DOCTEST:
            contexts.append(DOCTEST)
            continue
        if _DOCTEST_RE.match(line):
            contexts.append(DOCTEST)
            block = DOCTEST
            block_indent = indent_of(line)
            continue
        if _DIRECTIVE_RE.match(line):
            contexts.append(LITERAL)
            literal_indent = indent_of(line)
            block = None
            continue
        if _BULLET_RE.match(line):
            contexts.append(LIST)
            if block != LIST:
                block_indent = indent_of(line)
            block = LIST
            continue
        if _FIELD_RE.match(line):
            contexts.append(FIELD)
            if block != FIELD:
                block_indent = indent_of(line)
            block = FIELD
            continue
        if block in (LIST, FIELD):
            contexts.append(block)
        else:
            contexts.append(PROSE)
        if stripped.endswith("::") and not stripped.startswith(".."):
            literal_indent = indent_of(line)
    return contexts


def _is_section_header(line: str) -> bool:
    m = _SECTION_HEADER_RE.match(line)
    return bool(m) and m.group(2).lower() in GOOGLE_SECTIONS


_HEADING_CODE_RE = re.compile(r"[=(){}\[\]]|>>>|\|")


def _is_heading_title(title: str) -> bool:
    """Whether ``title`` reads as a Markdown heading rather than a comment.

    >>> _is_heading_title("Making a signature"), _is_heading_title("x=1, y=(2, 3)")
    (True, False)
    >>> _is_heading_title("Can infer types:"), _is_heading_title("TODO: fix"), _is_heading_title("true")
    (False, False, False)
    >>> _is_heading_title("3 ways to do it"), _is_heading_title("`Sig` basics")
    (True, True)
    """
    title = title.strip()
    return (
        bool(title)
        and (title[0].isupper() or title[0].isdigit() or title[0] == "`")
        and not title.endswith((":", ".", ",", ";"))
        and not _HEADING_CODE_RE.search(title)
        and not re.match(r"[A-Z]{2,}:", title)  # TODO: / FIXME: / NOTE: tags
    )


def _next_nonblank(lines: Sequence[str], start: int) -> int | None:
    for j in range(start, len(lines)):
        if lines[j].strip():
            return j
    return None


# --------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------


def fences_to_code_blocks(lines: list[str]) -> list[str]:
    """Turn Markdown code fences into ``.. code-block::`` directives.

    >>> normalize_text("Run:\\n```bash\\npip install x\\n```\\nDone.", rules=[fences_to_code_blocks])
    'Run:\\n\\n.. code-block:: bash\\n\\n    pip install x\\n\\nDone.'
    """
    contexts = line_contexts(lines)
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = _FENCE_RE.match(lines[i])
        if not (m and contexts[i] == FENCE):
            out.append(lines[i])
            i += 1
            continue
        indent, lang = m.group(1), m.group(2) or "text"
        body: list[str] = []
        j = i + 1
        while j < len(lines) and not lines[j].strip().startswith("```"):
            body.append(lines[j])
            j += 1
        body = _reindent(body, len(indent) + 4)
        _ensure_trailing_blank(out)
        out.append(f"{indent}.. code-block:: {lang}")
        out.append("")
        out.extend(body)
        out.append("")
        i = j + 1
    return out


def fix_short_underlines(lines: list[str]) -> list[str]:
    """Extend a title underline that is shorter than its title.

    >>> normalize_text("Examples\\n----\\ntext", rules=[fix_short_underlines])
    'Examples\\n--------\\ntext'
    """
    contexts = line_contexts(lines)
    out = list(lines)
    for i in range(1, len(lines)):
        m = _UNDERLINE_RE.match(lines[i])
        if not m or contexts[i] in _CODE_CONTEXTS:
            continue
        title = lines[i - 1]
        if not title.strip() or contexts[i - 1] != PROSE or _UNDERLINE_RE.match(title):
            continue
        if i >= 2 and lines[i - 2].strip() and not _UNDERLINE_RE.match(lines[i - 2]):
            continue  # a paragraph line, not a title
        if (
            title.rstrip().endswith((".", "!", "?", ",", ";", ":"))
            or len(lines[i].strip()) < 4
        ):
            continue  # a sentence over a Markdown rule, not a title
        width = len(title.rstrip())
        if len(lines[i].rstrip()) < width:
            out[i] = " " * indent_of(title) + m.group(1) * (width - indent_of(title))
    return out


def google_one_liners(lines: list[str]) -> list[str]:
    """Expand ``Returns: text`` (and other one-line sections) into real sections.

    Prose lines that wrap the sentence at the same indentation are folded into
    the section body; a field list, a bullet list, a Markdown heading or another
    section ends it. Inside the body of another section the line is an entry
    (an argument called ``error``), not a header, and is left alone.

    >>> normalize_text("Returns: a thing that\\nspans two lines.\\n\\nNext.", rules=[google_one_liners])
    'Returns:\\n    a thing that\\n    spans two lines.\\n\\nNext.'
    >>> normalize_text("Returns: a thing.\\n## Notes\\nText.", rules=[google_one_liners])
    'Returns:\\n    a thing.\\n\\n## Notes\\nText.'
    >>> normalize_text("Note: be careful.\\n:return: the thing", rules=[google_one_liners])
    'Note:\\n    be careful.\\n\\n:return: the thing'
    """
    contexts = line_contexts(lines)
    bodies = google_section_bodies(lines)
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = _SECTION_ONE_LINER_RE.match(lines[i])
        if not (
            m
            and contexts[i] in _PROSE_LIKE
            and bodies[i] is None
            and m.group(2).lower() in GOOGLE_SECTIONS
        ):
            out.append(lines[i])
            i += 1
            continue
        indent, header, rest = m.group(1), m.group(2), m.group(3)
        _ensure_trailing_blank(out)
        out.append(f"{indent}{header}:")
        out.append(f"{indent}    {rest}")
        j = i + 1
        while (
            j < len(lines)
            and contexts[j] in _PROSE_LIKE  # a wrapped sentence, wherever it sits
            and not _BULLET_RE.match(lines[j])  # ... but a new bullet ends it
            and not _FIELD_RE.match(lines[j])  # ... and so does a field
            and indent_of(lines[j]) == len(indent)
            and not _SECTION_ONE_LINER_RE.match(lines[j])
            and not _is_section_header(lines[j])
            and not _MD_HEADING_RE.match(lines[j])
        ):
            out.append(f"{indent}    {lines[j].strip()}")
            j += 1
        if j < len(lines) and lines[j].strip():
            out.append("")
        i = j
    return out


def bare_headers_to_rubrics(lines: list[str]) -> list[str]:
    """Turn a section header with no indented body into a rubric.

    napoleon only recognises ``Examples:`` when its content is indented; when
    the doctest below sits at the same indentation, the header rendered as a
    stray paragraph. A rubric is what napoleon itself emits for the section.

    >>> normalize_text("Examples:\\n\\n>>> f()\\n1", rules=[bare_headers_to_rubrics])
    '.. rubric:: Examples\\n\\n>>> f()\\n1'
    """
    contexts = line_contexts(lines)
    out = list(lines)
    for i, line in enumerate(lines):
        if contexts[i] != PROSE or not _is_section_header(line):
            continue
        j = _next_nonblank(lines, i + 1)
        if j is not None and indent_of(lines[j]) > indent_of(line):
            continue  # a proper section; napoleon handles it
        m = _SECTION_HEADER_RE.match(line)
        out[i] = f"{m.group(1)}.. rubric:: {m.group(2)}"
        if j is not None and j == i + 1:
            out[i] += "\n"  # split below into a blank line
    return _split_embedded_newlines(out)


def markdown_headings_to_rubrics(lines: list[str]) -> list[str]:
    """Render ``## Heading`` as a rubric instead of a literal ``##``.

    A ``#`` line is also how a code comment, a commented-out doctest and its
    output (``# True``) or a commented-out paragraph look, so the rule wants a
    heading shape: ``#`` marks, a space, then a title that starts with a
    capital letter, a digit or a backtick, holds no code (``=``, ``(``,
    ``>>>``) and no trailing ``:`` or ``.``, and is not a ``TODO:`` tag. A
    single ``#`` must also follow a blank line (or open the docstring);
    ``##`` and deeper may sit against prose. No heading of any level sits
    against another ``#`` line (that is a commented-out paragraph or doctest)
    or right after code.

    >>> normalize_text("Intro.\\n## Usage\\nText.", rules=[markdown_headings_to_rubrics])
    'Intro.\\n\\n.. rubric:: Usage\\n\\nText.'
    >>> normalize_text("# >>> f()\\n# True", rules=[markdown_headings_to_rubrics])
    '# >>> f()\\n# True'
    >>> normalize_text("# Making a signature\\nText.", rules=[markdown_headings_to_rubrics])
    '.. rubric:: Making a signature\\n\\nText.'
    >>> normalize_text("Intro.\\n# Not a heading\\n\\nText.", rules=[markdown_headings_to_rubrics])
    'Intro.\\n# Not a heading\\n\\nText.'
    """
    contexts = line_contexts(lines)
    out: list[str] = []
    for i, line in enumerate(lines):
        m = _MD_HEADING_RE.match(line)
        if not (m and contexts[i] == PROSE and _is_heading_title(m.group(2))):
            out.append(line)
            continue
        if i > 0 and contexts[i - 1] in _CODE_CONTEXTS:
            out.append(line)
            continue
        neighbours = [lines[k] for k in (i - 1, i + 1) if 0 <= k < len(lines)]
        if any(n.lstrip().startswith("#") for n in neighbours):
            out.append(line)  # one of a run of comment lines
            continue
        single = line.lstrip().startswith("# ")
        if single and i > 0 and lines[i - 1].strip():
            out.append(line)  # a lone ``#`` glued to the text above is a comment
            continue
        _ensure_trailing_blank(out)
        out.append(f"{m.group(1)}.. rubric:: {m.group(2)}")
        if i + 1 < len(lines) and lines[i + 1].strip():
            out.append("")
    return out


def literal_block_after_colon(lines: list[str]) -> list[str]:
    """Make ``text:`` followed by an indented block a proper ``::`` literal block.

    Only when the block is unmistakably code (:func:`_looks_like_code`: no
    line reads as prose and some line carries a code signal such as ``=``,
    ``(`` or ``#``), and never inside a Google section body, where ``x:`` is an
    argument. A lead-in over an indented paragraph is a definition list the
    author may have meant; it is left alone and DR014 reports it. A lone
    ``Usage:`` or ``Output:`` over a command or a value is code all the same.

    >>> normalize_text("For example:\\n    x = f(1)\\nThen more.", rules=[literal_block_after_colon])
    'For example::\\n\\n    x = f(1)\\n\\nThen more.'
    >>> normalize_text("Usage:\\n    python run.py  # top 12", rules=[literal_block_after_colon])
    'Usage::\\n\\n    python run.py  # top 12'
    >>> normalize_text("specifying:\\n    the name of the thing to do.", rules=[literal_block_after_colon])
    'specifying:\\n    the name of the thing to do.'
    >>> normalize_text("Args:\\n    x:\\n        The x.", rules=[literal_block_after_colon])
    'Args:\\n    x:\\n        The x.'
    """
    contexts = line_contexts(lines)
    bodies = google_section_bodies(lines)
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        stripped = line.rstrip()
        j = i + 1
        eligible = (
            contexts[i] == PROSE
            and bodies[i] is None
            and stripped.endswith(":")
            and not stripped.endswith("::")
            and not _is_section_header(line)
            and not _FIELD_RE.match(line)
            and j < len(lines)
            and lines[j].strip()
            and indent_of(lines[j]) > indent_of(line)
            and contexts[j] not in (DOCTEST, LIST, FIELD, ART)
            and not _BULLET_RE.match(lines[j])
        )
        if not eligible:
            i += 1
            continue
        block_indent = indent_of(line)
        end = j
        while end < len(lines) and (
            not lines[end].strip() or indent_of(lines[end]) > block_indent
        ):
            end += 1
        if not _looks_like_code(lines[j:end]):
            i += 1
            continue  # an indented paragraph or a definition, not code: report, do not rewrite
        out[-1] = stripped + ":"
        out.append("")
        out.extend(lines[j:end])
        if end < len(lines) and out[-1].strip():
            out.append("")
        i = end
    return out


def blank_lines_between_blocks(lines: list[str]) -> list[str]:
    """Separate prose from the doctest, list, field list or indented block after it.

    The missing blank line before ``>>>`` is the single most common artifact in
    the fleet: without it Sphinx renders the doctest as a paragraph and
    ``sphinx.ext.doctest`` never runs it.

    >>> normalize_text("Prose\\n>>> f()\\n1", rules=[blank_lines_between_blocks])
    'Prose\\n\\n>>> f()\\n1'
    >>> normalize_text("Prose\\n:param x: y\\n    more\\n:param z: w", rules=[blank_lines_between_blocks])
    'Prose\\n\\n:param x: y\\n    more\\n:param z: w'
    >>> normalize_text("Text:\\n    indented\\nback", rules=[blank_lines_between_blocks])
    'Text:\\n    indented\\n\\nback'

    Inside a Google section body the entries are a definition list, where
    consecutive terms need no blank line between them, so a dedent from a
    wrapped ``Args:`` entry to the next entry is left as written:

    >>> normalize_text("Args:\\n    a: one that\\n        wraps.\\n    b: two.", rules=[blank_lines_between_blocks])
    'Args:\\n    a: one that\\n        wraps.\\n    b: two.'

    A block immediately under its own section header is left alone: napoleon
    renders ``Examples:`` followed directly by a doctest or list identically
    with or without the blank line, so inserting one only trips ``D412``
    (pydocstyle's "no blank lines between a section header and its content").

    >>> normalize_text("Examples:\\n    >>> f()\\n    1", rules=[blank_lines_between_blocks])
    'Examples:\\n    >>> f()\\n    1'
    """
    contexts = line_contexts(lines)
    bodies = google_section_bodies(lines)
    out: list[str] = []
    for i, line in enumerate(lines):
        if i > 0 and lines[i - 1].strip() and line.strip():
            prev_ctx, ctx = contexts[i - 1], contexts[i]
            # A blank line *before* a block that follows a drawing is outside the
            # drawing, and a doctest glued to one still has to be separated to run.
            starts_block = (
                ctx in (DOCTEST, LIST, FIELD)
                and prev_ctx not in (ctx, DOCTEST, FENCE, LITERAL)
                and not _is_section_header(lines[i - 1])
            )
            next_is_deeper = i + 1 < len(lines) and indent_of(lines[i + 1]) > indent_of(
                line
            )
            next_entry = (
                bodies[i] is not None
                and indent_of(line) == bodies[i]
                and prev_ctx == PROSE
                and ctx == PROSE
            )
            dedents = (
                indent_of(line) < indent_of(lines[i - 1])
                and ctx not in _CODE_CONTEXTS
                and not (ctx == prev_ctx and ctx in (LIST, FIELD))
                and not next_is_deeper  # a new definition-list term, not a return to prose
                and not next_entry  # the next ``Args:`` entry after a wrapped one
            )
            if starts_block or dedents:
                out.append("")
        out.append(line)
    return out


def markdown_links_to_rst(lines: list[str]) -> list[str]:
    """Rewrite ``[text](url)`` links as RST hyperlinks, outside code and literals.

    >>> normalize_text("See [the docs](https://x.org/a) now.", rules=[markdown_links_to_rst])
    'See `the docs <https://x.org/a>`_ now.'
    """
    contexts = line_contexts(lines)
    return [
        _outside_literal_spans(line, lambda s: _MD_LINK_RE.sub(r"`\1 <\2>`_", s))
        if ctx not in _CODE_CONTEXTS
        else line
        for line, ctx in zip(lines, contexts)
    ]


def escape_unmatched_stars(lines: list[str]) -> list[str]:
    """Escape ``*args`` and ``**kwargs`` in prose so they are not read as emphasis.

    Only a star run that is never closed, on its line or on the next line of the
    same paragraph, is escaped, so real ``*emphasis*`` and ``**strong**`` (even
    wrapped over two lines) are untouched.

    >>> normalize_text("Takes *args and **kwargs, *really*.", rules=[escape_unmatched_stars])
    'Takes \\\\*args and \\\\*\\\\*kwargs, *really*.'
    >>> normalize_text("A *wrapped\\nemphasis*.", rules=[escape_unmatched_stars])
    'A *wrapped\\nemphasis*.'
    """
    contexts = line_contexts(lines)
    fields = _field_section_bodies(lines)
    out = []
    for k, (line, ctx) in enumerate(zip(lines, contexts)):
        if ctx in _CODE_CONTEXTS:
            out.append(line)
            continue
        tail = _paragraph_continuation(lines, contexts, fields, k)
        out.append(_outside_literal_spans(line, _escape_stars_in_segment, tail=tail))
    return out


def _paragraph_continuation(lines, contexts, fields, k: int) -> str:
    """The next line of ``lines[k]``'s paragraph, without its literal spans, where
    an emphasis opened on line ``k`` may close (``""`` when there is none)."""
    if k + 1 >= len(lines) or contexts[k] not in _PROSE_LIKE:
        return ""
    line, nxt = lines[k], lines[k + 1]
    if contexts[k + 1] not in _PROSE_LIKE or not nxt.strip() or _MARKER_RE.match(nxt):
        return ""
    body = fields[k]
    if body is not None:  # napoleon makes every line at body indent a new field
        if indent_of(nxt) <= body:
            return ""
    if _ENTRY_START_RE.match(nxt):  # a new ``name:`` / ``name (type):`` entry
        return ""
    if contexts[k] == PROSE and indent_of(nxt) != indent_of(line):
        # an indented line starts a definition, its own inline context, unless it
        # goes on with the Args-like entry that napoleon makes one field of
        entry = body == indent_of(line) and _ENTRY_START_RE.match(line)
        # a star in the ``(type)`` moves to its own field, out of the tail's reach
        if not entry or "*" in (entry[1] or "") or not _wraps_evenly(lines, k, body):
            return ""
    literal = _LITERAL_SPAN_RE.search(nxt)
    # Keep the boundary backtick so a star before a literal is not mistaken
    # for an end-of-line closer, but do not search inside the literal.
    return nxt[: literal.start() + 1] if literal else nxt


#: A line starting a Google-style ``Args:`` entry, which napoleon makes its own field.
#: The ``(type)`` may hold one level of parentheses, so prose such as
#: ``value (a) b (c): 3`` is not an entry.
_ENTRY_START_RE = re.compile(r"^\s*\*{0,2}\w+(\s*\((?:[^()]|\([^()]*\))*\))?:(\s|$)")

#: Sections whose entries (``name: description``) napoleon makes fields of.
_FIELD_SECTIONS = frozenset(
    {
        "args", "arguments", "attributes", "keyword args", "keyword arguments",
        "other parameters", "parameters", "raise", "raises", "receive", "receives",
        "warn", "warns",
    }
)  # fmt: skip


def _field_section_bodies(lines: Sequence[str]) -> list[int | None]:
    """:func:`google_section_bodies`, for the ``Args:``-like sections only.

    >>> _field_section_bodies(["Args:", "    x: y", "Returns:", "    z"])
    [None, 4, None, None]
    """
    bodies = google_section_bodies(lines)
    name = ""
    out: list[int | None] = []
    for line, body in zip(lines, bodies):
        if body is None and _is_section_header(line):
            name = line.strip().rstrip(":").lower()
        out.append(body if name in _FIELD_SECTIONS else None)
    return out


def _wraps_evenly(lines: Sequence[str], k: int, body: int) -> bool:
    """Whether the lines that continue the entry ``lines[k]`` are all indented alike.

    Napoleon turns an unevenly indented continuation into a definition list,
    which would cut an emphasis in two.
    """
    indents = set()
    for line in lines[k + 1 :]:
        if line.strip():
            if indent_of(line) <= body:
                break
            indents.add(indent_of(line))
    return len(indents) == 1


def _escape_stars_in_segment(segment: str, tail: str = "") -> str:
    for delim in ("**", "*"):
        segment = _escape_unclosed(segment, delim, tail=tail)
    return segment


#: What docutils accepts right after the end of an emphasis.
_AFTER_CLOSER_RE = re.compile(
    f"[{punctuation_chars.closing_delimiters}{punctuation_chars.delimiters}"
    f"{punctuation_chars.closers}]"
)


def _is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def _escape_unclosed(line: str, delim: str, *, tail: str = "") -> str:
    """Escape each ``delim`` that opens an emphasis nobody closes on this line,
    or in ``tail``, the next line of its paragraph.

    A second opener before any closer (``*args and *really*``) means the first
    one was never meant as markup, even though docutils would pair them.
    """
    n = len(delim)
    end = len(line)
    s = line + ("\n" + tail if tail else "")

    def opens_at(i: int) -> bool:
        return (
            s.startswith(delim, i)
            and (i == 0 or (s[i - 1] not in "\\*" and not _is_word_char(s[i - 1])))
            and i + n < len(s)
            and _is_word_char(s[i + n])
        )

    def closes_at(j: int) -> bool:
        return (
            s[j - 1] != "\\"
            and not s[j - 1].isspace()
            and (j + n >= len(s) or not _is_word_char(s[j + n]))
        )

    def docutils_closes_at(j: int) -> bool:
        after = s[j + n : j + n + 1]
        return not after or after.isspace() or bool(_AFTER_CLOSER_RE.match(after))

    out: list[str] = []
    i = 0
    while i < end:
        if not opens_at(i):
            out.append(s[i])
            i += 1
            continue
        j = s.find(delim, i + n)
        while j != -1:
            if closes_at(j):
                if j < end:
                    break
                # Across a line break, ignore a star inside a strong run and
                # other closers docutils rejects (e.g. ``*=``).
                in_strong_run = delim == "*" and "*" in (s[j - 1], s[j + 1 : j + 2])
                if not in_strong_run and docutils_closes_at(j):
                    break
            if opens_at(j):
                j = -1
                break
            j = s.find(delim, j + n)
        if j >= end:  # closed on the next line: the rest of this line is inside
            out.append(s[i:end])
            i = end
        elif j != -1:
            out.append(s[i : j + n])
            i = j + n
        else:
            out.append("\\" + "\\".join(delim))
            i += n
    return "".join(out)


_MARKER_RE = re.compile(r"^(\s*)([-*+•]\s+|\d+[.)]\s+|#\.\s+|:[A-Za-z_][^:]*:\s*)")
_SENTENCE_END = (".", "!", "?", ":")


def reflow_list_continuations(lines: list[str]) -> list[str]:
    """Indent a wrapped list or field line that sits at the marker's own indentation.

    ``- a long item that wraps\\nonto the next line`` is not a continuation in
    RST (the list "ends without a blank line"). Indenting the wrapped line under
    the marker makes it one. A line that reads like a new sentence after a
    finished item is separated with a blank line instead.

    >>> normalize_text("- item that\\nwraps\\n- two", rules=[reflow_list_continuations])
    '- item that\\n  wraps\\n- two'
    >>> normalize_text("- item.\\nNext paragraph", rules=[reflow_list_continuations])
    '- item.\\n\\nNext paragraph'
    """
    contexts = line_contexts(lines)
    out: list[str] = []
    marker_indent = marker_width = None
    for i, line in enumerate(lines):
        ctx = contexts[i]
        m = _MARKER_RE.match(line) if ctx in (LIST, FIELD) else None
        if m:
            marker_indent, marker_width = len(m.group(1)), len(m.group(2))
            if ctx == FIELD:
                marker_width = 4
            out.append(line)
            continue
        if ctx not in (LIST, FIELD) or marker_indent is None or not line.strip():
            if not line.strip():
                marker_indent = None
            out.append(line)
            continue
        if indent_of(line) != marker_indent:
            out.append(line)
            continue
        stripped = line.strip()
        previous = out[-1].rstrip() if out else ""
        if stripped[0].isupper() and previous.endswith(_SENTENCE_END):
            out.append("")
            out.append(line)
            marker_indent = None
        else:
            out.append(" " * (marker_indent + marker_width) + stripped)
    return out


#: The rules that run by default, in order.
DEFAULT_RULES: tuple[Rule, ...] = (
    fences_to_code_blocks,
    fix_short_underlines,
    google_one_liners,
    bare_headers_to_rubrics,
    markdown_headings_to_rubrics,
    literal_block_after_colon,
    reflow_list_continuations,
    blank_lines_between_blocks,
    markdown_links_to_rst,
    escape_unmatched_stars,
)


def normalize_docstring(
    lines: Iterable[str], *, rules: Sequence[Rule] = DEFAULT_RULES
) -> list[str]:
    """Apply ``rules`` in order to a docstring given as lines (no trailing newlines).

    >>> normalize_docstring(["Text", ">>> 1", "1"])
    ['Text', '', '>>> 1', '1']
    """
    lines = list(lines)
    for rule in rules:
        lines = rule(lines)
    return lines


def normalize_text(text: str, *, rules: Sequence[Rule] = DEFAULT_RULES) -> str:
    """Apply ``rules`` to a docstring given as one string.

    >>> normalize_text("Text\\n>>> 1\\n1")
    'Text\\n\\n>>> 1\\n1'
    """
    return "\n".join(normalize_docstring(text.split("\n"), rules=rules))


def sphinx_process_docstring(app, what, name, obj, options, lines):
    """The ``autodoc-process-docstring`` handler: normalizes ``lines`` in place.

    ``options`` is deliberately never touched (its mapping interface is
    deprecated in Sphinx 9). Register with ``priority=400`` so this runs before
    napoleon (priority 500) sees the docstring.
    """
    configured = getattr(app.config, "epythet_normalizer_rules", None)
    rules = DEFAULT_RULES if configured is None else resolve_rules(configured)
    lines[:] = normalize_docstring(lines, rules=rules)


def resolve_rules(rules: Iterable) -> tuple[Rule, ...]:
    """Accept rule functions or dotted import paths (``"pkg.mod:func"`` or ``"pkg.mod.func"``).

    Dotted paths are what a ``conf.py`` can hold: Sphinx cannot pickle functions
    in its configuration, and a ledger of autofixable rules ships names.

    >>> [r.__name__ for r in resolve_rules(["epythet.normalizer.fences_to_code_blocks"])]
    ['fences_to_code_blocks']
    """
    import importlib

    resolved = []
    for rule in rules:
        if isinstance(rule, str):
            module_name, _, attr = rule.replace(":", ".").rpartition(".")
            rule = getattr(importlib.import_module(module_name), attr)
        resolved.append(rule)
    return tuple(resolved)


def setup(app):
    """Sphinx extension entry point: ``extensions = ["epythet.normalizer"]``.

    ``epythet.sphinx_ext`` registers the same hook; listing both is harmless.
    """
    from epythet.sphinx_ext import setup as _full_setup

    return _full_setup(app)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _reindent(body: list[str], indent: int) -> list[str]:
    nonblank = [l for l in body if l.strip()]
    common = min((indent_of(l) for l in nonblank), default=0)
    return [(" " * indent + l[common:]) if l.strip() else "" for l in body]


def _ensure_trailing_blank(out: list[str]) -> None:
    if out and out[-1].strip():
        out.append("")


def _split_embedded_newlines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        out.extend(line.split("\n"))
    return out


def _outside_literal_spans(
    line: str, transform: Callable[..., str], *, tail: str | None = None
) -> str:
    """Apply ``transform`` to the parts of ``line`` that are not inside backticks;
    with ``tail``, the last part is transformed as ``transform(part, tail)``."""
    out: list[str] = []
    pos = 0
    for m in _LITERAL_SPAN_RE.finditer(line):
        out.append(transform(line[pos : m.start()]))
        out.append(m.group(0))
        pos = m.end()
    last = line[pos:]
    out.append(transform(last, tail) if tail else transform(last))
    return "".join(out)
