"""The owner's folder, `owner/billing-export/`: only the owner applies it. CI only validates,
lints and tests it, and its runbook runs from the hub's root. (`owner/owner-access/` retired:
Jaws's identity stack took its resources over, from `aws.access` in config/.)

Its backend file names the management account's bucket, whose name holds its ID, and the
folders and the runbooks hold more of the owner's values. So each failure names a file, a
field or a count, never a value.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest

from tests.conftest import (
    PLATFORM_CONFIG_DIR,
    REPO_ROOT,
    WORKFLOWS,
    hcl_values,
    platform_settings,
    workflow,
)

OWNER = REPO_ROOT / "owner"
#: The owner's Terraform roots: each is a folder of `owner/`, and a job of ci.yml's.
ROOTS = ("billing-export",)
#: Their runbooks, beside them in `owner/`.
RUNBOOKS = ("billing-export.md",)
#: The commands that ran from jaws's root, where the folders sat.
JAWS_ROOT_COMMANDS = ("cd billing-export", "chdir=billing-export")

#: What names the owner's folders: a root's name, or `owner/` itself.
NAMES = (*ROOTS, "owner/")
ACTIONS = REPO_ROOT / ".github" / "actions"

_CREDENTIALS = "aws-actions/configure-aws-credentials"
#: `terraform plan`, `apply` or `destroy`, after any global option such as `-chdir=`.
_PLAN_OR_APPLY = re.compile(r"\bterraform(?:\s+-\S+)*\s+(?:plan|apply|destroy)\b")
#: An inline link's or image's target, `](target)` or `](<target> "title")`, and a
#: reference definition's, `[label]: target`.
_LINKS = (
    re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)"),
    re.compile(r"^ {0,3}\[[^\]]+\]:\s*<?([^\s>]+)>?", re.MULTILINE),
)
#: A target with a scheme, such as `https:` or `mailto:`, which is not relative.
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def _existing(path: Path) -> Path:
    """`path`, or a failure that names it."""
    if not path.is_file():
        pytest.fail(f"{path.relative_to(REPO_ROOT)} is missing", pytrace=False)
    return path


def _backend(root: str) -> Path:
    return _existing(OWNER / root / "backend" / "prod.hcl")


def test_the_owner_s_folders_read_the_hub_s_configuration() -> None:
    """The roots read `../config`: `owner/config` links to the hub's, so there is one copy."""
    link = OWNER / "config"
    if not link.is_symlink():
        pytest.fail("owner/config is not a link", pytrace=False)
    if os.readlink(link) != "../config":
        pytest.fail("owner/config does not link to ../config", pytrace=False)
    if link.resolve() != PLATFORM_CONFIG_DIR.resolve():
        pytest.fail("owner/config does not resolve to config/", pytrace=False)


def test_their_state_keys_are_their_reserved_prefixes() -> None:
    for root in ROOTS:
        values = hcl_values(_backend(root))
        expected = {"key": f"project={root}/env=prod/{root}-prod.tfstate", "region": "us-east-1"}
        for field, value in expected.items():
            if values.get(field) != value:
                pytest.fail(f"owner/{root}/backend/prod.hcl: {field}", pytrace=False)


def _owner_only_bucket() -> str:
    """The management account's owner-only bucket, `jaws-owner-access-state-<its ID>`."""
    accounts = platform_settings().aws.accounts.values()
    management = next((account for account in accounts if account.type == "management"), None)
    if management is None:
        pytest.fail("config/ names no management account", pytrace=False)
    return f"jaws-owner-access-state-{management.account_id}"


def test_their_state_is_in_the_management_account_s_owner_only_bucket() -> None:
    """jaws's check (tests/platform/test_state_backends.py): never the shared state bucket."""
    owner_only, shared = _owner_only_bucket(), platform_settings().state.bucket
    for root in ROOTS:
        backend = _backend(root)
        if hcl_values(backend).get("bucket") != owner_only:
            pytest.fail(
                f"owner/{root}/backend/prod.hcl does not name the management account's bucket",
                pytrace=False,
            )
        if shared in backend.read_text():
            pytest.fail(
                f"owner/{root}/backend/prod.hcl names the shared state bucket", pytrace=False
            )


def _jobs_naming_the_roots() -> list[tuple[str, str, dict[str, Any], str]]:
    """Every workflow job whose text names a root, as (workflow, job id, job, text). A job's
    text is its own, then its workflow's top-level `env` and `defaults`, which it runs with."""
    named = []
    for path in sorted([*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]):
        document = workflow(path)
        shared = json.dumps([document.get("env"), document.get("defaults")], default=str)
        for job_id, job in (document.get("jobs") or {}).items():
            text = f"{job_id} {json.dumps(job, default=str)} {shared}"
            if any(name in text for name in NAMES):
                named.append((path.name, job_id, job, text))
    return named


def _actions_naming_the_owner_s_folders(actions: Path) -> list[str]:
    """Each file under `.github/actions/` that names a root or `owner/`. A composite action
    runs in the job that uses it, so a job could reach the folders through one."""
    __tracebackhide__ = True
    files = sorted(actions.rglob("*")) if actions.is_dir() else []
    return [
        str(path.relative_to(actions))
        for path in files
        if path.is_file() and any(name in path.read_text() for name in NAMES)
    ]


def test_no_composite_action_names_the_owner_s_folders() -> None:
    if found := _actions_naming_the_owner_s_folders(ACTIONS):
        pytest.fail(f"these actions name the owner's folders: {', '.join(found)}", pytrace=False)


def test_the_check_of_the_actions_fails_on_planted_actions(tmp_path: Path) -> None:
    (tmp_path / "one").mkdir()
    (tmp_path / "one" / "action.yml").write_text("runs:\n  steps:\n    - run: ls owner/x\n")
    (tmp_path / "two.yaml").write_text("runs:\n  steps:\n    - run: cd billing-export\n")
    (tmp_path / "three.yml").write_text("runs:\n  steps:\n    - run: echo ok\n")
    expected = ["one/action.yml", "two.yaml"]
    if (found := _actions_naming_the_owner_s_folders(tmp_path)) != expected:
        pytest.fail(f"the check found {found}, not {expected}", pytrace=False)


def test_ci_only_checks_the_owner_s_folders() -> None:
    """Review Focus 5: only ci.yml's `billing-export` names the root, and it can't reach AWS:
    no `id-token`, no credentials, no plan, apply or destroy."""
    named = _jobs_naming_the_roots()
    found = {(name, job_id) for name, job_id, _, _ in named}
    expected = {("ci.yml", root) for root in ROOTS}
    for name, job_id in sorted(found - expected):
        pytest.fail(f"{name}'s job {job_id} names the owner's folders", pytrace=False)
    for name, job_id in sorted(expected - found):
        pytest.fail(f"{name} has no job {job_id} that checks owner/{job_id}", pytrace=False)
    for name, job_id, job, text in named:
        where, steps = f"{name}'s job {job_id}", job.get("steps") or []
        if job.get("permissions") != {"contents": "read"}:
            pytest.fail(f"{where}: its permissions are not contents: read", pytrace=False)
        if "secrets." in text:
            pytest.fail(f"{where} reads a secret", pytrace=False)
        if any(str(step.get("uses", "")).casefold().startswith(_CREDENTIALS) for step in steps):
            pytest.fail(f"{where} configures AWS credentials", pytrace=False)
        # A command can go on over a backslash line continuation: they are joined first.
        runs = (str(step.get("run", "")).replace("\\\n", " ") for step in steps)
        if any(_PLAN_OR_APPLY.search(run) for run in runs):
            pytest.fail(f"{where} runs terraform plan, apply or destroy", pytrace=False)


def _relative_links(text: str) -> list[str]:
    """The relative targets of a document's links, without their fragment or query."""
    # pytest prints the arguments of a frame that raises, and `text` is a runbook's.
    __tracebackhide__ = True
    targets = [target for pattern in _LINKS for target in pattern.findall(text)]
    return [
        unquote(re.split(r"[#?]", target, maxsplit=1)[0])
        for target in targets
        if not _SCHEME.match(target) and not target.startswith(("#", "/"))
    ]


def test_the_runbooks_run_from_the_hub_s_root() -> None:
    """The runbooks moved from jaws's docs/ to owner/. Their commands run from the hub's root,
    and every relative link resolves to a path under owner/."""
    for name in RUNBOOKS:
        runbook = _existing(OWNER / name)
        text = runbook.read_text()
        if stale := sum(text.count(command) for command in JAWS_ROOT_COMMANDS):
            pytest.fail(f"owner/{name}: {stale} commands run from jaws's root", pytrace=False)
        landing = [(runbook.parent / target).resolve() for target in _relative_links(text)]
        if astray := sum(not (path.exists() and path.is_relative_to(OWNER)) for path in landing):
            pytest.fail(
                f"owner/{name}: {astray} relative links resolve to no path under owner/",
                pytrace=False,
            )
