"""The hub's callers of Jaws's workflows, at the release the Dockerfile pins.

ci.yml's `platform` checks and plans every pull request, upgrade.yml's `upgrade` opens the Jaws
upgrade, the nine project-facing callers are what a project calls, and the five applying callers
release, roll back, apply by hand and sweep the platform. Each offers what its Jaws workflow
takes but the platform's own inputs, passes it through by name, and grants what that workflow's
jobs ask.

Thirteen of the hub's sixteen callers spell the platform's account ID: the eight project-facing
ones that run the image, and the five applying ones. So a check that reads a caller fails naming a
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
    DEPLOYMENTS_APP_CLIENT_ID,
    REPO_ROOT,
    UPGRADES_APP_CLIENT_ID,
    WORKFLOWS,
    jaws_workflow,
    owner_values,
    pinned_release,
    platform_document,
    platform_settings,
    workflow,
)
from tests.platform.test_ci import REQUIRED_PLATFORM_CHECKS

PROJECT_FACING = (
    "site-plan",
    "site-preview",
    "site-deploy",
    "site-release-please",
    "remote-task",
    "container-release",
    "mirror-plan",
    "mirror-sync",
    "private-site-deploy",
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
    "mirror-plan": "plan",
    "mirror-sync": "sync",
    "private-site-deploy": "deploy",
}
#: The callers that apply the platform, each calling Jaws's platform-<caller>.yml: the release
#: on each push to main, the rollback and the two applies by hand, and the sweep.
APPLYING = ("release", "rollback", "bot-apply", "databricks-apply", "sweep")
#: Each applying caller's one job.
APPLYING_JOBS = dict(zip(APPLYING, ("release", "rollback", "apply", "apply", "sweep"), strict=True))
#: The applying callers run by hand, with what their Jaws workflow takes.
BY_HAND = ("rollback", "bot-apply", "databricks-apply")
#: What an applying caller passes as the platform, never as its own input.
APPLYING_INPUTS = PLATFORM_INPUTS | {"live-app-client-id"}
#: Every call of a Jaws workflow in the hub, as (workflow, job, the Jaws workflow it calls).
CALLERS = (
    ("ci.yml", "platform", "platform-ci.yml"),
    ("upgrade.yml", "upgrade", "platform-upgrade.yml"),
    *((f"{name}.yml", job, f"{name}.yml") for name, job in JOBS.items()),
    *((f"{name}.yml", job, f"platform-{name}.yml") for name, job in APPLYING_JOBS.items()),
)
#: The deployments App, as the release and the rollback pass it to move `live` (D6): its client
#: ID as a literal, and its key from prod's secret, under the name Jaws's workflows take it by.
_DEPLOYMENTS_APP = (
    "live-app-client-id",
    DEPLOYMENTS_APP_CLIENT_ID,
    "LIVE_APP_PRIVATE_KEY",
    "LIVE_APP_PRIVATE_KEY",
)
_NO_APP = (None, None, None, None)
#: The hub's own callers, and the App each passes, as (workflow, job, Jaws workflow, App input,
#: client ID, Jaws secret, hub secret): the input that takes the App's client ID, that ID, the
#: secret that takes its key, and the hub's secret that holds the key. The two applies and the
#: sweep pass no App.
HUB_CALLERS = (
    (
        "ci.yml",
        "platform",
        "platform-ci.yml",
        "app-client-id",
        COMMENTS_APP_CLIENT_ID,
        "app-private-key",
        "COMMENTS_APP_PRIVATE_KEY",
    ),
    (
        "upgrade.yml",
        "upgrade",
        "platform-upgrade.yml",
        "app-client-id",
        UPGRADES_APP_CLIENT_ID,
        "UPGRADES_APP_PRIVATE_KEY",
        "UPGRADES_APP_PRIVATE_KEY",
    ),
    ("release.yml", "release", "platform-release.yml", *_DEPLOYMENTS_APP),
    ("rollback.yml", "rollback", "platform-rollback.yml", *_DEPLOYMENTS_APP),
    ("bot-apply.yml", "apply", "platform-bot-apply.yml", *_NO_APP),
    ("databricks-apply.yml", "apply", "platform-databricks-apply.yml", *_NO_APP),
    ("sweep.yml", "sweep", "platform-sweep.yml", *_NO_APP),
)
#: The inputs that take an App's client ID, and the secrets that take an App's key: a caller
#: names its own App's alone.
APP_INPUTS = {app for _, _, _, app, _, _, _ in HUB_CALLERS if app is not None}
APP_KEYS = {key for _, _, _, _, _, key, _ in HUB_CALLERS if key is not None}
#: The whole `secrets` of the two callers that move `live`: the deployments App's key, prod's,
#: under its own name, and for the release, Release Please's, the organization's.
LIVE_SECRETS = {
    "release": {
        "RELEASE_BOT_CLIENT_ID": "${{ secrets.RELEASE_BOT_CLIENT_ID }}",
        "RELEASE_BOT_PRIVATE_KEY": "${{ secrets.RELEASE_BOT_PRIVATE_KEY }}",
        "LIVE_APP_PRIVATE_KEY": "${{ secrets.LIVE_APP_PRIVATE_KEY }}",
    },
    "rollback": {"LIVE_APP_PRIVATE_KEY": "${{ secrets.LIVE_APP_PRIVATE_KEY }}"},
}
#: The release's concurrency group: its jobs hold it, so no workflow of the hub may.
RELEASE_GROUP = "platform-release"

#: How Jaws's own callers spell a call of its workflows.
JAWS_SPELLING = "Jaws-Platform/jaws/.github/workflows/"
#: A job's `uses` when it calls a Jaws workflow, in any case: the file, then the ref. GitHub
#: reads the owner and the repository without case, so a miscased call is still a call.
_JAWS_CALL = re.compile(r"^Jaws-Platform/jaws/\.github/workflows/([^@/]+)@(.+)$", re.IGNORECASE)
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


def _one_job(name: str, jobs_of: dict[str, str] = JOBS) -> tuple[str, dict[str, Any]]:
    """A caller's one job, as (job id, job): a project-facing caller's, or with APPLYING_JOBS,
    an applying caller's."""
    jobs = workflow(WORKFLOWS / f"{name}.yml").get("jobs") or {}
    if list(jobs) != [jobs_of[name]]:
        pytest.fail(f"{name}.yml's one job is not {jobs_of[name]}", pytrace=False)
    return jobs_of[name], jobs[jobs_of[name]]


def _offered_problems(offered: dict[str, Any], left: dict[str, Any], *, every: bool) -> list[str]:
    """Where a caller's offered inputs differ from `left`, what its Jaws workflow takes but the
    platform's: an input `left` lacks, a required one not offered (with `every`, any one), or one
    offered with another `type`, `required` or `default` (FIELDS). Each names an input."""
    __tracebackhide__ = True
    problems = [f"offers {key}, which Jaws lacks" for key in sorted(set(offered) - set(left))]
    problems += [
        f"doesn't offer {key}"
        for key in sorted(set(left) - set(offered))
        if every or (left[key] or {}).get("required")
    ]
    problems += [
        f"offers {key} with another {field}"
        for key in sorted(set(offered) & set(left))
        for field in FIELDS
        if (offered[key] or {}).get(field) != (left[key] or {}).get(field)
    ]
    return problems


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
    for path in _hub_workflows(workflows):
        lines = path.read_text().splitlines()
        count = sum(1 for line in lines if holds_account.search(line) and not rendered.match(line))
        if count:
            found.append(f"{path.name}: {count}")
    return found


def _misspelled_calls(workflows: Path) -> list[str]:
    """Each job that calls a Jaws workflow, but not spelled as Jaws spells it, as
    `file: job id`."""
    __tracebackhide__ = True
    return [
        f"{path.name}: {job_id}"
        for path in _hub_workflows(workflows)
        for job_id, job, _, _ in _jaws_calls(workflow(path))
        if not str(job["uses"]).startswith(JAWS_SPELLING)
    ]


def _actions_naming_jaws(actions: Path) -> list[str]:
    """Each file under `.github/actions/` that names Jaws's repository, in any case: a call
    there would escape the pin checks, which read the workflows alone."""
    __tracebackhide__ = True
    files = sorted(actions.rglob("*")) if actions.is_dir() else []
    return [
        str(path.relative_to(actions))
        for path in files
        if path.is_file() and "jaws-platform/jaws" in path.read_text().casefold()
    ]


def interface_problems(job: dict[str, Any], called: dict[str, Any]) -> list[str]:
    """Where a calling job's `with` and `secrets` differ from the `workflow_call` of the Jaws
    workflow it calls: a key that workflow lacks, a required input with no default, or a
    required secret that isn't passed by name, and `inherit`. Each names a kind and a key."""
    __tracebackhide__ = True
    inputs, secrets = called.get("inputs") or {}, called.get("secrets") or {}
    passed_inputs = job.get("with") if isinstance(job.get("with"), dict) else {}
    problems = [
        f"passes input {key}, which it lacks" for key in sorted(set(passed_inputs) - set(inputs))
    ]
    problems += [
        f"misses input {key}"
        for key, spec in sorted(inputs.items())
        if (spec or {}).get("required")
        and "default" not in (spec or {})
        and key not in passed_inputs
    ]
    if job.get("secrets") == "inherit":
        return [*problems, "inherits secrets"]
    passed_secrets = job.get("secrets") if isinstance(job.get("secrets"), dict) else {}
    problems += [
        f"passes secret {key}, which it lacks" for key in sorted(set(passed_secrets) - set(secrets))
    ]
    problems += [
        f"misses secret {key}"
        for key, spec in sorted(secrets.items())
        if (spec or {}).get("required") and key not in passed_secrets
    ]
    return problems


def _required_checks_missing(required: list[str], platform_ci: dict[str, Any]) -> list[str]:
    """The required `platform / X` checks whose X is no job's name in `platform_ci`. A job
    without a `name` reports under its id."""
    __tracebackhide__ = True
    names = {
        str(job.get("name", job_id))
        for job_id, job in (platform_ci.get("jobs") or {}).items()
        if isinstance(job, dict)
    }
    return [check for check in required if check.removeprefix("platform / ") not in names]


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
    if problems := _offered_problems(offered, left, every=False):
        pytest.fail(f"{name}.yml {'; '.join(problems)}", pytrace=False)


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
    ("name", "job_id", "called", "app_input", "client_id", "jaws_secret", "hub_secret"),
    HUB_CALLERS,
    ids=[entry[0].removesuffix(".yml") for entry in HUB_CALLERS],
)
def test_the_hub_s_own_callers_pass_their_app_and_nothing_else(
    name: str,
    job_id: str,
    called: str,
    app_input: str | None,
    client_id: str | None,
    jaws_secret: str | None,
    hub_secret: str | None,
) -> None:
    """Each passes its own App, or none, and no other App's input or key. ci.yml and
    upgrade.yml, whose Jaws workflows take no identity, pass their App and nothing else."""
    job = (workflow(WORKFLOWS / name).get("jobs") or {}).get(job_id) or {}
    where = f"{name}: job {job_id}"
    if job.get("uses") != f"Jaws-Platform/jaws/.github/workflows/{called}@{pinned_release()[1]}":
        pytest.fail(f"{where} doesn't call Jaws's {called} at the Dockerfile's tag", pytrace=False)
    passed = job.get("with") if isinstance(job.get("with"), dict) else {}
    secrets = job.get("secrets") if isinstance(job.get("secrets"), dict) else {}
    if others := sorted((APP_INPUTS & set(passed)) - {app_input}):
        pytest.fail(f"{where} passes another App's {', '.join(others)}", pytrace=False)
    if others := sorted((APP_KEYS & set(secrets)) - {jaws_secret}):
        pytest.fail(f"{where} passes another App's {', '.join(others)}", pytrace=False)
    if app_input is None:
        return
    if passed.get(app_input) != client_id:
        pytest.fail(f"{where} doesn't pass its App's client ID as {app_input}", pytrace=False)
    key = f"${{{{ secrets.{hub_secret} }}}}"
    if secrets.get(jaws_secret) != key:
        pytest.fail(f"{where} doesn't pass {hub_secret} as {jaws_secret}", pytrace=False)
    if name in ("ci.yml", "upgrade.yml") and (
        job.get("with") != {app_input: client_id} or job.get("secrets") != {jaws_secret: key}
    ):
        pytest.fail(f"{where} passes more than its App", pytrace=False)


@pytest.mark.parametrize("name", APPLYING)
def test_each_applying_caller_has_its_one_job(name: str) -> None:
    """Its call at the Dockerfile's tag, and what it gives its Jaws workflow, are held over
    CALLERS: by test_every_jaws_call_is_at_the_dockerfile_s_tag and the interface test."""
    _one_job(name, APPLYING_JOBS)


@pytest.mark.parametrize("name", BY_HAND)
def test_each_by_hand_caller_offers_what_its_jaws_workflow_takes(name: str) -> None:
    """A caller run by hand offers every input of its Jaws workflow but the platform's own, as
    Jaws has it, and passes each through by name."""
    on = workflow(WORKFLOWS / f"{name}.yml").get("on")
    if not isinstance(on, dict) or set(on) != {"workflow_dispatch"}:
        pytest.fail(f"{name}.yml doesn't run by dispatch alone", pytrace=False)
    offered = (on["workflow_dispatch"] or {}).get("inputs") or {}
    taken = jaws_workflow(f"platform-{name}.yml")["on"]["workflow_call"].get("inputs") or {}
    left = {key: spec for key, spec in taken.items() if key not in APPLYING_INPUTS}
    if problems := _offered_problems(offered, left, every=True):
        pytest.fail(f"{name}.yml {'; '.join(problems)}", pytrace=False)
    job_id, job = _one_job(name, APPLYING_JOBS)
    passed = job.get("with") if isinstance(job.get("with"), dict) else {}
    own = {key: value for key, value in passed.items() if key not in APPLYING_INPUTS}
    if own != {key: f"${{{{ inputs.{key} }}}}" for key in offered}:
        pytest.fail(
            f"{name}.yml: job {job_id} doesn't pass each input through by name", pytrace=False
        )


def test_the_release_runs_on_main_and_the_sweep_every_fifteen_minutes() -> None:
    """The release runs on each push to main, for Release Please. The sweep runs on a schedule
    and by dispatch, which offers nothing: platform-sweep.yml takes the platform's inputs alone."""
    if workflow(WORKFLOWS / "release.yml").get("on") != {"push": {"branches": ["main"]}}:
        pytest.fail("release.yml doesn't run on a push to main alone", pytrace=False)
    on = workflow(WORKFLOWS / "sweep.yml").get("on")
    if not isinstance(on, dict) or set(on) != {"schedule", "workflow_dispatch"}:
        pytest.fail("sweep.yml doesn't run on a schedule and by dispatch alone", pytrace=False)
    if on["schedule"] != [{"cron": "*/15 * * * *"}]:
        pytest.fail("sweep.yml doesn't run every fifteen minutes", pytrace=False)
    if (on["workflow_dispatch"] or {}).get("inputs"):
        pytest.fail("sweep.yml's dispatch offers inputs", pytrace=False)


@pytest.mark.parametrize("name", LIVE_SECRETS)
def test_live_moves_with_the_deployments_app_only(name: str) -> None:
    """The release and the rollback move `live` as the deployments App: its client ID, and its
    key from prod's secret, under the same name. The release also passes Release Please's
    secrets, the release App's, and neither passes any other."""
    job_id, job = _one_job(name, APPLYING_JOBS)
    where = f"{name}.yml: job {job_id}"
    passed = job.get("with") if isinstance(job.get("with"), dict) else {}
    if passed.get("live-app-client-id") != DEPLOYMENTS_APP_CLIENT_ID:
        pytest.fail(f"{where} doesn't pass the deployments App's client ID", pytrace=False)
    if job.get("secrets") != LIVE_SECRETS[name]:
        pytest.fail(
            f"{where} doesn't pass exactly {', '.join(LIVE_SECRETS[name])}, each by its name",
            pytrace=False,
        )


def test_every_jaws_call_is_at_the_dockerfile_s_tag() -> None:
    """One Jaws version (plan 05 ruling 11): each call of a Jaws workflow is at the Dockerfile's
    tag, the hub's own seven as well as the nine a project calls, and CALLERS lists every one."""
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


def test_every_jaws_call_is_spelled_as_jaws_spells_it() -> None:
    """GitHub reads a call's owner and repository without case, but the pin checks read one
    spelling: a call spelled otherwise, `jaws-platform/JAWS` for one, fails."""
    if problems := _misspelled_calls(WORKFLOWS):
        pytest.fail(
            f"calls of Jaws not spelled as Jaws spells them: {'; '.join(problems)}", pytrace=False
        )


def test_the_check_for_a_misspelled_call_fails_on_planted_calls(tmp_path: Path) -> None:
    planted = {
        "lower.yml": "jobs:\n  one:\n    uses: jaws-platform/jaws/.github/workflows/a.yml@v1\n",
        "upper.yaml": "jobs:\n  two:\n    uses: JAWS-PLATFORM/JAWS/.github/workflows/a.yml@v1\n",
        "ok.yml": "jobs:\n  three:\n    uses: Jaws-Platform/jaws/.github/workflows/a.yml@v1\n",
    }
    for name, text in planted.items():
        (tmp_path / name).write_text(text)
    expected = ["lower.yml: one", "upper.yaml: two"]
    if (found := _misspelled_calls(tmp_path)) != expected:
        pytest.fail(f"the check found {found}, not {expected}", pytrace=False)


def test_no_hub_action_uses_jaws() -> None:
    """A call of Jaws in a composite action would escape the pin checks."""
    if found := _actions_naming_jaws(REPO_ROOT / ".github" / "actions"):
        pytest.fail(f"these actions name Jaws's repository: {', '.join(found)}", pytrace=False)


def test_the_check_for_an_action_that_uses_jaws_fails_on_planted_actions(tmp_path: Path) -> None:
    (tmp_path / "one").mkdir()
    (tmp_path / "one" / "action.yml").write_text(
        "runs:\n  steps:\n    - uses: jaws-PLATFORM/Jaws/x@v1\n"
    )
    (tmp_path / "two.yaml").write_text("runs:\n  steps:\n    - run: echo ok\n")
    if (found := _actions_naming_jaws(tmp_path)) != ["one/action.yml"]:
        pytest.fail(f"the check found {found}, not one/action.yml", pytrace=False)


@pytest.mark.parametrize(("name", "job_id", "called"), CALLERS)
def test_every_call_gives_its_jaws_workflow_what_it_requires_and_nothing_else(
    name: str, job_id: str, called: str
) -> None:
    """Over CALLERS, the hub's own seven included: GitHub rejects a call whose `with` names an
    input the workflow lacks or misses a required one, and likewise a secret."""
    job = (workflow(WORKFLOWS / name).get("jobs") or {}).get(job_id)
    if not isinstance(job, dict):
        pytest.fail(f"{name} has no job {job_id}", pytrace=False)
    taken = jaws_workflow(called)["on"]["workflow_call"]
    if problems := interface_problems(job, taken):
        pytest.fail(f"{name}: job {job_id} {'; '.join(problems)}", pytrace=False)


def test_the_check_of_a_call_s_interface_fails_on_planted_calls() -> None:
    taken = {
        "inputs": {
            "needed": {"type": "string", "required": True},
            "defaulted": {"type": "string", "required": True, "default": "x"},
            "optional": {"type": "string"},
        },
        "secrets": {"key": {"required": True}, "extra": {"required": False}},
    }
    whole = {"with": {"needed": "x"}, "secrets": {"key": "${{ secrets.K }}"}}
    cases = {
        "none": (whole, []),
        "misses input": ({**whole, "with": {}}, ["misses input needed"]),
        "unknown input": (
            {**whole, "with": {"needed": "x", "stray": "y"}},
            ["passes input stray, which it lacks"],
        ),
        "misses secret": ({**whole, "secrets": {}}, ["misses secret key"]),
        "unknown secret": (
            {**whole, "secrets": {"key": "a", "stray": "b"}},
            ["passes secret stray, which it lacks"],
        ),
        "inherit": ({**whole, "secrets": "inherit"}, ["inherits secrets"]),
    }
    for case, (job, expected) in cases.items():
        if (found := interface_problems(job, taken)) != expected:
            pytest.fail(f"{case}: found {found}, not {expected}", pytrace=False)


def test_the_hub_s_own_calls_keep_their_triggers() -> None:
    """`platform-ci.yml` reads the pull request, so ci.yml runs on it, but never on an edit of
    its title or body (pr-title.yml's). upgrade.yml's triggers are pinned by the hourly test."""
    on = workflow(WORKFLOWS / "ci.yml").get("on")
    expected = {"pull_request": {"types": ["opened", "synchronize", "reopened"]}}
    if on != expected:
        pytest.fail(
            "ci.yml doesn't run on a pull request's opened, synchronize and reopened alone",
            pytrace=False,
        )


def test_every_required_platform_check_is_a_job_of_platform_ci() -> None:
    """A Jaws release that renames a job leaves a required check that no job reports, and a
    pull request waiting on it: the upgrade's pull request fails instead."""
    if missing := _required_checks_missing(
        REQUIRED_PLATFORM_CHECKS, jaws_workflow("platform-ci.yml")
    ):
        pytest.fail(f"no job of Jaws's platform-ci.yml reports {', '.join(missing)}", pytrace=False)


def test_the_check_of_the_required_platform_checks_fails_on_a_renamed_job() -> None:
    renamed = {
        "jobs": {
            "check": {"name": "Platform checks"},
            "plan": {"name": "Terraform plan"},
            "bare": {},
        }
    }
    required = ["platform / Platform check", "platform / Terraform plan", "platform / bare"]
    if _required_checks_missing(required, renamed) != ["platform / Platform check"]:
        pytest.fail("the check doesn't find the renamed job alone", pytrace=False)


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
    it means: as `app-client-id`, the comments App's, but upgrade.yml's, which is the upgrades
    App's; as `live-app-client-id`, the deployments App's."""
    apps = (COMMENTS_APP_CLIENT_ID, UPGRADES_APP_CLIENT_ID, DEPLOYMENTS_APP_CLIENT_ID)
    if len(set(apps)) != len(apps):
        pytest.fail(
            "two of the comments, upgrades and deployments Apps have one client ID", pytrace=False
        )
    for client_id in apps:
        if not re.fullmatch(r"Iv[0-9A-Za-z.]+", client_id):
            pytest.fail(f"{client_id} isn't a GitHub App's client ID", pytrace=False)
    spelled, live = set(), set()
    for path in _hub_workflows():
        for job_id, job in (workflow(path).get("jobs") or {}).items():
            passed = job.get("with") if isinstance(job, dict) else None
            if not isinstance(passed, dict):
                continue
            if "live-app-client-id" in passed:
                live.add(path.name)
                if passed["live-app-client-id"] != DEPLOYMENTS_APP_CLIENT_ID:
                    pytest.fail(
                        f"{path.name}: job {job_id} passes another live-app-client-id",
                        pytrace=False,
                    )
            if "app-client-id" not in passed:
                continue
            spelled.add(path.name)
            ours = UPGRADES_APP_CLIENT_ID if path.name == "upgrade.yml" else COMMENTS_APP_CLIENT_ID
            if passed["app-client-id"] != ours:
                pytest.fail(f"{path.name}: job {job_id} passes another client ID", pytrace=False)
    expected = {"ci.yml", "upgrade.yml", "site-plan.yml", "site-preview.yml", "mirror-plan.yml"}
    if missing := sorted(expected - spelled):
        pytest.fail(f"no app-client-id in {', '.join(missing)}", pytrace=False)
    if missing := sorted({"release.yml", "rollback.yml"} - live):
        pytest.fail(f"no live-app-client-id in {', '.join(missing)}", pytrace=False)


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
        "caller.yaml": f"        arn: aws:iam::{twelve}:role/x\n",
    }
    for name, text in planted.items():
        (tmp_path / name).write_text(text)
    expected = ["caller.yaml: 1", "comment.yml: 1", "flow.yml: 1", "second.yml: 1", "single.yml: 1"]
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
    No workflow holds the release's group at all. The text may name it: release.yml calls
    platform-release.yml."""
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


#: The environment without a reviewer that a release's jobs after its one approval run in.
ROLLOUT = "prod-rollout"


def _environments(document: dict[str, Any]) -> set[str]:
    named = set()
    for job in (document.get("jobs") or {}).values():
        environment = job.get("environment") if isinstance(job, dict) else None
        if isinstance(environment, dict):
            environment = environment.get("name")
        if isinstance(environment, str):
            named.add(environment)
    return named


def test_only_the_release_reaches_prod_rollout() -> None:
    """`prod-rollout` has no reviewer (JWall-Engineering/ai-automation#87). Only the release may
    reach it, which runs on a push to main alone, so only the owner's merge starts it. What a
    write-role account can start, the by-hand applies and the sweep, stays in `prod`, which waits
    for the owner. No hub workflow names it itself."""
    naming = sorted(path.name for path in WORKFLOWS.glob("*.yml") if ROLLOUT in path.read_text())
    if naming:
        pytest.fail(f"{', '.join(naming)} name {ROLLOUT}", pytrace=False)
    for name, job_id, called in CALLERS:
        if name == "release.yml":
            continue
        if ROLLOUT in _environments(jaws_workflow(called)):
            pytest.fail(
                f"{name}: job {job_id} calls {called}, which runs in {ROLLOUT}", pytrace=False
            )
    for name in ("rollback", "bot-apply", "databricks-apply", "sweep"):
        if _environments(jaws_workflow(f"platform-{name}.yml")) != {"prod"}:
            pytest.fail(f"platform-{name}.yml doesn't run in prod alone", pytrace=False)
