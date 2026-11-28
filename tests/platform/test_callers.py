"""The hub's callers of Jaws's workflows, at the release the Dockerfile pins.

ci.yml's `platform` checks and plans every pull request, upgrade.yml's `upgrade` opens the Jaws
upgrade, and the six project-facing callers are what a project calls. Each offers what its Jaws
workflow takes but the platform's own inputs, passes it through by name, and grants what that
workflow's jobs ask.

Five of the six spell the platform's account ID. So a check that reads a caller fails naming a
file, a job and a key, never a value, and a helper that takes a caller's document hides its
frame, whose arguments pytest prints.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from jaws.platform import CHECK_PREFIX_WORKFLOWS, IDENTITY_WORKFLOWS
from jaws.settings import Settings

from tests.conftest import (
    COMMENTS_APP_CLIENT_ID,
    UPGRADES_APP_CLIENT_ID,
    WORKFLOWS,
    jaws_workflow,
    owner_values,
    pinned_release,
    platform_document,
    platform_settings,
    workflow,
)

PROJECT_FACING = (
    "site-plan",
    "site-preview",
    "site-deploy",
    "site-release-please",
    "remote-task",
    "container-release",
)
PLATFORM_INPUTS = {"platform-image", "account-id", "name-root", "check-prefix", "app-client-id"}
ROLE_OVERRIDES = {"plan-role-arn", "preview-role-arn", "apply-role-arn", "release-role-arn"}
# Not "description": the hub may word an input its own way, and a Jaws rewording
# mustn't fail the upgrade PR.
FIELDS = ("type", "required", "default")

#: Each project-facing caller's one job. A project's check names carry it:
#: `<project job> / <hub job> / jwall …`.
JOBS = {
    "site-plan": "plan",
    "site-preview": "preview",
    "site-deploy": "deploy",
    "site-release-please": "release-please",
    "remote-task": "task",
    "container-release": "release",
}
#: Every call of a Jaws workflow in the hub, as (workflow, job, the Jaws workflow it calls).
CALLERS = (
    ("ci.yml", "platform", "platform-ci.yml"),
    ("upgrade.yml", "upgrade", "platform-upgrade.yml"),
    *((f"{name}.yml", job, f"{name}.yml") for name, job in JOBS.items()),
)
#: The hub's own callers, and the App each passes: its client ID, and its key's secret.
HUB_CALLERS = (
    ("ci.yml", "platform", "platform-ci.yml", COMMENTS_APP_CLIENT_ID, "COMMENTS_APP_PRIVATE_KEY"),
    (
        "upgrade.yml",
        "upgrade",
        "platform-upgrade.yml",
        UPGRADES_APP_CLIENT_ID,
        "UPGRADES_APP_PRIVATE_KEY",
    ),
)
#: The release's concurrency group: its jobs hold it, so no workflow of the hub may.
RELEASE_GROUP = "platform-release"

#: A job's `uses` when it calls a Jaws workflow: the file, then the ref.
_JAWS_CALL = re.compile(r"^Jaws-Platform/jaws/\.github/workflows/([^@/]+)@(.+)$")
#: Permission levels, lowest first: `write` outranks `read`.
_LEVELS = ("none", "read", "write")


def _hub_workflows(directory: Path = WORKFLOWS) -> list[Path]:
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])


def _jaws_calls(document: dict[str, Any]) -> list[tuple[str, dict[str, Any], str, str]]:
    """The jobs of a workflow that call a Jaws workflow, as (job id, job, file, ref)."""
    # pytest prints the arguments of a frame that raises, and a caller holds the account.
    __tracebackhide__ = True
    calls = []
    for job_id, job in (document.get("jobs") or {}).items():
        called = _JAWS_CALL.match(str(job.get("uses", ""))) if isinstance(job, dict) else None
        if called is not None:
            file, ref = called.groups()
            calls.append((str(job_id), job, file, ref))
    return calls


def _one_job(name: str) -> tuple[str, dict[str, Any]]:
    """A project-facing caller's one job, as (job id, job)."""
    jobs = workflow(WORKFLOWS / f"{name}.yml").get("jobs") or {}
    if list(jobs) != [JOBS[name]]:
        pytest.fail(f"{name}.yml's one job is not {JOBS[name]}", pytrace=False)
    return JOBS[name], jobs[JOBS[name]]


def _asked(called: str) -> dict[str, str]:
    """The union of the permissions a Jaws workflow's jobs declare, `write` outranking `read`."""
    asked: dict[str, str] = {}
    for job_id, job in jaws_workflow(called)["jobs"].items():
        permissions = job.get("permissions") or {}
        if not isinstance(permissions, dict):
            pytest.fail(f"Jaws's {called}: job {job_id}'s permissions aren't listed", pytrace=False)
        for scope, level in permissions.items():
            if _LEVELS.index(level) > _LEVELS.index(asked.get(scope, "none")):
                asked[scope] = level
    return asked


def identity_problems(workflows: Path, settings: Settings) -> list[str]:
    """Where a job that calls a Jaws workflow that runs the image passes an identity other than
    the configuration's, a missing key included: `platform check`'s rules 4 and 5, repeated
    because `check_hub`'s messages quote both values. These name a file, a job and a key."""
    # pytest prints the arguments of a frame that raises, and `settings` is the configuration.
    __tracebackhide__ = True
    hub = settings.platform.hub
    expected = {
        "platform-image": hub.image if hub is not None else None,
        "account-id": settings.aws.account_id,
        "name-root": settings.context.name_root,
        "check-prefix": settings.brand.check_prefix,
    }
    problems = []
    for path in _hub_workflows(workflows):
        for job_id, job, called, _ in _jaws_calls(workflow(path)):
            if called not in IDENTITY_WORKFLOWS:
                continue
            keys = ["platform-image", "account-id", "name-root"]
            if called in CHECK_PREFIX_WORKFLOWS:
                keys.append("check-prefix")
            passed = job.get("with") if isinstance(job.get("with"), dict) else {}
            problems += [
                f"{path.name}: job {job_id} passes {key} other than the configuration's"
                for key in keys
                # A quoted literal, as rule 5 asks: never a number or an expression.
                if not isinstance(passed.get(key), str) or passed.get(key) != expected[key]
            ]
    return problems


def _events(on: object) -> set[str]:
    """The events a workflow's `on` names, whether it is a string, a list or a mapping."""
    if isinstance(on, str):
        return {on}
    return {str(event) for event in on} if isinstance(on, list | dict) else set()


def _refused_triggers(document: dict[str, Any]) -> list[str]:
    """The events a hub workflow may not run on: both run with the base repository's secrets."""
    return sorted(_events(document.get("on")) & {"pull_request_target", "workflow_run"})


def _unmasked_accounts(workflows: Path) -> list[str]:
    """Each workflow with lines that hold twelve digits in a row but aren't a caller's rendered
    `account-id` line, as `file: count`. Names and counts only: never a line."""
    __tracebackhide__ = True
    holds_account = re.compile(r"(?<![0-9A-Za-z])[0-9]{12}(?![0-9A-Za-z])")
    rendered = re.compile(r'^ *account-id: "[0-9]{12}"$')
    found = []
    for path in sorted(workflows.glob("*.yml")):
        lines = path.read_text().splitlines()
        count = sum(1 for line in lines if holds_account.search(line) and not rendered.match(line))
        if count:
            found.append(f"{path.name}: {count}")
    return found


def _groups(document: dict[str, Any]) -> set[str]:
    """The concurrency groups a workflow and its jobs hold, whether each `concurrency` is a
    string or a mapping. Spaces are dropped, so `${{ x }}` and `${{x}}` are one group."""
    __tracebackhide__ = True
    groups = set()
    for holder in [document, *(document.get("jobs") or {}).values()]:
        concurrency = holder.get("concurrency") if isinstance(holder, dict) else None
        group = concurrency.get("group") if isinstance(concurrency, dict) else concurrency
        if group is not None:
            groups.add(re.sub(r"\s+", "", str(group)))
    return groups


@pytest.mark.parametrize("name", PROJECT_FACING)
def test_each_project_facing_caller_offers_what_jaws_takes_but_the_platform_s(name: str) -> None:
    offered = workflow(WORKFLOWS / f"{name}.yml")["on"]["workflow_call"].get("inputs", {})
    taken = jaws_workflow(f"{name}.yml")["on"]["workflow_call"].get("inputs", {})
    left = {k: v for k, v in taken.items() if k not in PLATFORM_INPUTS | ROLE_OVERRIDES}
    assert set(offered) <= set(left), f"{name}.yml offers an input Jaws {pinned_release()[1]} lacks"
    assert {k for k, v in left.items() if v.get("required")} <= set(offered)
    for key, spec in offered.items():
        assert [spec.get(f) for f in FIELDS] == [left[key].get(f) for f in FIELDS], key


@pytest.mark.parametrize("name", PROJECT_FACING)
def test_each_caller_passes_its_inputs_and_secrets_through_by_name(name: str) -> None:
    job_id, job = _one_job(name)
    where = f"{name}.yml: job {job_id}"
    if job.get("uses") != f"Jaws-Platform/jaws/.github/workflows/{name}.yml@{pinned_release()[1]}":
        pytest.fail(
            f"{where} doesn't call Jaws's {name}.yml at the Dockerfile's tag", pytrace=False
        )
    called = jaws_workflow(f"{name}.yml")["on"]["workflow_call"]
    caller = workflow(WORKFLOWS / f"{name}.yml")["on"]["workflow_call"]
    passed = job.get("with") or {}
    if unknown := sorted(set(passed) - set(called.get("inputs") or {})):
        pytest.fail(f"{where} passes inputs Jaws's lacks: {', '.join(unknown)}", pytrace=False)
    through = {key: f"${{{{ inputs.{key} }}}}" for key in caller.get("inputs") or {}}
    for key in sorted(set(through) | (set(passed) - PLATFORM_INPUTS)):
        if passed.get(key) != through.get(key):
            pytest.fail(f"{where} doesn't pass {key} through as its own input", pytrace=False)
    declared, taken = caller.get("secrets") or {}, called.get("secrets") or {}
    if set(declared) != set(taken):
        pytest.fail(f"{name}.yml declares other secrets than Jaws's", pytrace=False)
    for key, spec in taken.items():
        if (declared[key] or {}).get("required") != (spec or {}).get("required"):
            pytest.fail(f"{name}.yml's secret {key} isn't required as Jaws's is", pytrace=False)
    if job.get("secrets") == "inherit":
        pytest.fail(f"{where} inherits secrets", pytrace=False)
    if (job.get("secrets") or {}) != {key: f"${{{{ secrets.{key} }}}}" for key in taken}:
        pytest.fail(f"{where} doesn't pass each secret through by name", pytrace=False)


@pytest.mark.parametrize("name", PROJECT_FACING)
def test_each_caller_passes_its_outputs_through(name: str) -> None:
    job_id, _ = _one_job(name)
    declared = workflow(WORKFLOWS / f"{name}.yml")["on"]["workflow_call"].get("outputs") or {}
    produced = jaws_workflow(f"{name}.yml")["on"]["workflow_call"].get("outputs") or {}
    if set(declared) != set(produced):
        pytest.fail(f"{name}.yml declares other outputs than Jaws's", pytrace=False)
    for key, spec in declared.items():
        if (spec or {}).get("value") != f"${{{{ jobs.{job_id}.outputs.{key} }}}}":
            pytest.fail(f"{name}.yml's output {key} isn't its job's", pytrace=False)


@pytest.mark.parametrize(("name", "job_id", "called"), CALLERS)
def test_each_caller_grants_exactly_what_its_jaws_jobs_ask(
    name: str, job_id: str, called: str
) -> None:
    job = (workflow(WORKFLOWS / name).get("jobs") or {}).get(job_id)
    if not isinstance(job, dict):
        pytest.fail(f"{name} has no job {job_id}", pytrace=False)
    granted, asked = job.get("permissions"), _asked(called)
    if granted != asked:
        pytest.fail(f"{name}: job {job_id} grants {granted}, not {asked}", pytrace=False)


@pytest.mark.parametrize(
    ("name", "job_id", "called", "client_id", "key"), HUB_CALLERS, ids=["ci", "upgrade"]
)
def test_the_hub_s_own_callers_pass_their_app_and_nothing_else(
    name: str, job_id: str, called: str, client_id: str, key: str
) -> None:
    job = (workflow(WORKFLOWS / name).get("jobs") or {}).get(job_id) or {}
    where = f"{name}: job {job_id}"
    if job.get("uses") != f"Jaws-Platform/jaws/.github/workflows/{called}@{pinned_release()[1]}":
        pytest.fail(f"{where} doesn't call Jaws's {called} at the Dockerfile's tag", pytrace=False)
    if job.get("with") != {"app-client-id": client_id}:
        pytest.fail(f"{where} passes more than its App's client ID", pytrace=False)
    if job.get("secrets") != {"app-private-key": f"${{{{ secrets.{key} }}}}"}:
        pytest.fail(f"{where} passes another secret than {key}", pytrace=False)


def test_every_jaws_call_is_at_the_dockerfile_s_tag() -> None:
    """One Jaws version (plan 05 ruling 11): each call of a Jaws workflow is at the Dockerfile's
    tag, the hub's own two as well as the six a project calls, and CALLERS lists every one."""
    tag = pinned_release()[1]
    found = set()
    for path in _hub_workflows():
        for job_id, _, called, ref in _jaws_calls(workflow(path)):
            found.add((path.name, job_id, called))
            if ref != tag:
                pytest.fail(
                    f"{path.name}: job {job_id} calls {called} at {ref}, not {tag}", pytrace=False
                )
    if missing := sorted(set(CALLERS) - found):
        pytest.fail(f"no job calls Jaws as CALLERS says: {missing}", pytrace=False)
    if unlisted := sorted(found - set(CALLERS)):
        pytest.fail(f"CALLERS lacks these calls of Jaws: {unlisted}", pytrace=False)


def test_every_identity_literal_is_the_configuration_s() -> None:
    if problems := identity_problems(WORKFLOWS, platform_settings()):
        pytest.fail("; ".join(problems), pytrace=False)


def test_a_wrong_identity_is_reported_without_its_values(tmp_path: Path) -> None:
    """Review Focus 3: a wrong account is reported by its file, job and key alone."""
    copied = tmp_path / "workflows"
    shutil.copytree(WORKFLOWS, copied)
    caller = copied / "site-plan.yml"
    if not caller.is_file():
        pytest.fail(".github/workflows/site-plan.yml is missing", pytrace=False)
    text, count = re.subn(
        r'^( *account-id: )"[0-9]{12}"', r'\1"' + "0" * 12 + '"', caller.read_text(), flags=re.M
    )
    if count != 1:
        pytest.fail(f"site-plan.yml holds {count} rendered accounts, not one", pytrace=False)
    caller.write_text(text)
    problems = identity_problems(copied, platform_settings())
    values = owner_values(platform_document())
    if leaked := [value for value in values if any(value in problem for problem in problems)]:
        pytest.fail(f"the problems hold {len(leaked)} owner values", pytrace=False)
    expected = ["site-plan.yml: job plan passes account-id other than the configuration's"]
    if problems != expected:
        pytest.fail(f"{len(problems)} problems, not the account's alone: {problems}", pytrace=False)


def test_the_platform_s_apps_are_spelled_once() -> None:
    """Each App's client ID is spelled once, in tests/conftest.py, and each caller passes the one
    it means: the comments App's, but upgrade.yml's, which is the upgrades App's."""
    if COMMENTS_APP_CLIENT_ID == UPGRADES_APP_CLIENT_ID:
        pytest.fail("the comments and upgrades Apps have one client ID", pytrace=False)
    for client_id in (COMMENTS_APP_CLIENT_ID, UPGRADES_APP_CLIENT_ID):
        if not re.fullmatch(r"Iv[0-9A-Za-z.]+", client_id):
            pytest.fail(f"{client_id} isn't a GitHub App's client ID", pytrace=False)
    spelled = set()
    for path in _hub_workflows():
        for job_id, job in (workflow(path).get("jobs") or {}).items():
            passed = job.get("with") if isinstance(job, dict) else None
            if not isinstance(passed, dict) or "app-client-id" not in passed:
                continue
            spelled.add(path.name)
            ours = UPGRADES_APP_CLIENT_ID if path.name == "upgrade.yml" else COMMENTS_APP_CLIENT_ID
            if passed["app-client-id"] != ours:
                pytest.fail(f"{path.name}: job {job_id} passes another client ID", pytrace=False)
    if missing := sorted({"ci.yml", "upgrade.yml", "site-plan.yml", "site-preview.yml"} - spelled):
        pytest.fail(f"no app-client-id in {', '.join(missing)}", pytrace=False)


def test_no_workflow_runs_on_pull_request_target_or_inherits_secrets() -> None:
    """Review Focus 5, on the parsed YAML: a comment may name any of them."""
    for path in _hub_workflows():
        document = workflow(path)
        if refused := _refused_triggers(document):
            pytest.fail(f"{path.name} runs on {', '.join(refused)}", pytrace=False)
        if document.get("permissions") != {}:
            pytest.fail(f"{path.name}'s top-level permissions aren't {{}}", pytrace=False)
        for job_id, job in (document.get("jobs") or {}).items():
            if isinstance(job, dict) and job.get("secrets") == "inherit":
                pytest.fail(f"{path.name}: job {job_id} inherits secrets", pytrace=False)


@pytest.mark.parametrize(
    "on",
    [
        "workflow_run",
        ["push", "workflow_run"],
        {"workflow_run": {"workflows": ["ci"], "types": ["completed"]}},
        {"pull_request_target": None},
    ],
)
def test_the_trigger_guard_refuses_workflow_run_and_pull_request_target(on: object) -> None:
    """`workflow_run` runs with the base repository's secrets after a fork's run, like
    `pull_request_target`: the guard refuses both, as a string, a list or a mapping."""
    if not _refused_triggers({"on": on}):
        pytest.fail("the guard lets a fork-run trigger through", pytrace=False)
    if _refused_triggers({"on": {"push": None, "pull_request": None}}):
        pytest.fail("the guard refuses push and pull_request", pytrace=False)


def test_the_scan_for_unmasked_accounts_fails_on_planted_numbers(tmp_path: Path) -> None:
    """The scan reports a file and a count, whatever hides the number: a flow-style `with`, a
    single quote, a comment, a second run on the account's line. A commit's SHA isn't one."""
    twelve = "0" * 12
    sha = "a" * 40
    planted = {
        "flow.yml": f'    with: {{role: x, account-id: "{twelve}"}}\n',
        "single.yml": f"        account-id: '{twelve}'\n",
        "comment.yml": f'        account-id: "{twelve}" # {twelve}\n',
        "second.yml": f'        account-id: "{twelve}"\n        arn: aws:iam::{twelve}:role/x\n',
        "ok.yml": f'        account-id: "{twelve}"\n      - uses: a/b@{sha}\n',
    }
    for name, text in planted.items():
        (tmp_path / name).write_text(text)
    expected = ["comment.yml: 1", "flow.yml: 1", "second.yml: 1", "single.yml: 1"]
    if (found := _unmasked_accounts(tmp_path)) != expected:
        pytest.fail(f"the scan found {found}, not {expected}", pytrace=False)
    if any(twelve in line for line in found):
        pytest.fail("the scan's report holds a planted number", pytrace=False)


def test_every_twelve_digit_line_in_the_workflows_is_a_rendered_account() -> None:
    """The mask hides only `account-id: "<12 digits>"` lines, so every other line with twelve
    digits in a row would show an account. Reports a file and a count, never a line."""
    if problems := _unmasked_accounts(WORKFLOWS):
        pytest.fail("; ".join(problems), pytrace=False)


def test_the_upgrade_runs_hourly_and_never_overlaps() -> None:
    document = workflow(WORKFLOWS / "upgrade.yml")
    on = document.get("on")
    if not isinstance(on, dict) or set(on) != {"schedule", "workflow_dispatch"}:
        pytest.fail("upgrade.yml doesn't run on a schedule and by dispatch alone", pytrace=False)
    if on["schedule"] != [{"cron": "17 * * * *"}]:
        pytest.fail("upgrade.yml doesn't run at 17 minutes past each hour", pytrace=False)
    if document.get("concurrency") != {"group": "upgrade", "cancel-in-progress": False}:
        pytest.fail("upgrade.yml's runs can overlap or cancel each other", pytrace=False)


def test_no_caller_holds_a_concurrency_group_its_jaws_workflow_holds() -> None:
    """A caller that holds a group its Jaws workflow, or one of that workflow's jobs, holds too
    would wait on itself, and GitHub cancels it as a deadlock (plan 05, "For plans 06 and 07").
    No workflow holds the release's group at all. The text may name it: plan 07's release.yml
    calls platform-release.yml."""
    for path in _hub_workflows():
        document = workflow(path)
        held = _groups(document)
        if RELEASE_GROUP in held:
            pytest.fail(f"{path.name} holds the release's group, {RELEASE_GROUP}", pytrace=False)
        for job_id, _, called, _ in _jaws_calls(document):
            if shared := sorted(held & _groups(jaws_workflow(called))):
                pytest.fail(
                    f"{path.name} holds {', '.join(shared)}, which job {job_id}'s {called} holds",
                    pytrace=False,
                )
