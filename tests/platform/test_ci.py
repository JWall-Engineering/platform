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
#: required list holds besides ci.yml's own jobs: the check and the two plans that never skip
#: (ruling 16). `Monitoring plan` stays unrequired, since it skips green when it can't assume
#: its role.
REQUIRED_PLATFORM_CHECKS = [
    "platform / Platform check",
    "platform / Terraform plan",
    "platform / Data access plan",
]
#: ci.yml's concurrency group: one per pull request (ruling P6-R2).
CI_GROUP = "ci-${{ github.event.pull_request.number }}"
#: pr-title.yml's: its own, so a title check never shares a group with a CI run.
PR_TITLE_GROUP = "pr-title-${{ github.event.pull_request.number }}"

_CALL = re.compile(
    r"^\s*-?\s*uses: Jaws-Platform/jaws/\.github/workflows/[^@/]+@\S+\s*$", re.IGNORECASE
)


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
    for path in sorted([*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]):
        for line in path.read_text().splitlines():
            code = line.split("#", 1)[0]
            if "jaws-platform/jaws" not in code.casefold():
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


def test_an_edit_never_runs_ci_and_the_title_check_has_its_own_workflow() -> None:
    """An edit's run is the newest, and the required platform checks never report in it, so a
    pull request read as blocked after a body edit (hub PRs #21 and #9). ci.yml never runs on
    `edited`; pr-title.yml does, holds the `pr-title` job, and has its own concurrency group."""
    ci = workflow(WORKFLOWS / "ci.yml")
    types = ci["on"]["pull_request"]["types"]
    if "edited" in types:
        pytest.fail("ci.yml triggers on edited", pytrace=False)
    if [name for name, job in ci["jobs"].items() if "edited" in str(job.get("if", ""))]:
        pytest.fail("a job of ci.yml has an `if` naming edited", pytrace=False)
    if "pr-title" in ci["jobs"]:
        pytest.fail("ci.yml still holds the pr-title job", pytrace=False)
    # From plan 07 its plans take the platform's state locks, and a cancelled plan leaves its lock.
    assert ci["concurrency"] == {"group": CI_GROUP, "cancel-in-progress": False}
    title = workflow(WORKFLOWS / "pr-title.yml")
    if "edited" not in title["on"]["pull_request"]["types"]:
        pytest.fail("pr-title.yml doesn't trigger on edited", pytrace=False)
    if list(title["jobs"]) != ["pr-title"] or title["jobs"]["pr-title"]["name"] != "pr-title":
        pytest.fail("pr-title.yml doesn't hold the pr-title job alone", pytrace=False)
    assert title["jobs"]["pr-title"]["permissions"] == {"contents": "read"}
    assert title["permissions"] == {}
    assert title["concurrency"] == {"group": PR_TITLE_GROUP, "cancel-in-progress": False}
    assert PR_TITLE_GROUP != CI_GROUP


def test_every_ci_job_is_a_required_check() -> None:
    script = (REPO_ROOT / "scripts" / "apply-repo-settings.sh").read_text()
    matched = re.search(r"^REQUIRED_CHECKS=\((.*?)\)", script, re.MULTILINE)
    assert matched is not None
    required = shlex.split(matched.group(1))
    runs_steps = [
        job["name"]
        for name in ("ci.yml", "pr-title.yml")
        for job in workflow(WORKFLOWS / name)["jobs"].values()
        if job.get("steps")
    ]
    # The title check moved to pr-title.yml, and its check name is unchanged.
    assert sorted(required) == sorted([*runs_steps, *REQUIRED_PLATFORM_CHECKS])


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


def _cancelling_holders(document: dict[str, Any]) -> list[str]:
    """The workflow and the jobs whose `concurrency` can cancel a run in progress: any
    `cancel-in-progress` but an absent one or `false`. An expression may evaluate to true."""
    holders = {"the workflow": document, **(document.get("jobs") or {})}
    return [
        str(holder)
        for holder, node in holders.items()
        if isinstance(node, dict)
        and isinstance(node.get("concurrency"), dict)
        and node["concurrency"].get("cancel-in-progress", False) is not False
    ]


def test_no_workflow_cancels_a_run_in_progress() -> None:
    """A run cancelled mid-plan leaves its Terraform state lock behind (ruling 20)."""
    for path in sorted([*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]):
        if cancelling := _cancelling_holders(workflow(path)):
            pytest.fail(
                f"{path.name} cancels a run in progress: {', '.join(cancelling)}", pytrace=False
            )


def test_the_check_for_cancelling_fails_on_planted_workflows() -> None:
    planted: dict[str, dict[str, Any]] = {
        "top": {"concurrency": {"group": "g", "cancel-in-progress": True}},
        "job": {"jobs": {"one": {"concurrency": {"group": "g", "cancel-in-progress": "${{ x }}"}}}},
        "string": {"concurrency": "g"},
        "off": {"concurrency": {"group": "g", "cancel-in-progress": False}},
        "none": {"concurrency": {"group": "g"}, "jobs": {"one": {}}},
    }
    found = {name: _cancelling_holders(document) for name, document in planted.items()}
    expected = {"top": ["the workflow"], "job": ["one"], "string": [], "off": [], "none": []}
    if found != expected:
        pytest.fail(f"the check found {found}, not {expected}", pytrace=False)


def _tflint_versions(document: dict[str, Any]) -> list[str]:
    """The `tflint_version` of each `setup-tflint` step, in the jobs of a workflow."""
    return [
        str(step.get("with", {}).get("tflint_version"))
        for job in (document.get("jobs") or {}).values()
        for step in job.get("steps") or []
        if str(step.get("uses", "")).startswith("terraform-linters/setup-tflint@")
    ]


def _tflint_pin_problem(versions: list[str]) -> str | None:
    """Why `versions` aren't one exact release, `vX.Y.Z`, installed once, or None."""
    if len(versions) != 1:
        return f"tflint is installed {len(versions)} times, not once"
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", versions[0]):
        return "the tflint_version isn't one exact release, vX.Y.Z"
    return None


def test_tflint_is_pinned_to_one_release() -> None:
    """The owner job installs one exact release, never `latest`: a new tflint can't fail a
    pull request that changed nothing."""
    if problem := _tflint_pin_problem(_tflint_versions(workflow(WORKFLOWS / "ci.yml"))):
        pytest.fail(f"ci.yml: {problem}", pytrace=False)


def test_the_check_of_the_tflint_pin_fails_on_planted_versions() -> None:
    steps = [{"uses": "terraform-linters/setup-tflint@v6", "with": {"tflint_version": "v1.2.3"}}]
    if _tflint_versions({"jobs": {"one": {"steps": steps}}}) != ["v1.2.3"]:
        pytest.fail("the check doesn't read a step's version", pytrace=False)
    one = "v0.1.0"
    refused = [["latest"], [], [one, one], [one, "v0.1.1"], ["v0.1"]]
    if accepted := [versions for versions in refused if _tflint_pin_problem(versions) is None]:
        pytest.fail(f"the check accepts {accepted}", pytrace=False)
    if _tflint_pin_problem([one]) is not None:
        pytest.fail("the check refuses one exact release", pytrace=False)


def test_the_prod_environment_waits_for_the_owner() -> None:
    """Every job that names `prod` waits for the owner's click: the owner who runs the script is its
    required reviewer, and may approve their own deployments. It is the deploy gate of the
    label-driven Claude tasks (JWall-Engineering/ai-automation, plan 03)."""
    script = (REPO_ROOT / "scripts" / "apply-repo-settings.sh").read_text()
    matched = re.search(
        r'environments/prod" --input - > /dev/null <<JSON\n(.*?)\nJSON\n', script, re.DOTALL
    )
    if matched is None:
        pytest.fail(
            "apply-repo-settings.sh doesn't PUT the prod environment from a JSON body",
            pytrace=False,
        )
    body = matched.group(1)
    for needed in (
        '"reviewers": [{ "type": "User", "id": ${owner_id} }]',
        '"prevent_self_review": false',
        '"custom_branch_policies": true',
    ):
        if needed not in body:
            pytest.fail(f"the prod environment's body lacks {needed}", pytrace=False)
    if 'owner_id="$(gh api user --jq .id)"' not in script:
        pytest.fail("apply-repo-settings.sh doesn't look up the owner's id", pytrace=False)


def test_the_release_environment_deploys_from_main_only() -> None:
    """Release Please and the upgrade run in `release`, whose secrets are the release and upgrade
    Apps' keys. It deploys from main only, so no branch or pull request workflow reads them; it
    needs no reviewer, so a merge to main still releases with no click."""
    script = (REPO_ROOT / "scripts" / "apply-repo-settings.sh").read_text()
    matched = re.search(
        r'environments/release" --input - > /dev/null <<.JSON.\n(.*?)\nJSON\n', script, re.DOTALL
    )
    if matched is None:
        pytest.fail("apply-repo-settings.sh doesn't PUT the release environment", pytrace=False)
    body = matched.group(1)
    if '"custom_branch_policies": true' not in body or "reviewers" in body:
        pytest.fail("the release environment isn't branch-policy only", pytrace=False)
    if "environments/release/deployment-branch-policies" not in script:
        pytest.fail("apply-repo-settings.sh doesn't keep release to main", pytrace=False)


def test_the_release_environment_adds_the_main_policy_only_when_missing() -> None:
    """The release environment's `main` branch policy is added once: the script looks it up by
    name, and POSTs a policy for `main`, and no other branch, only when none is there."""
    script = (REPO_ROOT / "scripts" / "apply-repo-settings.sh").read_text()
    matched = re.search(
        r'environments/release" --input - > /dev/null <<.JSON.\n.*?\nJSON\n(.*?)\necho "==>',
        script,
        re.DOTALL,
    )
    if matched is None:
        pytest.fail("apply-repo-settings.sh doesn't PUT the release environment", pytrace=False)
    after_put = matched.group(1)
    guard = re.fullmatch(
        r'has_main="\$\(gh api "repos/\$REPO/environments/release/deployment-branch-policies" \\\n'
        r"\s+--jq '\[\.branch_policies\[\] \| select\(\.name == \"main\"\)\] \| length'\)\"\n"
        r'if \[\[ "\$has_main" == "0" \]\]; then\n'
        r"(?P<then>.*?)\n"
        r"fi",
        after_put.strip(),
        re.DOTALL,
    )
    if guard is None:
        pytest.fail(
            "the release environment's policy isn't added under a has_main == 0 lookup of main",
            pytrace=False,
        )
    posts = re.findall(
        r'gh api -X POST "repos/\$REPO/environments/release/deployment-branch-policies" \\\n'
        r"\s+(.*?) > /dev/null",
        guard.group("then"),
    )
    if posts != ["-f name=main -f type=branch"]:
        pytest.fail(
            f"the guard holds {len(posts)} policy POST(s), not one for the main branch",
            pytrace=False,
        )
