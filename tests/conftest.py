"""The hub's test harness: it runs on the Jaws release the Dockerfile pins."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from jaws.platform import FROM_PATTERN

REPO_ROOT = Path(__file__).resolve().parent.parent
PLATFORM_CONFIG_DIR = REPO_ROOT / "config"
WORKFLOWS = REPO_ROOT / ".github" / "workflows"
#: The checkout of the pinned release (CI clones it there; set JAWS_SOURCE to use another).
JAWS_SOURCE = Path(os.environ.get("JAWS_SOURCE", REPO_ROOT / ".jaws-tool"))

__all__ = [
    "FROM_PATTERN",
    "JAWS_SOURCE",
    "PLATFORM_CONFIG_DIR",
    "REPO_ROOT",
    "WORKFLOWS",
    "jaws_workflow",
    "pinned_release",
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


def workflow(path: Path) -> dict[str, Any]:
    """A workflow, with `on` restored from the `True` key PyYAML reads it as."""
    loaded: dict[Any, Any] = yaml.safe_load(path.read_text())
    if True in loaded:
        loaded["on"] = loaded.pop(True)
    return loaded


def jaws_workflow(name: str) -> dict[str, Any]:
    """One of the pinned release's own workflows."""
    return workflow(JAWS_SOURCE / ".github" / "workflows" / name)
