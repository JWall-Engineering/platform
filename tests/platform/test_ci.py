"""The hub's CI runs its tests on the Jaws release the Dockerfile pins."""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.conftest import FROM_PATTERN, REPO_ROOT, WORKFLOWS, workflow
from tests.platform.test_config_layout import _error_quotes, _failure

#: The checks of ci.yml's `platform` job, which calls Jaws's platform-ci.yml, that the
#: required list holds besides ci.yml's own jobs. Plan 07 adds the plans.
REQUIRED_PLATFORM_CHECKS = ["platform / Platform check"]
#: ci.yml's concurrency group: one per pull request and kind of event (ruling P6-R2).
CI_GROUP = (
    "ci-${{ github.event.pull_request.number }}-"
    "${{ github.event.action == 'edited' && 'edited' || 'code' }}"
)

_CALL = re.compile(r"^\s*-?\s*uses: Jaws-Platform/jaws/\.github/workflows/[^@/]+@\S+\s*$")


def _tests_steps() -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = workflow(WORKFLOWS / "ci.yml")["jobs"]["tests"]["steps"]
    return steps


def test_the_tests_run_on_the_release_the_dockerfile_pins() -> None:
    job = workflow(WORKFLOWS / "ci.yml")["jobs"]["tests"]
    assert job["name"] == "tests"
    assert job["permissions"] == {"contents": "read"}
    checkouts = [
        s for s in job["steps"] if s.get("with", {}).get("repository") == "Jaws-Platform/jaws"
    ]
    assert len(checkouts) == 1
    assert checkouts[0]["with"] == {
        "repository": "Jaws-Platform/jaws",
        "ref": "${{ steps.base.outputs.tag }}",
        "path": ".jaws-tool",
        "persist-credentials": False,
    }
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for line in path.read_text().splitlines():
            code = line.split("#", 1)[0]
            if "Jaws-Platform/jaws" not in code:
                continue
            is_call = bool(_CALL.match(code))
            is_checkout = code.strip() == "repository: Jaws-Platform/jaws"
            assert is_call or (is_checkout and path.name == "ci.yml"), (
                f"{path.name} names Jaws-Platform/jaws outside a workflow call"
            )


def test_the_tests_read_the_base_as_the_check_reads_it() -> None:
    base = next(s for s in _tests_steps() if s.get("id") == "base")
    assert FROM_PATTERN in base["run"]
    assert _tests_steps().index(base) < next(
        i for i, s in enumerate(_tests_steps()) if s.get("with", {}).get("path") == ".jaws-tool"
    )


def test_dependabot_never_bumps_a_jaws_pin() -> None:
    updates = yaml.safe_load((REPO_ROOT / ".github" / "dependabot.yml").read_text())["updates"]
    assert "docker" not in [u["package-ecosystem"] for u in updates]
    actions = next(u for u in updates if u["package-ecosystem"] == "github-actions")
    assert {"dependency-name": "Jaws-Platform/jaws*"} in actions["ignore"]


def test_a_workflow_that_does_not_parse_is_reported_by_its_name_alone(tmp_path: Path) -> None:
    """A caller's `account-id` line holds the platform's account, and the parser's error quotes
    the line it stops at: `workflow()` names the file, never its text."""
    text = "a line the parser quotes"
    path = tmp_path / "broken.yml"
    # A second `: ` on one line: PyYAML's error quotes the line it stops at.
    path.write_text(f"jobs:\n  call:\n    with:\n      account-id: {text}: and more\n")
    if not _error_quotes(lambda: yaml.safe_load(path.read_text()), [text]):
        pytest.fail(
            "the error quotes none of the text, so this check proves nothing", pytrace=False
        )
    report = _failure(lambda: workflow(path))
    if isinstance(report, str):
        pytest.fail(f"workflow() {report}", pytrace=False)
    if text in str(report):
        pytest.fail("the report quotes the workflow's text", pytrace=False)
    if path.name not in str(report):
        pytest.fail("the report doesn't name the workflow", pytrace=False)
    # pytest prints a chained error with the failure, and the parser's error quotes the text.
    if report.__context__ is not None or report.__cause__ is not None:
        pytest.fail("the report chains the parser's error, which pytest prints", pytrace=False)


def test_an_edit_never_runs_or_cancels_the_platform_s_checks() -> None:
    """An edit changes a pull request's title or body: it re-runs the title check, but the
    `platform` job skips it, and its runs have their own group, so it never cancels a code run's
    checks and plans."""
    document = workflow(WORKFLOWS / "ci.yml")
    assert document["jobs"]["platform"].get("if") == "github.event.action != 'edited'"
    assert document["concurrency"] == {"group": CI_GROUP, "cancel-in-progress": False}


def test_every_ci_job_is_a_required_check() -> None:
    script = (REPO_ROOT / "scripts" / "apply-repo-settings.sh").read_text()
    matched = re.search(r"^REQUIRED_CHECKS=\((.*?)\)", script, re.MULTILINE)
    assert matched is not None
    required = shlex.split(matched.group(1))
    jobs = workflow(WORKFLOWS / "ci.yml")["jobs"]
    runs_steps = [job["name"] for job in jobs.values() if job.get("steps")]
    assert required == [*runs_steps, *REQUIRED_PLATFORM_CHECKS]


def test_the_live_tag_is_protected_like_the_live_branch() -> None:
    """A tag named `live` outranks a branch of that name, so the script locks the tag too: nobody
    creates, moves or deletes it, and no one bypasses the rule."""
    script = (REPO_ROOT / "scripts" / "apply-repo-settings.sh").read_text()
    matched = re.search(r"^live_tag_ruleset='(\{.*?\})'$", script, re.MULTILINE | re.DOTALL)
    if matched is None:
        pytest.fail("apply-repo-settings.sh holds no live_tag_ruleset", pytrace=False)
    ruleset = json.loads(matched.group(1))
    if ruleset.get("name") != "live-tag" or ruleset.get("enforcement") != "active":
        pytest.fail("the tag ruleset isn't live-tag, enforced", pytrace=False)
    if ruleset.get("target") != "tag":
        pytest.fail("the live-tag ruleset doesn't target tags", pytrace=False)
    ref_name = ruleset.get("conditions", {}).get("ref_name")
    if ref_name != {"include": ["refs/tags/live"], "exclude": []}:
        pytest.fail("the live-tag ruleset doesn't name refs/tags/live alone", pytrace=False)
    rules = [rule.get("type") for rule in ruleset.get("rules", [])]
    if rules != ["creation", "update", "deletion"]:
        pytest.fail(
            "the live-tag ruleset's rules aren't creation, update and deletion", pytrace=False
        )
    if ruleset.get("bypass_actors") != []:
        pytest.fail("the live-tag ruleset has a bypass actor", pytrace=False)
    if '.name == "live-tag"' not in script:
        pytest.fail("the script doesn't find the live-tag ruleset by name", pytrace=False)
