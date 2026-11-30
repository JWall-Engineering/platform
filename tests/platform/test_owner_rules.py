"""Rules jaws's tests check on their fixture, checked here on the owner's own registry.

Each failure names a count, never a project key or any other value from config/.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import platform_document

#: The root keys of the owner's folders, of jaws's release infrastructure and of email's
#: CI roles. Each is a root's state prefix or CI-role name, so no project may take one.
#: jaws's tests hold them (`RESERVED` in tests/test_owner_access.py, test_billing_export.py,
#: test_monitoring_stack.py and test_release_infra.py), which the hub can't import, and
#: from v0.88.0 jaws's schema refuses a project keyed `email` (`RESERVED_PROJECT_KEYS`).
RESERVED_KEYS = ("owner-access", "billing-export", "monitoring", "release-infra", "email")
#: jaws's measurement in tests/test_bots_registry.py: the longest project key whose
#: apply role's container/manage policy fits IAM's 6,144-character cap on a managed
#: policy, which names the project in 17 ARNs.
MAX_PROJECT_KEY = 15
#: jaws's measurement in tests/test_bots_registry.py: a research project's compute/*
#: policies are far from that cap, so the 30 characters a project name allows fit.
MAX_RESEARCH_PROJECT_KEY = 30


def _projects() -> dict[str, dict[str, Any]]:
    """The owner's onboarded projects by key."""
    document = platform_document()
    return {
        key: project
        for group in document["projects"].values()
        for key, project in group["projects"].items()
    }


@pytest.mark.parametrize("reserved", RESERVED_KEYS)
def test_no_project_takes_a_reserved_key(reserved: str) -> None:
    """A reserved key is a root's state prefix and CI-role name (config/projects.yaml)."""
    if reserved in _projects():
        pytest.fail(
            "config/projects.yaml registers a project under a reserved root key", pytrace=False
        )


def test_registered_keys_fit_the_apply_policy_size() -> None:
    """The limit behind a real LimitExceeded apply failure (jaws's tests/test_bots_registry.py)."""
    too_long = [
        key
        for key, project in _projects().items()
        if project["type"] in ("bot", "research")
        and len(key)
        > (MAX_RESEARCH_PROJECT_KEY if project["type"] == "research" else MAX_PROJECT_KEY)
    ]
    if too_long:
        pytest.fail(
            f"config/projects.yaml has {len(too_long)} project keys over the apply policy limit",
            pytrace=False,
        )
