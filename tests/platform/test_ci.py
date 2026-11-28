"""The hub's CI runs its tests on the Jaws release the Dockerfile pins."""

from __future__ import annotations

import re
import shlex
from typing import Any

import yaml

from tests.conftest import FROM_PATTERN, REPO_ROOT, WORKFLOWS, workflow

#: The platform checks the required list holds besides ci.yml's jobs; Task 5 fills it.
REQUIRED_PLATFORM_CHECKS: list[str] = []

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


def test_every_ci_job_is_a_required_check() -> None:
    script = (REPO_ROOT / "scripts" / "apply-repo-settings.sh").read_text()
    matched = re.search(r"^REQUIRED_CHECKS=\((.*?)\)", script, re.MULTILINE)
    assert matched is not None
    required = shlex.split(matched.group(1))
    jobs = workflow(WORKFLOWS / "ci.yml")["jobs"]
    runs_steps = [job["name"] for job in jobs.values() if job.get("steps")]
    assert required == [*runs_steps, *REQUIRED_PLATFORM_CHECKS]
