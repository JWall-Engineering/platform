"""The hub's test harness: it runs on the Jaws release the Dockerfile pins."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest
import yaml
from jaws.platform import FROM_PATTERN
from jaws.settings import Settings, load_document, load_settings

REPO_ROOT = Path(__file__).resolve().parent.parent
PLATFORM_CONFIG_DIR = REPO_ROOT / "config"
WORKFLOWS = REPO_ROOT / ".github" / "workflows"
#: The checkout of the pinned release (CI clones it there; set JAWS_SOURCE to use another).
JAWS_SOURCE = Path(os.environ.get("JAWS_SOURCE", REPO_ROOT / ".jaws-tool"))

#: The hub: this repository, and its image's own ECR repository (config/platform.yaml).
HUB = {"repository": "JWall-Engineering/platform", "image": "jaws-platform"}
#: The logo the branding repository publishes for any background, light or dark.
LOGO = (
    "https://raw.githubusercontent.com/JWall-Engineering/jwall-engineering-branding/"
    "main/assets/logo/jwall-engineering-logo.png"
)
#: JWall Engineering's brand (config/tool.yaml): the header of every comment, and the
#: first word of the site checks' names (D2).
BRAND = {"name": "JWall Engineering", "mark": LOGO, "check_prefix": "jwall"}
#: The client IDs of the hub's Apps (hand-off H2), which aren't secret, so the callers spell
#: them: the comments App posts the plan and preview comments, the upgrades App opens the
#: Jaws upgrade, and the deployments App moves `live` (D6). Only their keys are secrets.
COMMENTS_APP_CLIENT_ID = "Iv23lipt0V4F8n622CVS"
UPGRADES_APP_CLIENT_ID = "Iv23liIAx2jIM3Uq7nMC"
DEPLOYMENTS_APP_CLIENT_ID = "Iv23liiV6LTuxvOs9b19"
#: How a check reports a configuration that does not load: never with the error's own
#: text, which can quote the configuration's values.
NOT_LOADED = (
    "config/ does not load with the pinned Jaws release: "
    "run `jaws config show` in the hub's image to see why"
)
#: How a check reports a configuration that does not parse: never with the parser's own
#: text, which quotes the line it stops at.
NOT_PARSED = "config/ does not parse: run `jaws config show` in the hub's image to see why"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
#: The address jaws's tests use as a placeholder.
_PLACEHOLDER_EMAIL = "owner@example.com"

__all__ = [
    "BRAND",
    "COMMENTS_APP_CLIENT_ID",
    "DEPLOYMENTS_APP_CLIENT_ID",
    "FROM_PATTERN",
    "HUB",
    "JAWS_SOURCE",
    "LOGO",
    "NOT_LOADED",
    "NOT_PARSED",
    "PLATFORM_CONFIG_DIR",
    "REPO_ROOT",
    "UPGRADES_APP_CLIENT_ID",
    "WORKFLOWS",
    "hcl_values",
    "jaws_workflow",
    "owner_values",
    "pinned_release",
    "platform_document",
    "platform_settings",
    "workflow",
]


def pinned_release() -> tuple[str, str, str]:
    """The Dockerfile's base name, tag and digest, read by `FROM_PATTERN`."""
    froms = [
        line
        for line in (REPO_ROOT / "Dockerfile").read_text().splitlines()
        if line.startswith("FROM ")
    ]
    assert len(froms) == 1, "the Dockerfile has exactly one FROM"
    matched = re.match(FROM_PATTERN, froms[0])
    assert matched is not None, "the Dockerfile's FROM pins the image by tag and digest"
    name, tag, digest = matched.groups()
    return name, tag, digest


def _shown(path: Path) -> str:
    """How a failure names a file: from the hub's root, or by its name alone."""
    return str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else path.name


def workflow(path: Path) -> dict[str, Any]:
    """A workflow, with `on` restored from the `True` key PyYAML reads it as, or a failure
    that names only the file.

    The parser's error quotes the line it stops at, and a caller's `account-id` line holds
    the platform's account. So, like `platform_document`, it catches any error and fails
    after the `except`, not in it.
    """
    if not path.is_file():
        pytest.fail(f"{_shown(path)} is missing", pytrace=False)
    try:
        loaded = yaml.safe_load(path.read_text())
    except Exception:
        loaded = None
    if not isinstance(loaded, dict):
        pytest.fail(f"{_shown(path)} does not parse as a workflow", pytrace=False)
    if True in loaded:
        loaded["on"] = loaded.pop(True)
    return loaded


def jaws_workflow(name: str) -> dict[str, Any]:
    """One of the pinned release's own workflows."""
    return workflow(JAWS_SOURCE / ".github" / "workflows" / name)


def hcl_values(path: Path) -> dict[str, str]:
    """A backend file's `key = "value"` lines, parsed as jaws's
    tests/platform/test_foundation_backend.py parses them. The bucket's name holds an
    account ID, so no check compares the result whole: each names the field it compares."""
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
    return {key.strip(): value.strip().strip('"') for key, value in pairs}


def platform_settings(path: Path = PLATFORM_CONFIG_DIR) -> Settings:
    """The configuration as the pinned release loads it, or a failure that names no value.

    It catches any error, not only a `ConfigError`: an error of another class prints the
    frame that raised it, whose arguments are the configuration. The failure is raised
    after the `except`, not in it: raised in it, it would chain the error, and pytest
    prints a chained error, values included.
    """
    try:
        return load_settings(path, environ={})
    except Exception:
        pass
    pytest.fail(NOT_LOADED, pytrace=False)


def platform_document(path: Path = PLATFORM_CONFIG_DIR) -> dict[str, Any]:
    """The configuration's sections as the pinned release reads them, or a failure that
    names no value. Like `platform_settings`, it fails after the `except`, not in it."""
    try:
        return load_document(path)
    except Exception:
        pass
    pytest.fail(NOT_PARSED, pytrace=False)


# pytest prints the arguments of a frame that raises. The functions below take the
# configuration as theirs, so each hides its frame (`__tracebackhide__`).


def _strings(node: Any) -> list[str]:
    __tracebackhide__ = True
    if isinstance(node, Mapping):
        return [s for k, v in node.items() for s in (*_strings(k), *_strings(v))]
    if isinstance(node, list):
        return [s for v in node for s in _strings(v)]
    return [node] if isinstance(node, str) else []


def _ids(node: Any) -> set[str]:
    """Every owner_id and repository_id anywhere in the document."""
    __tracebackhide__ = True
    found: set[str] = set()
    if isinstance(node, Mapping):
        for key, value in node.items():
            if key in ("owner_id", "repository_id") and isinstance(value, str):
                found.add(value)
            found |= _ids(value)
    elif isinstance(node, list):
        for value in node:
            found |= _ids(value)
    return found


def registry_entries(document: Mapping[str, Any]) -> dict[str, Any]:
    """The registry's accounts as written, by name: `aws.accounts`, or each account of
    `aws.organizations` as `<organization>/<type>` (jaws's `AwsSection.registry`).
    The entries are the document's own, so a test may change one in place."""
    aws = document["aws"]
    if "organizations" in aws:
        return {
            f"{organization}/{account_type}": account
            for organization, accounts in aws["organizations"].items()
            for account_type, account in accounts.items()
        }
    return dict(aws["accounts"])


def owner_values(document: Mapping[str, Any]) -> set[str]:
    """The values in a configuration document that identify the owner: jaws's
    `owner_values()` (tests/platform/test_no_owner_values.py), for a given document.
    Not the vendor's own name, `context.organization`, which is JWall-Engineering's own."""
    __tracebackhide__ = True
    values: set[str] = set()
    for account in registry_entries(document).values():
        values.add(account["account_id"])
        if "admin_role_arn" in account:
            values.add(account["admin_role_arn"])
            values.add(account["admin_role_arn"].rsplit("/", 1)[-1])
    values.add(document["context"]["owner"])
    values |= {document["dns"]["zone"], document["dns"]["zone_id"]}
    databricks = document["databricks"]
    values |= {databricks["account_id"], databricks["client_id"]}
    host = urlparse(databricks["shared_host_url"]).netloc
    values |= {host, host.split(".", 1)[0]}
    for text in _strings(document):
        values |= set(_EMAIL.findall(text))
    values |= _ids(document)
    values.discard(_PLACEHOLDER_EMAIL)
    return {v for v in values if v}
