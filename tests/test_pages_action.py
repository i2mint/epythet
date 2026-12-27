"""The composite action ``publish-github-pages``: nothing is built or pushed without a yes."""

from pathlib import Path

import yaml

ACTION = (
    Path(__file__).parent.parent / "actions" / "publish-github-pages" / "action.yml"
)


def _action():
    return yaml.safe_load(ACTION.read_text(encoding="utf-8"))


def _index(steps, id):
    (at,) = [i for i, step in enumerate(steps) if step.get("id") == id]
    return at


def test_every_step_that_builds_or_pushes_waits_for_a_yes():
    steps = _action()["runs"]["steps"]
    may, still = _index(steps, "may"), _index(steps, "still")
    for at in (may, still):
        assert steps[at]["uses"] == "i2mint/wads/actions/may-publish-docs@master"
        assert steps[at]["with"] == {"public-site": "${{ inputs.public-site }}"}
        assert "continue-on-error" not in steps[at]
    assert "if" not in steps[may]
    for step in steps[may + 1 : still + 1]:
        assert step["if"] == "steps.may.outputs.publish == 'true'", step["name"]
    pushes = steps[still + 1 :]
    for step in pushes:
        assert step["if"] == "steps.still.outputs.publish == 'true'", step["name"]
    assert "actions-gh-pages@" in pushes[0]["uses"] and "/pages" in pushes[1]["run"]


def test_the_question_has_the_commit_to_build_and_a_python():
    steps = _action()["runs"]["steps"]
    before = [
        step.get("uses") or step["name"] for step in steps[: _index(steps, "may")]
    ]
    assert before == [
        "actions/checkout@v4",
        "Build from the branch tip",
        "actions/setup-python@v5",
    ]


def test_a_public_site_is_not_asked_for_by_default():
    asked = _action()["inputs"]["public-site"]
    assert asked["default"] == "" and asked["required"] is False
