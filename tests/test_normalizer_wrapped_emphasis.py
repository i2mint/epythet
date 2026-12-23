"""Emphasis that wraps onto the next line of a paragraph is left as written."""

from epythet.normalizer import escape_unmatched_stars, normalize_text


def _norm(text):
    return normalize_text(text, rules=[escape_unmatched_stars])


def test_emphasis_wrapped_over_two_lines_is_kept():
    text = "This is *really\nimportant* to know."
    assert _norm(text) == text


def test_strong_wrapped_over_two_lines_is_kept():
    text = "Read **the whole\nwarning** first."
    assert _norm(text) == text


def test_a_bare_star_args_is_still_escaped_when_the_next_line_has_emphasis():
    assert _norm("Takes *args and\nsome *emphasis* too.") == (
        "Takes \\*args and\nsome *emphasis* too."
    )


def test_a_bare_star_args_with_no_closer_below_is_still_escaped():
    assert _norm("Takes *args and **kwargs\nlike any function.") == (
        "Takes \\*args and \\*\\*kwargs\nlike any function."
    )


def test_emphasis_does_not_reach_across_a_blank_line_or_into_a_new_item():
    assert _norm("Takes *args\n\nthen* more.") == "Takes \\*args\n\nthen* more."
    assert _norm("- takes *args\n- other* item") == "- takes \\*args\n- other* item"


def test_a_new_google_args_entry_is_not_a_continuation():
    text = "x: forwarded as *args\npattern: files like data*"
    assert _norm(text) == "x: forwarded as \\*args\npattern: files like data*"


def test_an_indented_definition_is_not_a_continuation():
    text = "Takes *args\n    and kwargs* here."
    assert _norm(text) == "Takes \\*args\n    and kwargs* here."


def test_a_strong_run_on_the_next_line_closes_nothing():
    text = "Takes *args and\n**strong** text."
    assert _norm(text) == "Takes \\*args and\n**strong** text."


def test_a_closer_before_a_colon_is_not_an_entry():
    text = "A *wrapped\nemphasis*: done."
    assert _norm(text) == text


def test_an_entry_with_a_nested_type_is_an_entry():
    text = "x: forwarded as *args\ny (Tuple(int)): files like data*"
    assert _norm(text) == "x: forwarded as \\*args\ny (Tuple(int)): files like data*"
