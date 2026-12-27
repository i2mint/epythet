"""The composite action ``publish-github-pages``: nothing is built or pushed without a yes."""

from pathlib import Path

import yaml

ACTION = (
    Path(__file__).parent.parent / "actions" / "publish-github-pages" / "action.yml"
)


def _action():
    return yaml.safe_load(ACTION.read_text(encoding="utf-8"))


def test_every_step_after_the_question_waits_for_a_yes():
    steps = _action()["runs"]["steps"]
    (at,) = [i for i, step in enumerate(steps) if step.get("id") == "may"]
    ask = steps[at]
    assert ask["uses"] == "i2mint/wads/actions/may-publish-docs@master"
    assert ask["with"] == {"public-site": "${{ inputs.public-site }}"}
    assert "if" not in ask and "continue-on-error" not in ask
    after = steps[at + 1 :]
    assert any("actions-gh-pages@" in str(step.get("uses")) for step in after)
    assert any("/pages" in str(step.get("run")) for step in after)
    for step in after:
        assert step["if"] == "steps.may.outputs.publish == 'true'", step["name"]


def test_the_question_comes_after_the_commit_to_build_is_checked_out():
    names = [step.get("name", step.get("uses")) for step in _action()["runs"]["steps"]]
    assert names[:2] == ["actions/checkout@v4", "Build from the branch tip"]
    assert names[2] == "May this repository have a public site?"


def test_a_public_site_is_not_asked_for_by_default():
    asked = _action()["inputs"]["public-site"]
    assert asked["default"] == "" and asked["required"] is False
